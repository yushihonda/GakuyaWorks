"""自動の品質検査。目で見る前に、数値で分かる問題を拾う。

見るもの:
  - 明るさ: 白飛び・黒つぶれ・暗すぎ・明るすぎ
  - 真っ黒なコマ、絵が止まっている区間
  - ナレーションがショットの尺からはみ出していないか
  - 仕上がりの音量と、音割れの恐れ
  - 使った素材の出所が台帳（assets/manifest.toml / projects/<名前>/assets.toml）に記録されているか

輝度は 16（黒）〜235（白）の範囲で測る。
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from .assemble import timeline
from .config import Project, resolve_asset
from .shots import Plan
from .tools import ROOT, find_exe, has_audio, log, probe_duration, run

PHOTO_BACKENDS = ("clip", "image")


def _segment(video: Path, start: float, duration: float) -> list[str | Path]:
    return ["-ss", f"{start:.6f}", "-t", f"{duration:.6f}", "-i", video]


def _luma(video: Path, start: float, duration: float) -> dict[str, float]:
    res = run(
        [
            find_exe("ffmpeg"), "-hide_banner", "-loglevel", "error", *_segment(video, start, duration),
            "-vf", "fps=4,scale=320:-2,signalstats,metadata=mode=print:file=-",
            "-an", "-f", "null", "-",
        ],
        capture=True,
    )
    values: dict[str, list[float]] = {}
    for key, raw in re.findall(r"lavfi\.signalstats\.(YAVG|YLOW|YHIGH)=([\d.]+)", res.stdout):
        values.setdefault(key, []).append(float(raw))
    return {key: sum(v) / len(v) for key, v in values.items() if v}


def _detect(video: Path, start: float, duration: float) -> tuple[float, float]:
    """(真っ黒な時間の合計, 止まっている時間の合計) を秒で返す。"""
    res = run(
        [
            find_exe("ffmpeg"), "-hide_banner", "-loglevel", "info", *_segment(video, start, duration),
            "-vf", "blackdetect=d=0.25:pix_th=0.08,freezedetect=n=-55dB:d=1.5",
            "-an", "-f", "null", "-",
        ],
        capture=True,
    )
    black = sum(float(x) for x in re.findall(r"black_duration:([\d.]+)", res.stderr))
    # 静止が動画の最後まで続くと終了の記録が出ないので、開始と終了を突き合わせて数える
    starts = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", res.stderr)]
    ends = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", res.stderr)]
    frozen = sum((ends[i] if i < len(ends) else duration) - at for i, at in enumerate(starts))
    return black, frozen


def _loudness(video: Path) -> dict[str, float] | None:
    res = run(
        [find_exe("ffmpeg"), "-hide_banner", "-loglevel", "info", "-i", video, "-vn", "-af", "loudnorm=print_format=json", "-f", "null", "-"],
        capture=True,
    )
    match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, re.S)
    if not match:
        return None
    data = json.loads(match.group(0))
    try:
        lufs, peak = float(data["input_i"]), float(data["input_tp"])
    except ValueError:
        return None
    if lufs == float("-inf"):  # 無音だと "-inf" が返る（float として読めてしまうので、ここで無音として扱う）
        return None
    return {"lufs": lufs, "peak": peak}


def _manifest_paths(project: Project) -> set[str]:
    paths: set[str] = set()
    for manifest in (ROOT / "assets" / "manifest.toml", project.dir / "assets.toml"):
        if manifest.is_file():
            with manifest.open("rb") as fh:
                for entry in tomllib.load(fh).get("asset") or []:
                    base = ROOT if manifest.parent.name == "assets" else project.dir
                    paths.add(str((base / str(entry.get("path", ""))).resolve()))
    return paths


def _used_assets(project: Project) -> list[Path]:
    used: list[Path] = []
    for shot in project.shots:
        if shot.raw.get("src"):
            used.append(resolve_asset(project, str(shot.raw["src"])))
    if project.audio.get("bgm"):
        used.append(resolve_asset(project, str(project.audio["bgm"])))
    for sfx in project.audio.get("sfx") or []:
        used.append(resolve_asset(project, str(sfx["file"])))
    return used


def run_qc(project: Project, quality: str, plans: list[Plan]) -> list[dict]:
    out_dir = project.out_dir(quality)
    out_dir.mkdir(parents=True, exist_ok=True)
    final = project.existing_video(quality)
    has_final = final.is_file()
    starts, _ = timeline(plans)
    issues: list[dict] = []

    def add(level: str, shot: str, message: str) -> None:
        issues.append({"level": level, "shot": shot, "message": message})

    for plan in plans:
        shot = plan.shot
        shot_dir = out_dir / "shots" / shot.id
        video = final if has_final else shot_dir / "shot.mp4"
        start = starts[shot.id] if has_final else 0.0
        if not video.is_file():
            add("error", shot.id, "まだ出力されていません")
            continue

        black, frozen = _detect(video, start, plan.duration)
        if black > 0.0:
            add("warn", shot.id, f"真っ黒なコマが合計 {black:.1f} 秒あります")
        if shot.backend in PHOTO_BACKENDS:
            luma = _luma(video, start, plan.duration)
            avg, low, high = luma.get("YAVG", 0.0), luma.get("YLOW", 0.0), luma.get("YHIGH", 0.0)
            if high >= 228:
                add("warn", shot.id, f"白飛び気味: 画面の1割以上がほぼ真っ白です（上位の明るさ {high:.0f}/235）")
            if avg > 185:
                add("warn", shot.id, f"全体に明るすぎます（平均 {avg:.0f}/235）")
            if avg < 42:
                add("warn", shot.id, f"全体に暗すぎます（平均 {avg:.0f}/235）")
            elif low <= 18 and avg < 70:
                add("info", shot.id, f"暗部がつぶれ気味です（下位の明るさ {low:.0f}）")
            if shot.backend != "image" and frozen > 0.0:
                add("warn", shot.id, f"絵が止まっている区間が合計 {frozen:.1f} 秒あります")

        if shot.keep_audio:
            source_has_audio = (
                has_audio(resolve_asset(project, shot.raw["src"]))
                if has_final else (shot_dir / "shot_audio.wav").is_file()
            )
            if not source_has_audio:
                add("warn", shot.id, "keep_audio = true ですが、元動画に音声トラックがありません")

        if plan.narration is not None:
            over = shot.narration_delay + probe_duration(plan.narration) - plan.duration
            if over > 0.05:
                add("warn", shot.id, f"ナレーションが尺より {over:.1f} 秒長く、次のショットにかぶります（fit_narration = true か duration を延ばす）")

    if has_final:
        loud = _loudness(final)
        target = float(project.finish["loudness"])
        if loud is None:
            add("info", "final", "音声がありません（無音）")
        else:
            if abs(loud["lufs"] - target) > 3.0:
                add("warn", "final", f"音量が目標から外れています（{loud['lufs']:.1f} LUFS、目標 {target:.0f}）")
            if loud["peak"] > -0.8:
                add("warn", "final", f"音割れの恐れがあります（ピーク {loud['peak']:.1f} dBTP）")

    listed = _manifest_paths(project)
    for path in _used_assets(project):
        if str(path.resolve()) not in listed:
            rel = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
            add("warn", "assets", f"素材の出所が未記録です: {rel}（assets.toml または assets/manifest.toml に入手元とライセンスを書く）")

    (out_dir / "qc.json").write_text(json.dumps(issues, ensure_ascii=False, indent=2), encoding="utf-8")
    return issues


def report(issues: list[dict]) -> int:
    """結果を表示し、error の件数を返す。"""
    marks = {"error": "NG  ", "warn": "注意", "info": "参考"}
    if not issues:
        log("品質検査: 問題は見つかりませんでした")
        return 0
    log(f"品質検査: {len(issues)} 件")
    for level in ("error", "warn", "info"):
        for issue in issues:
            if issue["level"] == level:
                log(f"  {marks[level]} [{issue['shot']}] {issue['message']}")
    return sum(1 for issue in issues if issue["level"] == "error")
