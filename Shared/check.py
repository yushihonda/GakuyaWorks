"""Check the local GakuyaWorks layout, assets, and notebook entry points."""

import argparse
from pathlib import Path
import hashlib
import subprocess
import sys
import tomllib
import wave


ROOT = Path(__file__).resolve().parents[1]
LIVE3D = ROOT / "Live3D"
VOICE = ROOT / "Voice"


def read_toml(path):
    with path.open("rb") as file:
        return tomllib.load(file)


def check_wav(path, expected_hash=None, *, config_only=False):
    if config_only and not path.is_file():
        return
    if expected_hash and hashlib.sha256(path.read_bytes()).hexdigest() != expected_hash:
        raise ValueError(f"Approved WAV differs: {path}")
    with wave.open(str(path), "rb") as audio:
        format_spec = (audio.getframerate(), audio.getnchannels(), audio.getsampwidth())
        if format_spec != (48_000, 1, 2) or audio.getnframes() == 0:
            raise ValueError(f"Invalid 48 kHz mono PCM WAV: {path}")


def run(script, *args):
    subprocess.run([sys.executable, "-X", "utf8", str(script), *args], cwd=LIVE3D, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-only", action="store_true", help="Allow local WAVs to be absent")
    args = parser.parse_args()
    characters = {}
    for path in sorted((VOICE / "characters").glob("*/voice.toml")):
        voice = read_toml(path)
        check_wav(path.parent / voice["reference_wav"], voice["reference_sha256"], config_only=args.config_only)
        characters[path.parent.name] = path
        print("Voice:", voice["name"], flush=True)
    voice_projects = sorted((VOICE / "projects").glob("*/*/voice.toml"))
    if not characters or not voice_projects:
        raise ValueError("Voice projects or character profiles are missing")
    for path in voice_projects:
        voice_project = read_toml(path)
        project_id = path.parent.relative_to(VOICE / "projects").as_posix()
        if project_id != voice_project["project"]:
            raise ValueError(f"Voice project is in the wrong directory: {path}")
        project = read_toml(LIVE3D / "projects" / project_id / "project.toml")
        if "character" in voice_project:
            character = voice_project["character"]
            if character not in characters or project["voice"]["character"] != character:
                raise ValueError(f"Voice profile mismatch: {project_id}")
        shots = {shot["id"] for shot in project["shots"]}
        for shot, take in voice_project.get("approved", {}).items():
            if shot not in shots:
                raise ValueError(f"Take belongs to an unknown shot: {project_id}/{shot}")
            check_wav(path.parent / take["wav"], take.get("sha256"), config_only=args.config_only)
        print("Project:", project_id, flush=True)
    run(LIVE3D / "colab/make_notebook.py", "--check")
    run(LIVE3D / "colab/make_audio_notebooks.py", "--check")
    print("GakuyaWorks OK", flush=True)


if __name__ == "__main__":
    main()
