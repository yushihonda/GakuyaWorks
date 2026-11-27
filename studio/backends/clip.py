"""Clip backend: 既存の動画ファイルをショットとして取り込む（Colab の MiniMax-H3 生成動画・実写など）。

shot の項目:
  src（必須） / start（秒, 既定 0） / keep_audio（既定 false: 元動画の音声を残す） / audio_gain（既定 1.0）
尺が足りなければ最後のコマで止める。
"""

from __future__ import annotations

from pathlib import Path

from ..audio import SAMPLE_RATE
from ..tools import ffmpeg, has_audio


def render(job: dict) -> None:
    w, h, fps = job["width"], job["height"], job["fps"]
    duration = float(job["duration"])
    start = float(job.get("start", 0.0))
    vf = (
        f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},setsar=1,"
        f"tpad=stop_mode=clone:stop_duration={duration:.3f}"
    )
    ffmpeg(
        [
            "-ss", f"{start:.3f}",
            "-i", job["src"],
            "-t", f"{duration:.3f}",
            "-vf", vf,
            "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", str(job["crf"]),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            job["out"],
        ]
    )

    audio_out = Path(job["audio_out"])
    if job.get("keep_audio") and has_audio(Path(job["src"])):
        fade = min(0.05, duration * 0.25)
        af = (
            f"aresample={SAMPLE_RATE},aformat=channel_layouts=stereo,"
            f"apad,atrim=0:{duration:.3f},"
            f"afade=t=in:st=0:d={fade:.3f},afade=t=out:st={max(0.0, duration - fade):.3f}:d={fade:.3f}"
        )
        ffmpeg(
            [
                "-ss", f"{start:.3f}",
                "-i", job["src"],
                "-t", f"{duration:.3f}",
                "-vn",
                "-af", af,
                "-ar", str(SAMPLE_RATE),
                "-ac", "2",
                str(audio_out),
            ]
        )
    else:
        audio_out.unlink(missing_ok=True)
