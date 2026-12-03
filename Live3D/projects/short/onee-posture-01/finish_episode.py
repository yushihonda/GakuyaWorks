"""Assemble the matched posture comparison and burn in episode overlays."""

import argparse
import os
import subprocess
import sys
import tomllib
import wave
from pathlib import Path


PROJECT = Path(__file__).resolve().parent
REPO = PROJECT.parents[2]
OUTPUT = REPO / "output" / "short" / "onee-posture-01" / "final"
VOICE_RATE = 48000

ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 756
PlayResY: 1344
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Heading,Yu Gothic,56,&H00FFFFFF,&H00FFFFFF,&H00231422,&H00000000,-1,0,0,0,100,100,0,0,1,4,1,8,45,45,188,1
Style: Hook,Yu Gothic,56,&H00FFFFFF,&H00FFFFFF,&H00231422,&H00000000,-1,0,0,0,100,100,0,0,1,4,1,5,45,45,0,1
Style: Lower,Yu Gothic,45,&H00FFFFFF,&H00FFFFFF,&H00231422,&H00000000,-1,0,0,0,100,100,0,0,1,4,1,2,45,45,285,1
Style: Verdict,Yu Gothic,50,&H00FFFFFF,&H00FFFFFF,&H00452A67,&H0030171E,-1,0,0,0,100,100,0,0,1,4.5,1,5,45,45,0,1
Style: Action,Yu Gothic,52,&H00FFFFFF,&H00FFFFFF,&H00231422,&H00000000,-1,0,0,0,100,100,0,0,1,4,1,5,45,45,0,1
Style: Label,Yu Gothic,34,&H00FFFFFF,&H00FFFFFF,&H00231422,&H00000000,-1,0,0,0,100,100,0,0,1,3,0,7,45,45,170,1
Style: Card,Yu Gothic,44,&H00281C22,&H00281C22,&H00F8F3F9,&H00F8F3F9,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ffmpeg(*args, cwd=None):
    subprocess.run(
        [os.environ.get("L3D_FFMPEG", "ffmpeg"), "-v", "error", "-y", *map(str, args)],
        check=True, cwd=cwd,
    )


def compose_postures(slouch, upright, dest, frames=(0, 0)):
    crops = []
    for index, frame in enumerate(frames):
        crops.append(
            f"[{index}:v]trim=start_frame={frame}:end_frame={frame + 1},setpts=PTS-STARTPTS,"
            "scale=756:1344:force_original_aspect_ratio=increase,crop=756:1344,setsar=1,"
            f"crop=378:1344:90:0[side{index}]"
        )
    filters = ";".join([
        *crops,
        "[side0][side1]hstack=inputs=2,pad=768:1344:6:0:#331f2d,"
        "drawbox=x=382:y=0:w=4:h=ih:color=#d3b985:t=fill",
    ])
    ffmpeg(
        "-i", slouch, "-i", upright,
        "-filter_complex", filters, "-frames:v", 1, "-update", 1, dest,
    )


def compare():
    with (PROJECT / "project.toml").open("rb") as file:
        shots = {shot["id"]: shot for shot in tomllib.load(file)["shots"]}
    compose_postures(
        PROJECT / shots["04_sit_slouch"]["src"], PROJECT / shots["07_sit_upright"]["src"],
        PROJECT / "refs" / "08a_compare.png", frames=(86, 86),
    )


def ass_time(seconds):
    centis = round(seconds * 100)
    minutes, rest = divmod(centis, 6000)
    seconds, fraction = divmod(rest, 100)
    return f"0:{minutes:02}:{seconds:02}.{fraction:02}"


def event(start, end, style, text, layer=0):
    return f"Dialogue: {layer},{ass_time(start)},{ass_time(end)},{style},,0,0,0,,{text}\n"


