"""レビュー用の一式を作る。作った本人ではなく、別の目（別のエージェントや人）に渡して採点してもらう。"""

from __future__ import annotations

import shutil
from pathlib import Path

from . import media
from .assemble import fade_duration, timeline
from .config import Project
from .shots import Plan
from .tools import ROOT, StudioError, find_exe, log, run

RUBRIC = """\
## 採点の観点（各10点満点。8点未満の観点には、必ず具体的な直し方を書く）

1. **映像の自然さ・破綻のなさ** — 崩れた手や顔、溶けた文字、途中で形が変わる物、不自然な歪みや白飛び・黒つぶれがないか。顔が見える場面では、両目が同じ対象を追っているか、目を開いたままの時間やまばたきの間隔が演技に合うかも確認する
2. **構図とカメラ** — 見せたいものが伝わるか。動き出し、緩急、止まり方が場面の意図に合うか。画面全体の揺れと、顔・手・輪郭だけの変形を区別して確認する
3. **つながり** — ショット間で明るさ・色温度・雰囲気が飛んでいないか。同じ人物の輪郭・目元・前髪・衣装が継ぎ目で変わって見えないか
4. **音と読みやすさ** — セリフ・歌・動作音や、企画で指定した拍と画が合っているか。文字がある場合は読めるか
5. **企画との一致** — brief.md の目的・雰囲気・尺に合っているか

## 出力の形

- 総合点（10点満点）と合否。合格には8点以上、QCのNGが0件、企画の必須条件を満たし、視聴を損なう破綻がないことが必要
- 観点ごとの点数と一言
- 変更した要因と比較の結論。修正の効果と維持したい点を個別に記録する
- **直すべき点を、効果の大きい順に最大5つ**。それぞれ「どのショットの何秒あたり／何が問題か／どう直すか」を書く
- 企画に効いている良い点を1〜2つ（次の修正でも維持する条件）
- 次の判断（完了／対象を絞って修正／方針を見直す）と根拠

甘く採点しない。「全体的に良い」のような感想ではなく、画像のどこを見てそう判断したかを書く。
"""

REVISION_GUIDE = """\
## 修正の比較と次に進む条件

- 修正前の動画があれば、修正対象と前後の境界を、両方の動画で同じショット・動き・音の位置に合わせて再生する。修正対象と維持したい点について、改善・同等・悪化・比較不能を時刻とともに記す。動画がなければ前回の指摘を今回の動画で確認し、未確認の差分は比較不能とする。
- 参考動画は、表情・動きの緩急・音やカットのタイミングなど、企画書に指定された特徴と場面に絞って比べる。その差が何に由来するかを記す。企画にない好みの差は修正理由にしない。
- 人物の継ぎ目は境界から約1秒先まで再生し、顔、前髪、小道具が途中で切り替わるように見えないか確認する。目元に違和感がある場合は、時刻を特定して `bin/studio inspect VIDEO --at SECONDS` で連続コマを確認する。両目の視線、まばたきの閉じと開き、頭の向きや口元の同期を別々に記録する。顔が小さい・隠れる等で判別できない箇所は確認不能とする。
- 続けるなら最優先の問題を一つ選び、対象カット、変える要因、維持する点、改善と認める条件を次の生成前に決める。比較に使う尺・参照素材・シードなどは、今回検証する要因以外は揃える。
- 合格条件を満たし、残りが好みや軽微な差なら完了。直した箇所が改善しても、人物の一貫性・動作・同期などに新たな重大な破綻があれば不合格とする。
- 同じ方針で2回続けて体感できる改善がなければ、続けて再生成する前に、参照素材・動きの制御・編集など原因に合う手段を見直す。3回目でも合格条件に届かなければ、残る差と次の検証方法を明示して相談する。
"""


