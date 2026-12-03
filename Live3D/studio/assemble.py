"""ショットをつなぎ、仕上げと音を加えた作品名付きの動画を保存する。"""

from __future__ import annotations

import math
from tempfile import TemporaryDirectory
from pathlib import Path

from . import audio, media
from .config import Project
from .shots import Plan
from .tools import ROOT, StudioError, ffmpeg, log


def timeline(plans: list[Plan]) -> tuple[dict[str, float], float]:
    """各ショットの開始時刻と全体の長さ（フェードの重なりを差し引く）。"""
    starts: dict[str, float] = {}
    t = 0.0
    for i, plan in enumerate(plans):
        if i > 0 and plan.shot.transition == "fade":
            t -= fade_duration(plans[i - 1], plan)
        starts[plan.shot.id] = t
        t += plan.duration
    return starts, t


def fade_duration(prev: Plan, cur: Plan) -> float:
    return max(0.05, min(cur.shot.transition_s, prev.duration * 0.5, cur.duration * 0.5))


def _finish_filters(project: Project, quality: str, total: float) -> list[str]:
    """全ショット共通の後処理。ショットごとの絵の質感やトーンをなじませる。"""
    finish = project.finish
    grain = float(project.settings(quality).get("grain", 0.0))
    out: list[str] = []
    contrast, saturation = float(finish["contrast"]), float(finish["saturation"])
    if abs(contrast - 1.0) > 1e-3 or abs(saturation - 1.0) > 1e-3:
        out.append(f"eq=contrast={contrast:.3f}:saturation={saturation:.3f}")
    vignette = max(0.0, min(1.0, float(finish["vignette"])))
    if vignette > 0.0:
        out.append(f"vignette=angle={vignette * math.pi / 3:.4f}")
    if grain > 0.0:
        out.append(f"noise=alls={grain:.1f}:allf=t")  # 時間で変化する細かな粒
    fade_in, fade_out = float(finish["fade_in"]), float(finish["fade_out"])
    if fade_in > 0.0:
        out.append(f"fade=t=in:st=0:d={fade_in:.3f}")
    if fade_out > 0.0:
        out.append(f"fade=t=out:st={max(0.0, total - fade_out):.3f}:d={fade_out:.3f}")
    return out


def assemble(project: Project, quality: str, plans: list[Plan], files: list[Path]) -> Path:
    out_dir = project.out_dir(quality)
    width, height = project.size(quality)
    fps = project.fps
    starts, total = timeline(plans)

    # --- 映像 ---
    args: list[str] = []
    filters: list[str] = []
    for i, path in enumerate(files):
        args += ["-i", str(path)]
        filters.append(f"[{i}:v]fps={fps},scale={width}:{height},setsar=1,format=yuv420p,settb=AVTB[v{i}]")
    current = "[v0]"
    length = plans[0].duration
    for i in range(1, len(plans)):
        label = f"[m{i}]"
        if plans[i].shot.transition == "fade":
            fade = fade_duration(plans[i - 1], plans[i])
            filters.append(
                f"{current}[v{i}]xfade=transition=fade:duration={fade:.3f}:offset={length - fade:.3f},"
                f"fps={fps},settb=AVTB{label}"
            )
            length += plans[i].duration - fade
        else:
            filters.append(f"{current}[v{i}]concat=n=2:v=1:a=0,fps={fps},settb=AVTB{label}")
            length += plans[i].duration
        current = label
    finish_filters = _finish_filters(project, quality, total)
    finish_filters.extend((f"trim=end_frame={round(total * fps)}", "format=yuv420p"))
    filters.append(f"{current}{','.join(finish_filters)}[vout]")
    # --- 音 ---
    items = [
        {"file": plan.narration, "at": starts[plan.shot.id] + plan.shot.narration_delay, "gain": 1.0, "role": "narration"}
        for plan in plans
        if plan.narration is not None
    ]
    for plan, rendered in zip(plans, files, strict=True):
        if plan.shot.keep_audio:
            clip_audio = rendered.with_name("shot_audio.wav")
            if clip_audio.is_file():
                items.append(
                    {"file": clip_audio, "at": starts[plan.shot.id], "gain": plan.shot.audio_gain, "role": "sfx"}
                )
    items += audio.extra_items(project, starts)
    mix_path = project.mix_path(quality)
    if any(item["file"].resolve() == mix_path.resolve() for item in items):
        raise StudioError("完成WAVの保存先には台詞やBGMの入力ファイルと別のパスを指定してください")

    final = project.video_path(quality)
    out_dir.mkdir(parents=True, exist_ok=True)
    mix_path.parent.mkdir(parents=True, exist_ok=True)
    with (
        TemporaryDirectory(prefix=".studio-mux-", dir=out_dir) as video_tmp,
        TemporaryDirectory(prefix=".studio-audio-", dir=mix_path.parent) as audio_tmp,
    ):
        mix = audio.mix(project, items, total, Path(audio_tmp) / "mix.wav")
        candidate = Path(video_tmp) / "video.mp4"
        ffmpeg(
            [
                *args, "-i", str(mix),
                "-filter_complex", ";".join(filters),
                "-map", "[vout]", "-map", f"{len(files)}:a:0",
                "-c:v", "libx264", "-preset", "slow" if quality == "final" else "medium",
                "-crf", str(project.settings(quality)["crf"]), "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                str(candidate),
            ]
        )
        mix.replace(mix_path)
        candidate.replace(final)
    sheet = media.video_sheet(final, out_dir / "final_sheet.jpg", total)
    log(f"\n完成: {final.relative_to(ROOT)}（{total:.1f}s, {width}x{height}, {fps}fps）")
    log(f"確認用: {sheet.relative_to(ROOT)}")
    for plan in plans:
        log(f"  {starts[plan.shot.id]:6.2f}s  {plan.shot.id}（{plan.duration:.2f}s, {plan.shot.backend}）")
    return final
