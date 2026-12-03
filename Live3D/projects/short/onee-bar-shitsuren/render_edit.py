import argparse
import json
import math
import subprocess
import tomllib
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[4]
PROJECT = ROOT / "Live3D/projects/short/onee-bar-shitsuren"
WORK = ROOT / "Live3D/output/short/onee-bar-shitsuren/work"
VIDEO_SIZE = (1080, 1920)
FONT_DIR = Path("C:/Windows/Fonts")
FPS = 30
INTRO_FRAMES = 91
APPEARANCE_FRAMES = 63
CHARACTER = tomllib.loads((ROOT / "Live3D/characters/quiconda/character.toml").read_text(encoding="utf-8"))
STYLE = CHARACTER["style"]
PINK = STYLE["name_text"]
OUTLINE = STYLE["name_outline"]
WINE = STYLE["dialogue_background"]
CAPTION_LINES = {
    "cut02": ("振られて一か月。", "夜になると、自分を責めるのね。"),
    "cut03": ("それは反省じゃなくて、", "ただの自分いじめよ。"),
    "cut04": ("いい？ 合わなかっただけ。", "価値は減ってないの。"),
    "cut05": ("今日できたことを一つ数えて。", "起きたら合格よ。"),
    "cut06": ("泣きたい夜は泣きなさい。", "ここは、泣いていい店よ。"),
    "cut07": ("今日できたことを一つ、", "コメントで教えてちょうだい。"),
}


def font(filename, size, index=0):
    return ImageFont.truetype(FONT_DIR / filename, size, index=index)