def build_package(
    project: Project,
    quality: str,
    plans: list[Plan],
    *,
    previous: Path | None = None,
    reference: Path | None = None,
) -> None:
    out_dir = project.out_dir(quality)
    final = out_dir / "final.mp4"
    if not final.is_file():
        raise StudioError(f"先に `bin/studio build {project.name} -q {quality}` を実行してください")

    comparison_rows = []
    for label, path in (("修正前の動画", previous), ("企画の参考動画", reference)):
        if path is None:
            continue
        path = path.expanduser().resolve()
        if not path.is_file():
            raise StudioError(f"{label}のファイルが見つかりません: {path}")
        if path.samefile(final):
            raise StudioError(f"{label}には今回の動画と別のファイルを指定してください: {path}")
        result = run(
            [find_exe("ffprobe"), "-v", "error", "-select_streams", "V:0", "-show_entries", "stream=index", "-of", "csv=p=0", path],
            capture=True,
        )
        if not result.stdout.strip():
            raise StudioError(f"{label}に映像トラックがありません: {path}")
        comparison_rows.append(f"- {label}: `{path}`")

    review_dir = out_dir / "review"
    review_dir.mkdir(parents=True, exist_ok=True)

    starts, total = timeline(plans)
    media.video_sheet(final, review_dir / "final_sheet.jpg", total)
    rows = []
    boundary_rows = []
    for index, plan in enumerate(plans):
        shot = plan.shot
        sheet = review_dir / f"shot_{shot.id}.jpg"
        media.video_sheet(out_dir / "shots" / shot.id / "shot.mp4", sheet, plan.duration, count=6, cols=3, tile_width=560)
        if index:
            at = starts[shot.id]
            prev = plans[index - 1]
            windows = [("boundary", "境界", at)]
            if shot.transition == "fade":
                duration = fade_duration(prev, plan)
                windows = [("boundary", "フェード開始", at), ("fade_middle", "フェード中間", at + duration / 2),
                           ("fade_end", "フェード終了", at + duration)]
            for prefix, label, at in windows:
                boundary = review_dir / f"{prefix}_{shot.id}.jpg"
                start = media.video_window_sheet(final, boundary, at, project.fps, total)
                boundary_rows.append(
                    f"- {prev.shot.id} → {shot.id} の{label} {at:.3f}秒。"
                    f" `{boundary.relative_to(ROOT)}` に {start:.3f}秒からの連続コマ"
                )
        rows.append(
            f"| {shot.id} | {starts[shot.id]:.1f}s | {plan.duration:.1f}s | {shot.backend} | {shot.raw.get('src', '')} | {shot.narration or '—'} |"
        )
    if (out_dir / "qc.json").is_file():
        shutil.copyfile(out_dir / "qc.json", review_dir / "qc.json")

    reports = {}
    for report in review_dir.glob("round_*.md"):
        suffix = report.stem.removeprefix("round_")
        if suffix.isascii() and suffix.isdecimal() and report.is_file():
            reports[int(suffix)] = report
    previous_round = max(reports, default=0)
    if previous_round:
        comparison_rows.append(f"- 直近のレビュー記録: `{reports[previous_round].relative_to(ROOT)}`")
    round_no = previous_round + 1
    brief = project.dir / "brief.md"
    request = review_dir / "request.md"
    request.write_text(
        "\n".join(
            [
                f"# レビュー依頼: {project.title}（{quality}, 第{round_no}回）",
                "",
                "動画を音付きで確認し、下のシートをすべて開いてください。企画と照らし合わせて、動き・つながり・音の同期も採点してください。",
                "",
                "## 見るもの",
                "",
                f"- 企画: `{brief.relative_to(ROOT)}`" if brief.is_file() else "- 企画: （brief.md がありません。観点5は採点不能と書く）",
                f"- 全体: `{(review_dir / 'final_sheet.jpg').relative_to(ROOT)}`（全体から等間隔に12コマ）",
                *[f"- ショット {p.shot.id}: `{(review_dir / f'shot_{p.shot.id}.jpg').relative_to(ROOT)}`（6コマ）" for p in plans],
                f"- 自動検査の結果: `{(review_dir / 'qc.json').relative_to(ROOT)}`",
                f"- 動画本体: `{final.relative_to(ROOT)}`（{total:.1f}秒）",
                *comparison_rows,
                "",
                *(["## 継ぎ目の連続コマ", "", *boundary_rows, ""] if boundary_rows else []),
                "## ショット表",
                "",
                "| id | 開始 | 尺 | 方式 | 素材 | ナレーション |",
                "|---|---|---|---|---|---|",
                *rows,
                "",
                RUBRIC,
                REVISION_GUIDE,
                f"結果は `{(review_dir / f'round_{round_no}.md').relative_to(ROOT)}` に保存してください。",
                "",
            ]
        ),
        encoding="utf-8",
    )
    log(f"レビュー一式: {review_dir.relative_to(ROOT)}/")
    log(f"  依頼文: {request.relative_to(ROOT)}")
    log("  これを作った本人以外（AGENTS.md の基準に沿った別エージェントや人）に渡して採点してもらってください。")
