"""M!LK「好きすぎて滅！」19秒 最強融合版（MiniMax-H3 Character Swap LoRA V1.5 + AudioLock × Wan 差し替え）。
- Cut 04（f=43..59）: 1パス純 H3 Character Swap LoRA V1.5（h3s_04_seats5.mp4）
- Cut 06（f=88..111）: 1パス純 H3 Character Swap LoRA V1.5（h3s_06_title5.mp4）— マスク合成不要で元ロゴ放射ブラー・他4人・完璧な森さん頭高を1発再現
- Cut 09（f=178..212）: 純 H3 Character Swap LoRA V1.5 + AudioLock（h3s_09_clean.mp4）＋極太明朝ピンク発光「森 大河 / MORI TAIGA」
- Cut 10（f=213..253）: 純 H3 Character Swap LoRA V1.5 + AudioLock（h3s_10_mori_c2.mp4）— 実ボーカル完全リップシンク＆生きた歌唱表情
- Cut 02 / 03 / 05 / 15（青逆光ヘイズ+4%馴染み強化） / 16-17: Wan-Animate-2 / Wan 2.2 Mix 検証済み高忠実カット
- その他 8 カット（Cut 01 / 07 / 08 / 11 / 12 / 13a / 13b / 14）: 元 MV 100% 保持
"""

import glob
import os
import shutil
import subprocess
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = "/Users/hondayushi/workspaece/Movies/Live3D"
SCR = "/Users/hondayushi/.gemini/antigravity/brain/7566ead7-7cc1-48a7-88f6-63f51d6b4fee/scratch"
ORIG_FRAMES = f"{SCR}/mv_frames"
WAN_ASSEMBLED = f"{SCR}/wan_assembled_frames"
H3S_CLIPS = f"{ROOT}/projects/mv/mori-sukisugitemetsu-h3swap/clips"
OUT_FRAMES = f"{SCR}/h3swap_assembled_frames"
OUT_VIDEO = f"{H3S_CLIPS}/mori_mv_h3swap_assembled_19s.mp4"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from telop_mori import render_mori_telop


def extract_frames(mp4: str, dst_dir: str) -> list[str]:
    os.makedirs(dst_dir, exist_ok=True)
    subprocess.run(
        ["/opt/homebrew/bin/ffmpeg", "-y", "-v", "error", "-i", mp4,
         "-vf", "scale=1280:720:flags=lanczos", "-start_number", "0", f"{dst_dir}/f_%04d.png"],
        check=True,
    )
    return sorted(glob.glob(f"{dst_dir}/f_*.png"))


def add_subtle_blue_haze_c15(im: Image.Image, gf: int) -> Image.Image:
    """Cut 15（f=420..426）の森さん頭部のみ左右2名と大気感を完全一致させる薄い青逆光ヘイズ（+4%）を乗せる。"""
    arr = np.array(im, dtype=np.float32)
    h, w, _ = arr.shape
    cx = 630 + {420: 372, 421: 248, 422: 124, 423: 0, 424: -124, 425: -248, 426: -372}[gf]
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).ellipse((cx - 110, 15, cx + 110, 260), fill=255)
    a = (np.array(m.filter(ImageFilter.GaussianBlur(28)), dtype=np.float32) / 255.0)[:, :, None] * 0.06
    haze = np.array([75.0, 138.0, 185.0], dtype=np.float32)[None, None, :]
    out = arr * (1.0 - a) + haze * a
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def main():
    if os.path.exists(OUT_FRAMES):
        shutil.rmtree(OUT_FRAMES)
    os.makedirs(OUT_FRAMES)

    tmp = f"{SCR}/h3swap_ext_tmp"
    if os.path.exists(tmp):
        shutil.rmtree(tmp)
    os.makedirs(tmp)

    f_c04 = extract_frames(f"{H3S_CLIPS}/h3s_04_seats5.mp4", f"{tmp}/c04")
    f_c06 = extract_frames(f"{H3S_CLIPS}/h3s_06_title5.mp4", f"{tmp}/c06")
    f_c09 = extract_frames(f"{H3S_CLIPS}/h3s_09_clean.mp4", f"{tmp}/c09")
    f_c10 = extract_frames(f"{H3S_CLIPS}/h3s_10_mori_c2.mp4", f"{tmp}/c10")

    for f in range(456):
        dst = f"{OUT_FRAMES}/f_{f:04d}.png"
        # H3 Character Swap LoRA V1.5 純1パス生成カット（Cut 04 / 06 / 09 / 10）
        if 43 <= f <= 59:
            shutil.copyfile(f_c04[min(f - 43, len(f_c04) - 1)], dst)
        elif 88 <= f <= 111:
            shutil.copyfile(f_c06[min(f - 88, len(f_c06) - 1)], dst)
        elif 178 <= f <= 212:
            li = f - 178
            im = Image.open(f_c09[min(li, len(f_c09) - 1)]).convert("RGB")
            render_mori_telop(im, li).save(dst)
        elif 213 <= f <= 253:
            shutil.copyfile(f_c10[min(f - 213, len(f_c10) - 1)], dst)
        # Cut 15: Wan-Animate-2 高速パン + 薄い青逆光ヘイズ馴染ませ
        elif 420 <= f <= 426:
            im = Image.open(f"{WAN_ASSEMBLED}/f_{f:04d}.png").convert("RGB")
            add_subtle_blue_haze_c15(im, f).save(dst)
        # その他（Cut 02/03/05/16-17 の Wan 検証済みカット＋他4人専用8カット元MV）は wan_assembled_frames を継承
        else:
            shutil.copyfile(f"{WAN_ASSEMBLED}/f_{f:04d}.png", dst)

    shutil.rmtree(tmp)
    subprocess.run(
        ["/opt/homebrew/bin/ffmpeg", "-y", "-v", "error",
         "-framerate", "24000/1001", "-i", f"{OUT_FRAMES}/f_%04d.png",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "15", OUT_VIDEO],
        check=True,
    )
    print("ASSEMBLED_H3SWAP_19S_READY:", OUT_VIDEO)


if __name__ == "__main__":
    main()
