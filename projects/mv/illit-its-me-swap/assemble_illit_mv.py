"""ILLIT 'It's Me' 17.5s 11-segment character-swap assembler + visual QC sheet generator."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
CLIPS_DIR = ROOT / "clips"
SCRATCH_ORIG = Path(
    "/Users/hondayushi/.gemini/antigravity/brain/7566ead7-7cc1-48a7-88f6-63f51d6b4fee/scratch/illit_frames"
)
QC_DIR = Path(
    "/Users/hondayushi/.gemini/antigravity/brain/7566ead7-7cc1-48a7-88f6-63f51d6b4fee/scratch/illit_qc"
)
OUT_MP4 = CLIPS_DIR / "illit_swap_assembled_17s.mp4"
SRC_WAV = ROOT / "audio" / "source_full.wav"

SEGMENTS = [
    ("illit_01_wide1", 0, 29),
    ("illit_02_cu1", 30, 68),
    ("illit_03_mid1", 69, 103),
    ("illit_04_cu2", 104, 127),
    ("illit_05_kick", 128, 264),
    ("illit_06_high1", 265, 303),
    ("illit_07_cu3", 304, 327),
    ("illit_08_wide2", 328, 362),
    ("illit_09_high2", 363, 383),
    ("illit_10_street", 384, 420),
]

HERO_CUS = {"illit_02_cu1", "illit_04_cu2", "illit_07_cu3", "illit_10_street"}


def find_ffmpeg() -> str:
    for cand in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "ffmpeg"):
        if cand == "ffmpeg" or os.path.exists(cand):
            return cand
    return "ffmpeg"


def main() -> None:
    ffmpeg = find_ffmpeg()
    QC_DIR.mkdir(parents=True, exist_ok=True)
    frames_out = QC_DIR / "assembled_frames"
    frames_out.mkdir(parents=True, exist_ok=True)
    for old in frames_out.glob("f_*.png"):
        old.unlink()

    all_rows_img: list[tuple[str, list[tuple[int, Path, Path]]]] = []
    hero_rows_img: list[tuple[str, list[tuple[int, Path, Path]]]] = []

    missing = [sid for sid, _, _ in SEGMENTS if not (CLIPS_DIR / f"{sid}.mp4").exists()]
    if missing:
        raise SystemExit(f"Missing generated clips: {missing}")

    total_written = 0
    for sid, s, e in SEGMENTS:
        need = e - s + 1
        src_clip = CLIPS_DIR / f"{sid}.mp4"
        tmp_dir = QC_DIR / f"tmp_{sid}"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        for old in tmp_dir.glob("*.png"):
            old.unlink()

        subprocess.run(
            [
                ffmpeg, "-y", "-v", "error", "-i", str(src_clip),
                "-vf", "scale=1280:720:flags=lanczos",
                "-start_number", "0", str(tmp_dir / "c_%04d.png"),
            ],
            check=True,
        )
        gen_frames = sorted(tmp_dir.glob("c_*.png"))
        if not gen_frames:
            raise SystemExit(f"No frames extracted from {src_clip}")
        print(f"[{sid}] range={s}..{e} need={need} generated={len(gen_frames)}")

        usable_len = len(gen_frames)
        for i in range(need):
            src_f = gen_frames[min(i, usable_len - 1)]
            dst_f = frames_out / f"f_{s + i:04d}.png"
            dst_f.write_bytes(src_f.read_bytes())
            total_written += 1

        sample_idx = sorted({s, (s + e) // 2, e})
        triplets = [
            (fi, SCRATCH_ORIG / f"f_{fi:04d}.png", frames_out / f"f_{fi:04d}.png")
            for fi in sample_idx
        ]
        all_rows_img.append((sid, triplets))
        if sid in HERO_CUS:
            # 5 samples for hero close-ups
            pts = sorted({
                s,
                s + (e - s) // 4,
                (s + e) // 2,
                s + (3 * (e - s)) // 4,
                e,
            })
            hero_rows_img.append((
                sid,
                [(fi, SCRATCH_ORIG / f"f_{fi:04d}.png", frames_out / f"f_{fi:04d}.png") for fi in pts],
            ))

    assert total_written == 421, f"Expected 421 frames, got {total_written}"

    # Encode assembled video with original source audio (exact 421 frames, no frame drop)
    subprocess.run(
        [
            ffmpeg, "-y", "-v", "error",
            "-framerate", "24000/1001",
            "-i", str(frames_out / "f_%04d.png"),
            "-i", str(SRC_WAV),
            "-c:v", "libx264", "-preset", "medium", "-crf", "16",
            "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            str(OUT_MP4),
        ],
        check=True,
    )
    print(f"Assembled {total_written} frames -> {OUT_MP4} ({OUT_MP4.stat().st_size / 1e6:.2f} MB)")

    # Build ORIG vs SWAP overview sheet (all 11 segments, 3 pairs per row -> 6 thumbs wide)
    tw, th = 320, 180
    sheet = Image.new("RGB", (tw * 6, th * len(all_rows_img)), (18, 18, 22))
    draw = ImageDraw.Draw(sheet)
    for r, (sid, triplets) in enumerate(all_rows_img):
        for c, (fi, orig_p, swap_p) in enumerate(triplets):
            if orig_p.exists():
                im_o = Image.open(orig_p).resize((tw, th), Image.Resampling.LANCZOS)
                sheet.paste(im_o, (c * 2 * tw, r * th))
            im_s = Image.open(swap_p).resize((tw, th), Image.Resampling.LANCZOS)
            sheet.paste(im_s, ((c * 2 + 1) * tw, r * th))
            draw.rectangle([c * 2 * tw, r * th, c * 2 * tw + 165, r * th + 18], fill=(0, 0, 0))
            draw.text((c * 2 * tw + 4, r * th + 3), f"ORIG {sid} f={fi}", fill=(220, 220, 220))
            draw.rectangle([(c * 2 + 1) * tw, r * th, (c * 2 + 1) * tw + 165, r * th + 18], fill=(0, 70, 0))
            draw.text(((c * 2 + 1) * tw + 4, r * th + 3), f"SWAP {sid} f={fi}", fill=(255, 255, 160))
    overview_p = QC_DIR / "orig_vs_swap_all11.jpg"
    sheet.save(overview_p, quality=92)
    print(f"Saved overview sheet -> {overview_p}")

    # Build Hero Close-Up high-res comparison sheet (4 cuts, ORIG top row + SWAP bottom row per cut)
    htw, hth = 384, 216
    hero_sheet = Image.new("RGB", (htw * 5, hth * 2 * len(hero_rows_img)), (18, 18, 22))
    hdraw = ImageDraw.Draw(hero_sheet)
    for r, (sid, pts) in enumerate(hero_rows_img):
        y_o = (r * 2) * hth
        y_s = (r * 2 + 1) * hth
        for c, (fi, orig_p, swap_p) in enumerate(pts[:5]):
            x = c * htw
            if orig_p.exists():
                hero_sheet.paste(Image.open(orig_p).resize((htw, hth), Image.Resampling.LANCZOS), (x, y_o))
            hero_sheet.paste(Image.open(swap_p).resize((htw, hth), Image.Resampling.LANCZOS), (x, y_s))
            hdraw.rectangle([x, y_o, x + 175, y_o + 20], fill=(0, 0, 0))
            hdraw.text((x + 4, y_o + 4), f"ORIG {sid} f={fi}", fill=(220, 220, 220))
            hdraw.rectangle([x, y_s, x + 175, y_s + 20], fill=(0, 70, 0))
            hdraw.text((x + 4, y_s + 4), f"SWAP {sid} f={fi}", fill=(255, 255, 160))
    hero_p = QC_DIR / "orig_vs_swap_hero_cu.jpg"
    hero_sheet.save(hero_p, quality=93)
    print(f"Saved hero CU sheet -> {hero_p}")


if __name__ == "__main__":
    main()