def write_overlay(shots, path):
    start = 0
    events = []
    for shot in shots:
        shot_id = shot["id"]
        end = start + shot["duration"]
        text = shot.get("caption")
        if shot_id in {"01a_slouch", "01b_upright"}:
            events.append(event(start, end, "Hook", r"{\pos(378,620)}姿勢、変えただけ。"))
        elif shot_id == "02_rule":
            reveal = start + 4.04
            events += [
                event(start + 0.15, reveal, "Heading", "ルール：顔も服も同じ"),
                event(reveal, end, "Heading", "変えるのは背筋だけ"),
            ]
        elif shot_id == "08a_compare":
            events += [
                event(start, end, "Label", r"{\pos(55,172)}猫背"),
                event(start, end, "Label", r"{\pos(423,172)}伸びた背筋"),
            ]
        elif shot_id == "10_comment":
            rect = (r"{\an7\move(50,918,50,824,0,280)\fad(180,120)\1c&HF8F3F9&\p1}"
                    "m 16 0 l 640 0 b 650 0 656 6 656 16 l 656 128 "
                    "b 656 138 650 144 640 144 l 16 144 b 6 144 0 138 0 128 "
                    "l 0 16 b 0 6 6 0 16 0")
            events += [
                event(start + 0.4, end - 0.08, "Card", rect),
                event(start + 0.4, end - 0.08, "Card",
                      r"{\move(378,990,378,896,0,280)\fad(180,120)}でも、自信なくて\N体が丸まっちゃう…", 1),
            ]
        elif text:
            style = "Label" if shot_id in {"03_walk_slouch", "06_walk_upright"} else "Lower"
            if shot_id in {"05_verdict", "08b_verdict"}:
                style = "Verdict"
                text = r"{\pos(378,632)}" + text
            elif shot_id == "13a_cta":
                style = "Action"
                text = r"{\pos(378,690)}どっちが好印象？\Nコメントして"
            events.append(event(start + shot.get("narration_delay", 0.0), end, style, text))
        start = end
    path.write_text(ASS_HEADER + "".join(events), encoding="utf-8")


def overlay():
    with (PROJECT / "project.toml").open("rb") as file:
        shots = tomllib.load(file)["shots"]
    write_overlay(shots, OUTPUT / "onee_captions.ass")
    sys.path.insert(0, str(REPO))
    from studio.config import load_project

    project = load_project("short/onee-posture-01")
    video = project.existing_video("final")
    filename = f"{project.video_path('final').stem}_字幕付き.mp4"
    ffmpeg(
        "-i", video, "-vf", "crop=756:1344,ass=onee_captions.ass",
        "-c:v", "libx264", "-preset", "medium", "-crf", 17, "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart", filename,
        cwd=OUTPUT,
    )


def dialogue_track():
    with (PROJECT / "project.toml").open("rb") as file:
        shots = tomllib.load(file)["shots"]
    output = REPO / "output" / "short" / "onee-posture-01" / "work" / "onee_dialogue_76s.wav"
    samples = bytearray(2 * round(sum(shot["duration"] for shot in shots) * VOICE_RATE))
    start = 0
    for shot in shots:
        if shot.get("narration_src"):
            at = start + shot.get("narration_delay", 0)
            with wave.open(str(PROJECT / shot["narration_src"]), "rb") as file:
                if (file.getframerate(), file.getnchannels(), file.getsampwidth()) != (VOICE_RATE, 1, 2):
                    raise ValueError(f"Expected 48kHz mono PCM16 for {shot['id']}")
                raw = file.readframes(file.getnframes())
            offset = 2 * round(at * VOICE_RATE)
            end = 2 * round((start + shot["duration"]) * VOICE_RATE)
            if offset + len(raw) > end:
                raise ValueError(f"Dialogue overflows {shot['id']}")
            samples[offset:offset + len(raw)] = raw
        start += shot["duration"]
    output.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output), "wb") as file:
        file.setparams((1, 2, VOICE_RATE, 0, "NONE", "not compressed"))
        file.writeframes(samples)
    print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    steps = {"comparison": compare, "overlay": overlay, "dialogue": dialogue_track}
    parser.add_argument("step", choices=tuple(steps))
    steps[parser.parse_args().step]()
