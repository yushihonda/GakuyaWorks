"""「森 大河 / MORI TAIGA」長体明朝＋ピンク加算発光テロップ描画ヘルパー（自己完結版）。"""

import glob
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

MINCHO_CANDS = glob.glob("/System/Library/Fonts/*明朝*.ttc")
MINCHO_PATH = MINCHO_CANDS[0] if MINCHO_CANDS else "/System/Library/Fonts/ヒラギノ明朝 ProN.ttc"
SERIF_PATH = "/System/Library/Fonts/Supplemental/PTSerif.ttc"


def load_bold_serif(size: int) -> ImageFont.FreeTypeFont:
    for idx in (1, 2, 0):
        try:
            f = ImageFont.truetype(SERIF_PATH, size, index=idx)
            name = " ".join(str(x) for x in f.getname()).lower()
            if "bold" in name and "italic" not in name:
                return f
        except Exception:
            pass
    try:
        return ImageFont.truetype(SERIF_PATH, size, index=0)
    except Exception:
        return ImageFont.truetype(MINCHO_PATH, size, index=1)


def render_condensed_text(text_items, font, stroke_w: int, cond_x: float, letter_gap: int = 2) -> Image.Image:
    tmp = Image.new("RGBA", (1400, 320), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tmp)
    cx, cy = 20, 20
    for ch, alpha in text_items:
        a = int(np.clip(alpha, 0.0, 1.0) * 255)
        draw.text(
            (cx, cy), ch, font=font,
            fill=(255, 255, 255, a),
            stroke_width=stroke_w,
            stroke_fill=(255, 255, 255, a),
        )
        bbox = draw.textbbox((cx, cy), ch, font=font, stroke_width=stroke_w)
        cx = bbox[2] + (18 if ch == " " else letter_gap)
    bbox = tmp.getbbox()
    if not bbox:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    crop = tmp.crop((bbox[0] - 4, bbox[1] - 4, bbox[2] + 4, bbox[3] + 4))
    new_w = max(1, int(round(crop.width * cond_x)))
    return crop.resize((new_w, crop.height), Image.LANCZOS)


def render_mori_telop(base_img: Image.Image, local_f: int) -> Image.Image:
    if local_f < 2:
        return base_img
    w, h = base_img.size
    sx, sy = w / 1280.0, h / 720.0

    font_jp = ImageFont.truetype(MINCHO_PATH, int(116 * sy), index=1)
    font_en = load_bold_serif(int(60 * sy))

    if local_f < 5:
        jp_items, en_text = [("森", 1.0)], ("MORI" if local_f >= 3 else "")
    elif local_f < 9:
        jp_items, en_text = [("森", 1.0), (" ", 1.0), ("大", 0.45), ("河", 1.0)], "MORI TAIGA"
    elif local_f < 12:
        jp_items, en_text = [("森", 1.0), (" ", 1.0), ("大", 0.88), ("河", 1.0)], "MORI TAIGA"
    else:
        jp_items, en_text = [("森", 1.0), (" ", 1.0), ("大", 1.0), ("河", 1.0)], "MORI TAIGA"

    jp_img = render_condensed_text(jp_items, font_jp, stroke_w=max(3, int(4 * sy)), cond_x=0.78, letter_gap=int(4 * sx))
    en_items = [(ch, 1.0) for ch in en_text]
    en_img = render_condensed_text(en_items, font_en, stroke_w=max(2, int(2.5 * sy)), cond_x=0.75, letter_gap=int(2 * sx)) if en_text else None

    x0, y_jp = int(68 * sx), int(46 * sy)
    y_en = y_jp + jp_img.height + int(10 * sy)

    text_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    text_layer.paste(jp_img, (x0, y_jp), jp_img)
    if en_img is not None:
        text_layer.paste(en_img, (x0 + int(4 * sx), y_en), en_img)

    t_arr = np.array(text_layer)
    shd_arr = np.zeros_like(t_arr)
    shd_arr[:, :, 3] = (t_arr[:, :, 3].astype(np.float32) * 0.96).astype(np.uint8)
    shd_raw = Image.fromarray(shd_arr)
    shadow_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shadow_layer.paste(shd_raw, (int(5 * sx), int(5 * sy)), shd_raw)
    shadow_layer.paste(shd_raw, (int(9 * sx), int(9 * sy)), shd_raw)
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(1.4))

    out = Image.alpha_composite(base_img.convert("RGBA"), shadow_layer)
    out = Image.alpha_composite(out, text_layer)
    out_rgb = np.array(out.convert("RGB"), dtype=np.float32)

    glow_rgb = np.zeros_like(out_rgb)
    text_w = max(jp_img.width, en_img.width if en_img else 0)
    xs = np.arange(w, dtype=np.float32)[None, :]

    if 2 <= local_f <= 9:
        env = float(np.clip(1.0 - abs(local_f - 4.5) / 5.0, 0.0, 1.0)) ** 1.3
        g_mask = Image.fromarray(t_arr[:, :, 3])
        g_wide = np.array(g_mask.filter(ImageFilter.GaussianBlur(int(16 * sx))), dtype=np.float32) / 255.0
        g_mid = np.array(g_mask.filter(ImageFilter.GaussianBlur(int(6 * sx))), dtype=np.float32) / 255.0
        glow_rgb[:, :, 0] += (g_wide * 210.0 * 0.7 + g_mid * 210.0 * 0.65) * env
        glow_rgb[:, :, 1] += (g_wide * 35.0 * 0.7 + g_mid * 110.0 * 0.65) * env
        glow_rgb[:, :, 2] += (g_wide * 185.0 * 0.7 + g_mid * 220.0 * 0.65) * env

    if 11 <= local_f <= 23:
        prog = (local_f - 11) / 12.0
        sweep_x = x0 - int(30 * sx) + prog * (text_w + int(90 * sx))
        band = np.clip(1.0 - np.abs(xs - sweep_x) / max(1.0, int(165 * sx)), 0.0, 1.0) ** 1.4
        edge_env = float(np.clip(min((local_f - 10) / 2.5, (24 - local_f) / 2.5), 0.0, 1.0))
        a_band = (t_arr[:, :, 3].astype(np.float32) / 255.0) * band * edge_env
        m_img = Image.fromarray(np.clip(a_band * 255.0, 0, 255).astype(np.uint8))
        g_wide = np.array(m_img.filter(ImageFilter.GaussianBlur(int(26 * sx))), dtype=np.float32) / 255.0
        g_mid = np.array(m_img.filter(ImageFilter.GaussianBlur(int(10 * sx))), dtype=np.float32) / 255.0
        g_core = np.array(m_img.filter(ImageFilter.GaussianBlur(int(3 * sx))), dtype=np.float32) / 255.0
        glow_rgb[:, :, 0] += g_wide * 280.0 + g_mid * 240.0 + g_core * 180.0
        glow_rgb[:, :, 1] += g_wide * 30.0 + g_mid * 90.0 + g_core * 160.0
        glow_rgb[:, :, 2] += g_wide * 245.0 + g_mid * 255.0 + g_core * 210.0

    a_subtle = Image.fromarray((t_arr[:, :, 3].astype(np.float32) * 0.25).astype(np.uint8))
    g_sub = np.array(a_subtle.filter(ImageFilter.GaussianBlur(int(6 * sx))), dtype=np.float32) / 255.0
    glow_rgb[:, :, 0] += g_sub * 110.0
    glow_rgb[:, :, 1] += g_sub * 25.0
    glow_rgb[:, :, 2] += g_sub * 95.0

    return Image.fromarray(np.clip(out_rgb + glow_rgb, 0.0, 255.0).astype(np.uint8))
