
import argparse
import json
import subprocess
import tomllib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
PROJECT = ROOT / "Live3D/projects/short/onee-bar-shitsuren"
RATE = 8000
SEARCH = round(.18 * RATE)


def extract_audio(path):
    pcm = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(RATE),
        "-f", "s16le", "-",
    ])
    return np.frombuffer(pcm, dtype="<i2").astype(np.float64)


def compare(shot, video):
    reference = extract_audio(PROJECT / shot["narration_src"])
    rendered = extract_audio(video)
    # Match the exact source wave around the edit's expected speech start.
    expected = round(shot["narration_delay"] * RATE)
    lower = max(0, expected - SEARCH)
    upper = min(len(rendered) - len(reference), expected + SEARCH)
    if upper < lower or not len(reference):
        raise ValueError(f"Audio stream is too short: {video}")
    chunk = rendered[lower:upper + len(reference)]
    ref = reference - reference.mean()
    products = np.correlate(chunk, ref, mode="valid")
    sums = np.concatenate(([0], np.cumsum(chunk)))
    squares = np.concatenate(([0], np.cumsum(np.square(chunk))))
    length = len(ref)
    energy = squares[length:] - squares[:-length] - (sums[length:] - sums[:-length]) ** 2 / length
    scores = products / np.sqrt(np.maximum(1, energy) * np.dot(ref, ref))
    best = int(np.argmax(scores))
    return {
        "cut": shot["id"],
        "correlation": round(float(scores[best]), 4),
        "lag_ms": round((lower + best - expected) * 1000 / RATE, 3),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("cuts", nargs="+")
    args = parser.parse_args()
    manifest = tomllib.loads((PROJECT / "project.toml").read_text(encoding="utf-8"))
    shots = {item["id"]: item for item in manifest["shots"]}
    for shot_id in args.cuts:
        print(json.dumps(compare(shots[shot_id], PROJECT / "clips" / (shot_id + ".mp4"))))


if __name__ == "__main__":
    main()
