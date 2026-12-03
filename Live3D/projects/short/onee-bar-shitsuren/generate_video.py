"""Render selected shots in the prepared Colab MiniMax-H3/AudioLock runtime."""
import hashlib
import json
import runpy
import shutil
import subprocess
import tarfile
from pathlib import Path

ROOT = Path("/content/onee_bar_shitsuren")
ARCHIVE = ROOT.with_name("onee_bar_shitsuren_inputs.tar.gz")


def run(cuts):
    inputs = ROOT / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    helper = "run_onee_audiolock_validation.py"
    with tarfile.open(ARCHIVE, "r:gz") as bundle:
        for name in ("timeline.json", helper, *(f"cut{i:02d}.wav" for i in range(2, 8)),
                     *(f"quiconda_drag_{angle}.png" for angle in "bcd")):
            member = bundle.getmember(name)
            if not member.isfile() or member.size > 8_000_000:
                raise ValueError(name)
            with bundle.extractfile(member) as source, (inputs / name).open("wb") as output:
                shutil.copyfileobj(source, output)
    timeline = json.loads((inputs / "timeline.json").read_text(encoding="utf-8"))
    api = runpy.run_path(str(inputs / helper))
    queue = api["api_get"]("/queue")
    if queue.get("queue_running") or queue.get("queue_pending"):
        raise RuntimeError("ComfyUI has another active job.")
    outputs = ROOT / "clips"
    outputs.mkdir(exist_ok=True)
    for shot in timeline:
        shot_id = shot["id"]
        if shot_id not in cuts:
            continue
        destination = outputs / f"{shot_id}.mp4"
        if destination.is_file():
            print(f"Already saved: {destination}", flush=True)
            continue
        name = f"quiconda_drag_{shot['angle']}.png"
        source = inputs / f"{shot_id}.wav"
        if hashlib.sha256(source.read_bytes()).hexdigest() != shot["source_wav_sha256"]:
            raise ValueError(f"The approved audio differs: {source}")
        shutil.copy2(inputs / name, Path(api["COMFY"]) / "input" / name)
        lock_audio = ROOT / f"{shot_id}_lock.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(source),
             "-af", f"adelay={round(shot['lead'] * 1000)}:all=1,apad",
             "-t", f"{shot['frames'] / 24:.6f}", "-ar", "32000", "-ac", "2", str(lock_audio)],
            check=True, timeout=45,
        )
        graph = api["build_graph"](
            "max", shot["prompt"], length=shot["frames"], seed=shot["seed"],
            shot_id=f"onee_bar_shitsuren/{shot_id}", lock_wav=str(lock_audio), scene_guides=((0, name),),
        )
        print(f"Rendering {shot_id}, {shot['frames']} frames", flush=True)
        finished = api["run_generation"](graph, timeout=1800)
        shutil.copy2(finished, destination)
        print(f"AVAILABLE {destination}", flush=True)
