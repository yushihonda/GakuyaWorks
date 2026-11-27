"""ffmpeg を使う共通処理: 確認用コンタクトシートの作成。"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from .tools import StudioError, ffmpeg


def contact_sheet(images: list[Path], out: Path, *, cols: int = 3, tile_width: int = 480) -> Path:
    """画像を等間隔に並べた1枚を作る（目視確認用）。"""
    if not images:
        raise StudioError("コンタクトシートにする画像がありません")
    rows = (len(images) + cols - 1) // cols
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="l3d_sheet_") as tmp:
        tmp_dir = Path(tmp)
        suffix = images[0].suffix
        for i, src in enumerate(images):
            shutil.copyfile(src, tmp_dir / f"s_{i:03d}{suffix}")
        ffmpeg(
            [
                "-framerate", "1",
                "-i", str(tmp_dir / f"s_%03d{suffix}"),
                "-vf", f"scale={tile_width}:-2,tile={cols}x{rows}:padding=6:margin=6:color=0x202020",
                "-frames:v", "1", "-update", "1",
                str(out),
            ]
        )
    return out


def video_sheet(video: Path, out: Path, duration: float, *, count: int = 12, cols: int = 4, tile_width: int = 400) -> Path:
    """動画から等間隔に count 枚抜いて1枚にまとめる。"""
    with tempfile.TemporaryDirectory(prefix="l3d_vsheet_") as tmp:
        tmp_dir = Path(tmp)
        images: list[Path] = []
        for i in range(count):
            t = duration * (i + 0.5) / count
            img = tmp_dir / f"v_{i:03d}.jpg"
            ffmpeg(["-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-update", "1", "-q:v", "3", str(img)])
            if img.is_file():
                images.append(img)
        return contact_sheet(images, out, cols=cols, tile_width=tile_width)
