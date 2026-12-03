"""ffmpeg を使う共通処理: 確認用コンタクトシートの作成。"""

from __future__ import annotations

import json
import shutil
import tempfile
from bisect import bisect_left
from math import isfinite
from pathlib import Path

from .tools import StudioError, ffmpeg, find_exe, run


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


def video_sheet(
    video: Path, out: Path, duration: float, *, start: float = 0.0,
    count: int = 12, cols: int = 4, tile_width: int = 400,
) -> Path:
    """動画から等間隔に count 枚抜いて1枚にまとめる。"""
    with tempfile.TemporaryDirectory(prefix="l3d_vsheet_") as tmp:
        tmp_dir = Path(tmp)
        images: list[Path] = []
        for i in range(count):
            t = start + duration * (i + 0.5) / count
            img = tmp_dir / f"v_{i:03d}.jpg"
            ffmpeg(["-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-update", "1", "-q:v", "3", str(img)])
            if img.is_file():
                images.append(img)
        return contact_sheet(images, out, cols=cols, tile_width=tile_width)


def video_window_sheet(video: Path, out: Path, at: float, fps: float | None, duration: float) -> float:
    """指定時刻の前後を含む連続9コマを並べ、抽出の開始時刻を返す。"""
    if not isfinite(at) or not 0 <= at < duration:
        raise StudioError(f"確認時刻は動画の範囲内（0以上、{duration:.3f}秒未満）で指定してください")
    count = 9
    offsets = []
    select = ""
    if fps is None:
        # 単体検品では可変フレームレート素材でも前後の実フレームを選ぶ。
        probe = run(
            [find_exe("ffprobe"), "-v", "error", "-select_streams", "V:0", "-show_frames",
             "-show_entries", "frame=best_effort_timestamp_time", "-of", "json", video],
            capture=True,
        )
        rows = json.loads(probe.stdout).get("frames", [])
        if not rows or any("best_effort_timestamp_time" not in row for row in rows):
            raise StudioError("連続コマに必要な映像の時刻を取得できません")
        times = [float(row["best_effort_timestamp_time"]) for row in rows]
        first = times[0]
        center = min(bisect_left(times, at + first), len(times) - 1)
        if center and abs(times[center - 1] - first - at) < abs(times[center] - first - at):
            center -= 1
        start_frame = min(max(0, center - count // 2), max(0, len(times) - count))
        start = times[start_frame] - first
        select = f"select=between(n\\,{start_frame}\\,{start_frame + count - 1}),"
    else:
        if not isfinite(fps) or fps <= 0:
            raise StudioError("有効なフレームレートが必要です")
        start_frame = min(max(0, round(at * fps) - count // 2), max(0, round(duration * fps) - count))
        start = start_frame / fps
        offsets = ["-ss", f"{max(0, start - 1e-6):.9f}"]
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="l3d_window_", dir=out.parent) as tmp:
        sheet = Path(tmp) / out.name
        ffmpeg([
            *offsets, "-i", video, "-map", "0:V:0",
            "-vf", f"{select}scale=480:-2,setsar=1,tile=3x3:nb_frames={count}:padding=6:margin=6:color=0x202020",
            "-frames:v", "1", "-update", "1", "-q:v", "2", sheet,
        ])
        if not sheet.is_file():
            raise StudioError(f"{at:.3f}秒付近の連続コマを取得できません")
        sheet.replace(out)
    return start
