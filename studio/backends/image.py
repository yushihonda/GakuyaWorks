"""Image backend: 静止画をショットにする。zoom を指定するとゆっくり寄る／引く。

shot の項目: src（必須） / zoom（終了時の倍率, 既定 1.0 = 動きなし。1 未満なら引き）。
"""

from __future__ import annotations

from ..tools import StudioError, ffmpeg


def render(job: dict) -> None:
    w, h, fps = job["width"], job["height"], job["fps"]
    frames = int(job["frames"])
    zoom = float(job.get("zoom", 1.0))
    if zoom <= 0.0:
        raise StudioError(f"image ショットの zoom は正の数にしてください（{zoom}）")
    fit = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1"
    if abs(zoom - 1.0) < 1e-3:
        vf = f"{fit},fps={fps}"
    else:
        # zoompan は整数座標で動くため、4倍に拡大してから動かして揺れを抑える
        z0, z1 = (1.0, zoom) if zoom > 1.0 else (1.0 / zoom, 1.0)
        span = max(1, frames - 1)
        expr = f"{z0:.5f}+({z1 - z0:.5f})*on/{span}"
        vf = (
            f"{fit},scale={w * 4}:{h * 4},"
            f"zoompan=z='{expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={w}x{h}:fps={fps}"
        )
    ffmpeg(
        [
            "-loop", "1", "-framerate", str(fps),
            "-i", job["src"],
            "-frames:v", str(frames),
            "-vf", vf,
            "-an",
            "-c:v", "libx264", "-preset", "medium", "-crf", str(job["crf"]),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            job["out"],
        ]
    )
