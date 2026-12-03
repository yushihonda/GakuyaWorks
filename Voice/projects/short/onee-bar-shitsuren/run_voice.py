import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
import tomllib
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


ROOT = Path("/content/live3d_drama3")
COMFY = Path("/content/ComfyUI")
OUT = ROOT / "onee_bar_shitsuren"
INPUTS = Path("/content/onee_bar_shitsuren_voice")
ARCHIVE = Path("/content/onee_bar_shitsuren_voice_inputs.tar.gz")
PORT = 8192
MODEL = "drama3_ja_fp8experts_bf16.safetensors"
CODEC = "drama3_codec.safetensors"
REFERENCE_NAME = "quiconda_husky_ref.wav"


def load_inputs():
    INPUTS.mkdir(exist_ok=True)
    with tarfile.open(ARCHIVE, "r:gz") as archive:
        for name in ("profile.toml", "reference.wav", "episode.toml", "dialogue.json"):
            member = archive.getmember(name)
            if not member.isfile() or member.size > 2_000_000:
                raise ValueError(name)
            with archive.extractfile(member) as source, (INPUTS / name).open("wb") as output:
                shutil.copyfileobj(source, output)
    profile = tomllib.loads((INPUTS / "profile.toml").read_text(encoding="utf-8"))
    episode = tomllib.loads((INPUTS / "episode.toml").read_text(encoding="utf-8"))
    dialogue = json.loads((INPUTS / "dialogue.json").read_text(encoding="utf-8"))
    if profile["engine"] != "Drama-3-Japanese":
        raise ValueError("The approved profile must use Drama-3-Japanese")
    takes = [
        (line["id"], profile["seed"],
         " ".join((profile["voice"], episode["scene_direction"], line["direction"])), line["text"])
        for line in dialogue
    ]
    return profile, takes



def run(args, **options):
    return subprocess.run(args, check=True, **options)


def api(route, data=None):
    body = None if data is None else json.dumps(data, ensure_ascii=False).encode("utf-8")
    request = Request(f"http://127.0.0.1:{PORT}{route}", data=body,
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=20) as response:
            return json.load(response)
    except HTTPError as exc:
        raise RuntimeError(exc.read().decode("utf-8", "replace")[:3500]) from exc


def check_installation(node_revision):
    node = ROOT / "custom_nodes" / "ComfyUI-Drama3"
    current = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], cwd=node,
                                      text=True, timeout=10).strip()
    if current != node_revision:
        raise RuntimeError(f"Unexpected Drama3 node revision: {current}")
    for folder, name in (("diffusion_models", MODEL), ("vae", CODEC)):
        location = ROOT / "models" / folder / name
        if not location.is_file():
            raise FileNotFoundError(location)
        print("Ready", name, flush=True)


def wait_for_server(server):
    for _ in range(90):
        if server.poll() is not None:
            raise RuntimeError(f"ComfyUI exited with code {server.returncode}")
        try:
            nodes = api("/object_info/Drama3Generate")
        except OSError:
            time.sleep(2)
            continue
        if "Drama3Generate" not in nodes:
            raise RuntimeError("Drama3Generate did not register")
        return
    raise TimeoutError("Voice ComfyUI did not start")


def graph(text, caption, take, seed, experts, transcript):
    prompt = f"[{caption}] {text}" if caption else text
    return {
        "1": {"class_type": "Drama3Loader", "inputs": {
            "model_name": MODEL, "experts": experts, "expert_cache_gb": 0,
            "second_gpu": "none", "split_layer": 0, "pin_experts": True,
        }},
        "2": {"class_type": "Drama3CodecLoader", "inputs": {"codec_name": CODEC}},
        "3": {"class_type": "Drama3Generate", "inputs": {
            "model": ["1", 0], "text": prompt, "seed": seed, "voices.voice0": ["7", 0],
            "temperature": 1.0, "top_p": 0.9, "top_k": 0, "max_frames": 400,
            "split_long_text": False, "speakers": "one take per line", "voice_guidance": 0.0,
        }},
        "4": {"class_type": "Drama3Decode", "inputs": {
            "codec": ["2", 0], "codes": ["3", 0], "shorten_long_pauses": False,
        }},
        "5": {"class_type": "SaveAudio", "inputs": {
            "audio": ["4", 0], "filename_prefix": f"{OUT.name}/{take}",
        }},
        "6": {"class_type": "Drama3LoadReferenceAudio", "inputs": {
            "audio": REFERENCE_NAME, "trim": True, "length": "20 s",
        }},
        "7": {"class_type": "Drama3EncodeVoice", "inputs": {
            "codec": ["2", 0], "audio": ["6", 0], "transcript": transcript,
        }},
    }


