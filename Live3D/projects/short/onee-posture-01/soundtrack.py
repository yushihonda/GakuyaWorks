"""Synthesize the episode's original bar-jazz bed and edit sound effects."""

from pathlib import Path
from random import Random
import wave

import numpy as np


SAMPLE_RATE = 48000
DURATION = 76
BEAT = 60 / 92
OUTPUT = Path(__file__).resolve().parent / "audio" / "score"
KEYS = (
    (50, (53, 57, 60, 64)),
    (43, (53, 57, 59, 64)),
    (48, (52, 55, 59, 62)),
    (45, (55, 58, 61, 64)),
)


def seconds(duration):
    return np.arange(round(duration * SAMPLE_RATE), dtype=np.float64) / SAMPLE_RATE


def tone(note, duration, decay, color=0.14):
    t = seconds(duration)
    f = 440 * 2 ** ((note - 69) / 12)
    phase = 2 * np.pi * f * t
    waveform = np.sin(phase + color * np.exp(-9 * t) * np.sin(2 * phase))
    waveform += 0.12 * np.sin(2 * phase) + 0.04 * np.sin(3 * phase)
    return waveform * np.exp(-decay * t) * np.minimum(t / 0.012, 1)


def brush(rng, duration, decay):
    t = seconds(duration)
    noise = np.array([rng.uniform(-1, 1) for _ in range(t.size + 1)])
    return np.diff(noise) * np.exp(-decay * t) * np.minimum(t / 0.025, 1)


def put(mix, at, sample, volume, pan=0.0):
    index = round(at * SAMPLE_RATE)
    usable = min(mix.shape[0] - index, sample.size)
    if usable > 0:
        gain = np.sqrt([1 - pan, 1 + pan])
        mix[index:index + usable] += sample[:usable, None] * volume * gain


def write(name, sound):
    path = OUTPUT / f"{name}.wav"
    channels = 1 if sound.ndim == 1 else sound.shape[1]
    pcm = np.rint(np.clip(sound, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as wav:
        wav.setparams((channels, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        wav.writeframes(pcm.tobytes())


def jazz(rng):
    mix = np.zeros((DURATION * SAMPLE_RATE, 2), dtype=np.float32)
    for measure in range(29):
        at = measure * 4 * BEAT
        root, chord = KEYS[measure % len(KEYS)]
        for beat, strength in ((0, 0.85), (1.66, 0.51), (2.66, 0.42)):
            for i, note in enumerate(chord):
                put(mix, at + (beat + 0.012 * i) * BEAT, tone(note, 1.65, 2.9),
                    0.055 * strength, (i - 1.5) * 0.26)
        for beat, note in ((0, root - 12), (2, root - 5)):
            put(mix, at + beat * BEAT, tone(note, 0.95, 4.2, 0.05), 0.13, -0.15)
        for beat in (1, 3):
            put(mix, at + beat * BEAT, brush(rng, 0.31, 12), 0.028, 0.25)
    t = seconds(DURATION)
    quiet = 1 - 0.64 * np.clip((t - 51.5) / 3.5, 0, 1) + 0.46 * np.clip((t - 69) / 3, 0, 1)
    envelope = np.minimum(t / 0.35, 1) * np.minimum((DURATION - t) / 2.4, 1) * quiet
    return mix * envelope[:, None]


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    rng = Random(10076)
    write("amber_bar_jazz", jazz(rng))
    tick = brush(rng, 0.075, 58)
    write("shutter", np.pad(tick * 0.3, (0, 2400)) + np.pad(tick * 0.18, (2400, 0)))
    write("ice_chime", 0.22 * tone(90, 0.32, 15) + 0.09 * tone(96, 0.32, 21))
    t = seconds(0.25)
    write("verdict_kick", 0.52 * np.sin(2 * np.pi * (55 * t + 5 * (1 - np.exp(-28 * t)))) * np.exp(-26 * t))
    write("comparison_chime", 0.21 * tone(76, 0.28, 17) + 0.11 * tone(81, 0.28, 14))
    write("comment_chime", 0.19 * tone(79, 0.21, 19) + 0.13 * tone(86, 0.21, 14))
    write("last_piano", 0.34 * tone(64, 1.35, 2.6))


if __name__ == "__main__":
    main()
