"""Prepare the approved drama voice and MiniMax-H3 inputs for this episode."""
import argparse
import hashlib
import json
import math
import tarfile
import tomllib
import wave
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
ROOT = PROJECT.parents[3]
VOICE = ROOT / "Voice/projects/short/onee-bar-shitsuren"
CHARACTER = ROOT / "Live3D/characters/quiconda"
PROFILE = ROOT / "Voice/characters/quiconda"
WORK = ROOT / "Live3D/output/short/onee-bar-shitsuren/work"


def read_toml(path):
    return tomllib.loads(path.read_text(encoding="utf-8"))


def verified(path, checksum):
    if not path.is_file():
        raise FileNotFoundError(f"Approved local asset is required: {path}")
    if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
        raise ValueError(f"Approved asset differs: {path}")
    return path


def pack(target, members):
    with tarfile.open(target, "w:gz", compresslevel=1) as archive:
        for path, name in members:
            archive.add(path, arcname=name)
    print(f"Prepared {target}")


def prepare_voice(profile):
    reference = verified(PROFILE / profile["reference_wav"], profile["reference_sha256"])
    pack(WORK / "onee_bar_shitsuren_voice_inputs.tar.gz", (
        (PROFILE / "voice.toml", "profile.toml"),
        (reference, "reference.wav"),
        (VOICE / "voice.toml", "episode.toml"),
        (VOICE / "dialogue.json", "dialogue.json"),
    ))


def speech_seconds(path):
    with wave.open(str(path), "rb") as audio:
        if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (48000, 1, 2):
            raise ValueError(f"Expected 48 kHz mono PCM WAV: {path}")
        return audio.getnframes() / 48000


def prepare_video(visual, episode, shots):
    cues = json.loads((PROJECT / "video-cues.json").read_text(encoding="utf-8"))
    members = []
    timeline = []
    approved = {}
    for shot_id, shot in shots.items():
        take = episode["approved"][shot_id]
        source = verified(VOICE / take["wav"], take["sha256"])
        duration = speech_seconds(source)
        if duration <= 0 or duration + shot["narration_delay"] > shot["duration"]:
            raise ValueError(f"Narration does not fit: {shot_id}")
        approved[shot_id] = (source, duration, take["sha256"])
    for shot_id, shot in shots.items():
        source, duration, digest = approved[shot_id]
        if (PROJECT / shot["narration_src"]).resolve() != source.resolve():
            raise ValueError(f"The project must use the approved Voice WAV: {shot_id}")
        info = {"id": shot_id, "text": shot["narration"], "duration": shot["duration"],
                "audio_seconds": duration, "lead": shot["narration_delay"], "source_wav_sha256": digest}
        if shot_id != "cut01":
            cue = next(item for item in cues if item["id"] == shot_id)
            if f'<d>[Japanese] {shot["narration"]}</d>' not in cue["prompt"]:
                raise ValueError(f"Approved dialogue differs from the video prompt: {shot_id}")
            frames = 5 + 17 * math.ceil((math.ceil(shot["duration"] * 24) - 5) / 17)
            prompt = f'integrated_multimodal_description: [Shot 1] {visual["prompt"]} {cue["prompt"]}'
            info.update(angle=cue["angle"], frames=frames, prompt=prompt, seed=cue["seed"])
            members.append((source, f"{shot_id}.wav"))
        timeline.append(info)

    for angle in sorted({item["angle"] for item in cues}):
        ref = visual["refs"][angle]
        source = verified(PROJECT / ref["file"], ref["sha256"])
        members.append((source, source.name))
    timeline_file = WORK / "timeline.json"
    timeline_file.write_text(json.dumps(timeline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    helper = ROOT / "Live3D/colab/cli_scripts/run_onee_audiolock_validation.py"
    methods = (PROJECT / "generate_video.py").read_text(encoding="utf-8")
    for label, cut_ids in (("pilot", ("cut02",)), ("rest", tuple(item["id"] for item in timeline[2:]))):
        script = methods + f'\n\nif __name__ == "__main__":\n    run({cut_ids!r})\n'
        (WORK / f"run_video_{label}.py").write_text(script, encoding="utf-8")
    pack(WORK / "onee_bar_shitsuren_inputs.tar.gz", (
        (timeline_file, "timeline.json"), (helper, helper.name), *members,
    ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", choices=("all", "voice", "video"), default="all")
    args = parser.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    manifest = read_toml(PROJECT / "project.toml")
    episode = read_toml(VOICE / "voice.toml")
    profile = read_toml(CHARACTER / "character.toml")
    shots = {shot["id"]: shot for shot in manifest["shots"]}
    if manifest["voice"]["character"] != episode["character"] or episode["character"] != profile["voice_character"]:
        raise ValueError("Voice and character settings do not match")
    dialogue = json.loads((VOICE / "dialogue.json").read_text(encoding="utf-8"))
    if [(line["id"], line["text"]) for line in dialogue] != [(key, value["narration"]) for key, value in shots.items()]:
        raise ValueError("Approved dialogue differs from the project")
    if args.mode in ("all", "voice"):
        prepare_voice(read_toml(PROFILE / "voice.toml"))
    if args.mode in ("all", "video"):
        prepare_video(read_toml(PROJECT / "look.toml")["visual"], episode, shots)


if __name__ == "__main__":
    main()