def centered_box(image, lines, font_instance, bottom, *, background, color, stroke=0):
    draw = ImageDraw.Draw(image)
    content_width = math.ceil(max(draw.textlength(line, font=font_instance) for line in lines))
    line_height = round(font_instance.size * 1.5)
    pad_x, pad_y = 28, 18
    width = content_width + 2 * pad_x
    height = line_height * len(lines) + 2 * pad_y
    x = (VIDEO_SIZE[0] - width) // 2
    y = bottom - height
    if width > VIDEO_SIZE[0] * .89:
        raise ValueError(f"Caption outside safe width: {lines}")
    draw.rounded_rectangle((x, y, x + width, bottom), radius=9, fill=background)
    for row, line in enumerate(lines):
        draw.text((VIDEO_SIZE[0] // 2, y + pad_y + (row + .5) * line_height),
                  line, anchor="mm", font=font_instance, fill=color,
                  stroke_width=stroke, stroke_fill=OUTLINE)


def appearance_layer():
    image = Image.new("RGBA", VIDEO_SIZE)
    draw = ImageDraw.Draw(image)
    venue = CHARACTER["venue"]
    venue_font = font("meiryob.ttc", 40)
    venue_width = math.ceil(draw.textlength(venue, font=venue_font)) + 56
    draw.rounded_rectangle((86, 1110, 86 + venue_width, 1174), radius=9, fill=STYLE["venue_background"])
    draw.text((114, 1142), venue, anchor="lm", font=venue_font, fill="#f8cfdc")
    draw.text((86, 1216), CHARACTER["stage_name"], anchor="lm",
              font=font("HGRPP1.TTC", 63, index=1), fill=PINK,
              stroke_width=7, stroke_fill=OUTLINE)
    centered_box(image, ("失恋して1か月。", "まだ自分を責めちゃいます。", "どうしたらいいですか？"),
                 font("meiryob.ttc", 52), 1632, background=STYLE["question_background"], color=STYLE["question_text"])
    return image


def dialogue_layer(shot_id):
    image = Image.new("RGBA", VIDEO_SIZE)
    centered_box(image, CAPTION_LINES[shot_id], font("meiryob.ttc", 52), 1632,
                 background=WINE, color=PINK, stroke=3)
    return image


def disclosure_layer():
    image = Image.new("RGBA", VIDEO_SIZE)
    centered_box(image, ("※架空の相談・AI生成",), font("meiryo.ttc", 34), 1724,
                 background="#24141e", color="#fff0f5")
    return image


def sparkle(draw, x, y, radius, opacity):
    points = [(x, y - radius), (x + radius * .18, y - radius * .18),
              (x + radius, y), (x + radius * .18, y + radius * .18),
              (x, y + radius), (x - radius * .18, y + radius * .18),
              (x - radius, y), (x - radius * .18, y - radius * .18)]
    draw.polygon(points, fill=(255, 239, 190, opacity))


def title_frames():
    base = Image.new("RGB", VIDEO_SIZE, "black")
    width, _ = VIDEO_SIZE
    draw = ImageDraw.Draw(base)
    draw.text((width // 2, 218), "クイコンダママの失恋相談",
              anchor="mm", font=font("meiryob.ttc", 51), fill="#f2d5a5")
    groups = (
        (4, "自分を責めるの、", 792, font("yumindb.ttf", 78), STYLE["title_text"]),
        (41, "もう十分", 947, font("yumindb.ttf", 104), "#ffdf92"),
        (57, "やったでしょ。", 1099, font("yumindb.ttf", 78), STYLE["title_text"]),
    )
    for index in range(INTRO_FRAMES):
        image = base.copy()
        draw = ImageDraw.Draw(image)
        for start, text, y, face, color in groups:
            if index < start:
                continue
            progress = min(1.0, (index - start + 1) / 10)
            fill = tuple(round(value * progress) for value in ImageColor.getrgb(color))
            draw.text((width // 2, y + round(10 * (1 - progress))), text,
                      anchor="mm", font=face, fill=fill)
        spark_progress = (index - 41) / 15
        if 0 <= spark_progress <= 1:
            shine = ImageDraw.Draw(image, "RGBA")
            for x, y, size in ((749, 879, 27), (330, 995, 16)):
                sparkle(shine, x, y, size * (.3 + .7 * math.sin(spark_progress * math.pi)),
                        round(236 * math.sin(spark_progress * math.pi)))
        yield image


def ffmpeg(arguments, **kwargs):
    return subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", *arguments],
                          check=True, **kwargs)


def render_title(destination):
    command = [
        "ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "rawvideo",
        "-pixel_format", "rgb24", "-video_size", "1080x1920", "-framerate", str(FPS),
        "-i", "-", "-an", "-c:v", "libx264", "-threads", "4", "-preset", "fast",
        "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(destination),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as process:
        for frame in title_frames():
            process.stdin.write(frame.tobytes())
        process.stdin.close()
        status = process.wait()
        if status:
            raise subprocess.CalledProcessError(status, command)


def render_dialogue(shot, timing, layer_dir, destination):
    shot_id = shot["id"]
    source = PROJECT / "clips" / (shot_id + ".mp4")
    if shot_id == "cut04":
        from reframe_cut04 import OUTPUT, reframe

        if not OUTPUT.is_file() or source.stat().st_mtime_ns > OUTPUT.stat().st_mtime_ns:
            reframe()
        source = OUTPUT
    if "".join(CAPTION_LINES[shot_id]) != timing["text"]:
        raise ValueError(f"Caption does not match the approved dialogue: {shot_id}")
    dialogue = layer_dir / (shot_id + ".png")
    dialogue_layer(shot_id).save(dialogue)
    frames = round(shot["duration"] * FPS)
    start = math.ceil(shot["narration_delay"] * FPS)
    end = min(frames - 1, math.ceil((shot["narration_delay"] + timing["audio_seconds"] + .14) * FPS))
    layers = [(dialogue, start, end)]
    if shot_id == "cut02":
        appearance = layer_dir / "appearance.png"
        appearance_layer().save(appearance)
        layers.insert(0, (appearance, 0, APPEARANCE_FRAMES - 1))
    if shot_id == "cut07":
        disclosure = layer_dir / "disclosure.png"
        disclosure_layer().save(disclosure)
        layers.append((disclosure, 0, frames - 1))

    video_input = ["-i", str(source)]
    filters = ["[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
               "crop=1080:1920,fps=30,setsar=1[base]"]
    link = "base"
    for index, (layer, first, last) in enumerate(layers, start=1):
        video_input.extend(["-loop", "1", "-framerate", str(FPS), "-i", str(layer)])
        filters.append(f"[{link}][{index}:v]overlay=enable='between(n,{first},{last})'[layer{index}]")
        link = f"layer{index}"
    ffmpeg([*video_input, "-filter_complex_threads", "2", "-filter_complex", ";".join(filters),
            "-map", f"[{link}]", "-frames:v", str(frames), "-an", "-c:v", "libx264",
            "-threads", "4", "-preset", "fast", "-crf", "16",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(destination)])


def main():
    parser = argparse.ArgumentParser(description="Apply the approved Japanese titles and dialogue captions.")
    parser.add_argument("cuts", nargs="*", metavar="CUT")
    requested = parser.parse_args().cuts
    for cut in requested:
        if cut not in {"cut01", *CAPTION_LINES}:
            parser.error(f"Unknown cut: {cut}")
    cuts = requested or ["cut01", *CAPTION_LINES]
    manifest = tomllib.loads((PROJECT / "project.toml").read_text(encoding="utf-8"))
    shots = {item["id"]: item for item in manifest["shots"]}
    timeline = {item["id"]: item for item in json.loads((WORK / "timeline.json").read_text(encoding="utf-8"))}
    layer_dir = WORK / "graphics"
    layer_dir.mkdir(exist_ok=True)
    for shot_id in cuts:
        destination = (PROJECT / shots[shot_id]["src"]).resolve()
        destination.parent.mkdir(exist_ok=True)
        temporary = destination.with_suffix(".tmp.mp4")
        try:
            if shot_id == "cut01":
                render_title(temporary)
            else:
                render_dialogue(shots[shot_id], timeline[shot_id], layer_dir, temporary)
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)
        print(f"{shot_id}: {destination}", flush=True)


if __name__ == "__main__":
    main()
