"""コマンドライン入口: bin/studio <command> …"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from . import __version__, assemble as assemble_mod, media as media_mod, qc as qc_mod, review as review_mod, shots as shots_mod
from . import x_post
from .config import PROJECTS_DIR, list_projects, load_project, normalize_project_name
from .tools import ROOT, StudioError, find_exe, has_audio, log, probe_duration, run


def cmd_check(_args) -> int:
    ok = True
    items = [
        ("ffmpeg", find_exe("ffmpeg", required=False), True),
        ("ffprobe", find_exe("ffprobe", required=False), True),
        ("say（ナレーション）", find_exe("say", required=False), False),
        ("colab（Colab CLI）", find_exe("colab", required=False), False),
    ]
    log(f"Live3D studio {__version__}")
    for label, path, critical in items:
        if path:
            log(f"  OK  {label}: {path}")
        else:
            log(f"  {'NG' if critical else '— '}  {label}: 未検出")
            ok = ok and not critical
    log(f"  プロジェクト: {', '.join(list_projects()) or '（なし）'}")
    return 0 if ok else 1


def cmd_list(_args) -> int:
    projects = list_projects()
    if not projects:
        log("プロジェクトはまだありません（`bin/studio new <ジャンル>/<名前>` で作成できます）")
        return 0
    current_genre: str | None = None
    for name in projects:
        project = load_project(name)
        genre = project.genre or "未分類"
        if genre != current_genre:
            log(f"[{genre}]")
            current_genre = genre
        log(f"  {name}: {project.title}（{project.width}x{project.height} {project.fps}fps, {len(project.shots)}ショット）")
        for shot in project.shots:
            dur = f"{shot.duration:.1f}s" if shot.duration is not None else "元の長さ"
            log(f"      {shot.id:<16} {shot.backend:<8} {dur:<8} {shot.raw.get('src', '')}")
    return 0


def cmd_new(args) -> int:
    norm = normalize_project_name(args.name)
    dest = PROJECTS_DIR / norm
    if dest.exists():
        raise StudioError(f"{dest} は既にあります")
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(PROJECTS_DIR / "_template", dest)
    (dest / "clips").mkdir(exist_ok=True)
    (dest / "refs").mkdir(exist_ok=True)
    log(f"作成: {dest.relative_to(ROOT)}/")
    log(f"  企画: {dest.relative_to(ROOT)}/brief.md")
    log(f"  構成: {dest.relative_to(ROOT)}/project.toml")
    return 0


def cmd_shot(args) -> int:
    project = load_project(args.project)
    plans = shots_mod.make_plans(project)
    wanted = {s.strip() for s in args.shot.split(",")}
    for sid in wanted:
        project.shot(sid)  # 存在確認
    for plan in plans:
        if plan.shot.id in wanted:
            shots_mod.render_shot(project, plan, args.quality, force=args.force)
    return 0


def cmd_build(args) -> int:
    project = load_project(args.project)
    log(f"== {project.name}: {project.title}（品質 {args.quality}） ==")
    plans = shots_mod.make_plans(project)
    output = project.out_dir(args.quality)
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".studio-shots-", dir=output) as tmp:
        files = [
            shots_mod.render_shot(project, plan, args.quality, force=args.force, shots_dir=Path(tmp))
            for plan in plans
        ]
        assemble_mod.assemble(project, args.quality, plans, files)
    log("")
    errors = qc_mod.report(qc_mod.run_qc(project, args.quality, plans))
    if errors:
        log(f"\nNG が {errors} 件あります。直してから次へ進んでください。")
    return 1 if errors else 0


def cmd_qc(args) -> int:
    project = load_project(args.project)
    errors = qc_mod.report(qc_mod.run_qc(project, args.quality, shots_mod.make_plans(project)))
    return 1 if errors else 0


def cmd_review(args) -> int:
    project = load_project(args.project)
    plans = shots_mod.make_plans(project)
    qc_mod.run_qc(project, args.quality, plans)
    review_mod.build_package(project, args.quality, plans, previous=args.previous, reference=args.reference)
    return 0


def cmd_inspect(args) -> int:
    """Colab から持ち帰った動画単体を検品し、情報表示と確認用コンタクトシートを作成する。"""
    video = Path(args.video).expanduser().resolve()
    if not video.is_file():
        raise StudioError(f"動画が見つかりません: {args.video}")
    res = run(
        [
            find_exe("ffprobe"), "-v", "error",
            "-select_streams", "V:0",
            "-show_entries", "stream=codec_name,width,height,r_frame_rate,duration",
            "-of", "json", video,
        ],
        capture=True,
    )
    streams = json.loads(res.stdout).get("streams") or []
    if not streams:
        raise StudioError(f"映像ストリームが見つかりません: {video}")
    st = streams[0]
    dur = probe_duration(video)
    audio_flag = "あり" if has_audio(video) else "なし"
    size_mb = video.stat().st_size / (1024 * 1024)
    suffix = "_sheet" if args.at is None else f"_at_{args.at:.3f}s"
    out = Path(args.out).expanduser().resolve() if args.out else video.with_name(f"{video.stem}{suffix}.jpg")
    if out == video or (out.exists() and out.samefile(video)):
        raise StudioError("確認シートには入力動画と別の出力先を指定してください")
    if args.at is None:
        count = args.count if args.count is not None else 6
        media_mod.video_sheet(video, out, dur, count=count, cols=3, tile_width=480)
        details = f"{count} コマ"
    else:
        track_duration = st.get("duration")
        if track_duration and track_duration != "N/A":
            dur = float(track_duration)
        start = media_mod.video_window_sheet(video, out, args.at, None, dur)
        details = f"{start:.3f}秒から連続9コマ。短い素材は末尾まで"
    rel_v = video.relative_to(ROOT) if video.is_relative_to(ROOT) else video
    rel_o = out.relative_to(ROOT) if out.is_relative_to(ROOT) else out
    log(f"検品: {rel_v}")
    log(f"  映像: {st.get('width')}x{st.get('height')} / {st.get('r_frame_rate')}fps / {dur:.2f}s / {st.get('codec_name')} / {size_mb:.2f} MB")
    log(f"  音声: {audio_flag}")
    log(f"  確認シート: {rel_o}（{details}）")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="studio", description="Live3D: ComfyUI + MiniMax-H3 素材を1本の動画にまとめる")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check", help="必要なツールを確認").set_defaults(func=cmd_check)
    sub.add_parser("list", help="プロジェクトとショットの一覧").set_defaults(func=cmd_list)

    p = sub.add_parser("x-post", help="X の公開投稿を公式埋め込みから取得")
    p.add_argument("url", help="X または Twitter の公開投稿URL")
    p.set_defaults(func=x_post.command)

    p = sub.add_parser("new", help="テンプレートから新しいプロジェクトを作る")
    p.add_argument("name")
    p.set_defaults(func=cmd_new)

    def common(sp):
        sp.add_argument("project")
        sp.add_argument("--quality", "-q", default="draft", help="draft（既定・半分の解像度）/ final")
        sp.add_argument("--force", action="store_true", help="キャッシュを使わず作り直す")

    p = sub.add_parser("shot", help="ショット単体を変換（カンマ区切りで複数可）")
    common(p)
    p.add_argument("shot")
    p.set_defaults(func=cmd_shot)

    p = sub.add_parser("build", help="全ショットをつないで作品名付きの MP4 を作る")
    common(p)
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("qc", help="自動の品質検査（明るさ・黒コマ・止まり・音量・素材の出所）")
    common(p)
    p.set_defaults(func=cmd_qc)

    p = sub.add_parser("review", help="別の目で採点してもらうための一式（画像と依頼文）を作る")
    common(p)
    p.add_argument("--previous", type=Path, metavar="VIDEO", help="見比べる修正前の動画ファイル")
    p.add_argument("--reference", type=Path, metavar="VIDEO", help="目標の表現を確認する参考動画ファイル")
    p.set_defaults(func=cmd_review)

    p = sub.add_parser("inspect", help="動画単体の仕様と確認シートを作成")
    p.add_argument("video", help="確認したい .mp4 などの動画パス")
    p.add_argument("--out", default="", help="確認シートの出力先（省略時は動画と同じフォルダ）")
    sampling = p.add_mutually_exclusive_group()
    sampling.add_argument("--count", type=int, help="等間隔で抜くコマ数（既定 6）")
    sampling.add_argument("--at", type=float, metavar="SECONDS", help="指定時刻の前後を連続9コマで確認")
    p.set_defaults(func=cmd_inspect)

    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except StudioError as exc:
        log(f"エラー: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
