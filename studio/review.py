"""レビュー用の一式を作る。作った本人ではなく、別の目（別のエージェントや人）に渡して採点してもらう。"""

from __future__ import annotations

import shutil

from . import media
from .assemble import timeline
from .config import Project
from .shots import Plan
from .tools import ROOT, StudioError, log

RUBRIC = """\
## 採点の観点（各10点満点。8点未満の観点には、必ず具体的な直し方を書く）

1. **映像の自然さ・破綻のなさ** — 崩れた手や顔、溶けた文字、途中で形が変わる物、不自然な歪みや白飛び・黒つぶれがないか
2. **構図とカメラ** — 何を見せたいショットかが一目で分かるか。カメラの動きは自然か
3. **つながり** — ショット間で明るさ・色温度・雰囲気が飛んでいないか。同じ場面や被写体が自然につながるか
4. **音と読みやすさ** — ナレーションと絵のタイミングが合っているか。文字がある場合は読めるか
5. **企画との一致** — brief.md の目的・雰囲気・尺に合っているか

## 出力の形

- 総合点（10点満点）と、合格（8点以上）か不合格か
- 観点ごとの点数と一言
- **直すべき点を、効果の大きい順に最大5つ**。それぞれ「どのショットの何秒あたり／何が問題か／どう直すか」を書く
- 良かった点を1〜2つ（次も続けるべきこと）

甘く採点しない。「全体的に良い」のような感想ではなく、画像のどこを見てそう判断したかを書く。
"""


def build_package(project: Project, quality: str, plans: list[Plan]) -> None:
    out_dir = project.out_dir(quality)
    final = out_dir / "final.mp4"
    if not final.is_file():
        raise StudioError(f"先に `bin/studio build {project.name} -q {quality}` を実行してください")
    review_dir = out_dir / "review"
    review_dir.mkdir(parents=True, exist_ok=True)

    starts, total = timeline(plans)
    media.video_sheet(final, review_dir / "final_sheet.jpg", total)
    rows = []
    for plan in plans:
        shot = plan.shot
        sheet = review_dir / f"shot_{shot.id}.jpg"
        media.video_sheet(out_dir / "shots" / shot.id / "shot.mp4", sheet, plan.duration, count=6, cols=3, tile_width=560)
        rows.append(
            f"| {shot.id} | {starts[shot.id]:.1f}s | {plan.duration:.1f}s | {shot.backend} | {shot.raw.get('src', '')} | {shot.narration or '—'} |"
        )
    if (out_dir / "qc.json").is_file():
        shutil.copyfile(out_dir / "qc.json", review_dir / "qc.json")

    round_no = len(list(review_dir.glob("round_*.md"))) + 1
    brief = project.dir / "brief.md"
    request = review_dir / "request.md"
    request.write_text(
        "\n".join(
            [
                f"# レビュー依頼: {project.title}（{quality}, 第{round_no}回）",
                "",
                "この動画は Google Colab（ComfyUI + MiniMax-H3）等で生成した動画・画像素材をまとめたものです。下の画像をすべて見て採点してください。",
                "",
                "## 見るもの",
                "",
                f"- 企画: `{brief.relative_to(ROOT)}`" if brief.is_file() else "- 企画: （brief.md がありません。観点5は採点不能と書く）",
                f"- 全体: `{(review_dir / 'final_sheet.jpg').relative_to(ROOT)}`（全体から等間隔に12コマ）",
                *[f"- ショット {p.shot.id}: `{(review_dir / f'shot_{p.shot.id}.jpg').relative_to(ROOT)}`（6コマ）" for p in plans],
                f"- 自動検査の結果: `{(review_dir / 'qc.json').relative_to(ROOT)}`",
                f"- 動画本体: `{final.relative_to(ROOT)}`（{total:.1f}秒）",
                "",
                "## ショット表",
                "",
                "| id | 開始 | 尺 | 方式 | 素材 | ナレーション |",
                "|---|---|---|---|---|---|",
                *rows,
                "",
                RUBRIC,
                f"結果は `{(review_dir / f'round_{round_no}.md').relative_to(ROOT)}` に保存してください。",
                "",
            ]
        ),
        encoding="utf-8",
    )
    log(f"レビュー一式: {review_dir.relative_to(ROOT)}/")
    log(f"  依頼文: {request.relative_to(ROOT)}")
    log("  これを作った本人以外（AGENTS.md の基準に沿った別エージェントや人）に渡して採点してもらってください。")