def generate(take, seed, caption, text, experts, server, transcript):
    print("Generating", take, flush=True)
    queued = api("/prompt", {"prompt": graph(text, caption, take, seed, experts, transcript)})
    key = queued["prompt_id"]
    for _ in range(120):
        if server.poll() is not None:
            raise RuntimeError("ComfyUI stopped during generation")
        entry = api(f"/history/{key}").get(key)
        if entry is None:
            time.sleep(3)
            continue
        if entry.get("status", {}).get("status_str") != "success":
            raise RuntimeError(str(entry.get("status"))[-6500:])
        item, = entry["outputs"]["5"]["audio"]
        source = ROOT / "output" / item["subfolder"] / item["filename"]
        dest = OUT / f"{take}.wav"
        run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source), "-c:a", "pcm_s16le",
             "-ac", "1", "-ar", "48000", str(dest)], timeout=30)
        print("Saved", dest, flush=True)
        return {"take": take, "wav": dest.name, "seed": seed, "caption": caption, "text": text}
    raise TimeoutError(f"Voice generation timed out: {take}")


def main():
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    with urlopen("http://127.0.0.1:8188/queue", timeout=15) as response:
        queue = json.load(response)
    if queue.get("queue_running") or queue.get("queue_pending"):
        raise RuntimeError("Existing video jobs are using the runtime.")
    profile, takes = load_inputs()
    check_installation(profile["node_revision"])
    reference = INPUTS / "reference.wav"
    if hashlib.sha256(reference.read_bytes()).hexdigest() != profile["reference_sha256"]:
        raise ValueError("The reference WAV differs from the selected audition take")
    input_dir = ROOT / "input"
    input_dir.mkdir(exist_ok=True)
    shutil.copyfile(reference, input_dir / REFERENCE_NAME)
    ram = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.free",
                                   "--format=csv,noheader,nounits"], text=True).strip()
    print("Free GPU MiB", ram, flush=True)
    experts = "in VRAM" if int(ram.splitlines()[0]) >= 52 * 1024 else "in RAM"
    print("Experts", experts, flush=True)
    OUT.mkdir(exist_ok=True)
    with (ROOT / "comfy.log").open("w", encoding="utf-8") as log:
        server = subprocess.Popen([sys.executable, "-u", "main.py", "--base-directory", str(ROOT),
                                   "--listen", "127.0.0.1", "--port", str(PORT),
                                   "--disable-all-custom-nodes", "--whitelist-custom-nodes", "ComfyUI-Drama3"],
                                  cwd=COMFY, stdout=log, stderr=subprocess.STDOUT)
        try:
            wait_for_server(server)
            items = [generate(*take, experts, server, profile["reference_text"]) for take in takes]
        finally:
            if server.poll() is None:
                server.terminate()
                server.wait(timeout=20)
    (OUT / "takes.json").write_text(json.dumps({
        "base": "Aratako/Drama-3-Japanese", "checkpoint_repo": profile["checkpoint_repo"],
        "checkpoint": MODEL, "checkpoint_revision": profile["checkpoint_revision"], "node_revision": profile["node_revision"],
        "license": profile["license"], "reference_audio": REFERENCE_NAME,
        "reference_sha256": profile["reference_sha256"], "reference_transcript": profile["reference_text"],
        "experts": experts, "takes": items,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    archive_path = ROOT / f"{OUT.name}.tar"
    with tarfile.open(archive_path, "w") as archive:
        for file in sorted(OUT.iterdir()):
            archive.add(file, arcname=file.name)
    print("Archive ready", archive_path, flush=True)


if __name__ == "__main__":
    main()
