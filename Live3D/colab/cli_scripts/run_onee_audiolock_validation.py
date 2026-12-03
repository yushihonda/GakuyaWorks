"""オネエ会話 4.2秒の MiniMax-H3 R2V + Native AudioLock 検証。

前提:
- ComfyUI と MiniMax-H3 / Live3D AudioLock ノードが起動済み。
- /content/onee_audiolock_bundle.tar.gz、または同梱の素材が /content に存在する。
- 出力: /content/onee_audiolock_out/onee_01_reaction.mp4
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import time
import urllib.error
import urllib.request


COMFY = "/content/ComfyUI"
BASE_URL = "http://127.0.0.1:8188"
SOURCE_WAV = "/content/onee-final.wav"
REFS = (
    "/content/quiconda_source.png",
    "/content/quiconda_chest.png",
    "/content/quiconda_left_3q.png",
)
PROMPT_FILE = "/content/onee-pilot.txt"
INPUTS = (SOURCE_WAV, PROMPT_FILE, *REFS)
LOCK_WAV = "/content/onee-lock-107f.wav"
OUT_DIR = "/content/onee_audiolock_out"
SHOT_ID = "onee_01_reaction"
LENGTH = 107
FPS = 24.0
SEED = 2026120201


def api_get(path: str):
    with urllib.request.urlopen(BASE_URL + path, timeout=60) as response:
        return json.loads(response.read())


def api_post(path: str, payload: dict):
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        BASE_URL + path,
        data=data,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = response.read().decode("utf-8", errors="replace")
            return response.status, json.loads(body) if body.strip() else {}
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", errors="replace")


def unpack_bundle() -> None:
    bundle = "/content/onee_audiolock_bundle.tar.gz"
    if os.path.exists(bundle):
        print(f"Extracting {bundle}", flush=True)
        with tarfile.open(bundle, "r:gz") as archive:
            for path in INPUTS:
                member = archive.getmember(os.path.basename(path))
                if not member.isfile():
                    raise ValueError(f"Expected a regular file: {member.name}")
                with archive.extractfile(member) as source, open(path, "wb") as target:
                    shutil.copyfileobj(source, target)


def validate_inputs() -> None:
    missing = [path for path in INPUTS if not os.path.isfile(path)]
    if missing:
        raise SystemExit("Missing required inputs: " + ", ".join(missing))


def wait_for_comfy() -> None:
    for _ in range(60):
        try:
            stats = api_get("/system_stats")
            print("ComfyUI ready:", stats["system"].get("comfyui_version"), flush=True)
            return
        except Exception:
            time.sleep(2)
    raise SystemExit("ComfyUI is not responding")


def prepare_audio() -> None:
    duration = LENGTH / FPS
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", SOURCE_WAV,
            "-af", f"apad=pad_dur={duration:.6f}", "-t", f"{duration:.6f}",
            "-ar", "32000", "-ac", "2", LOCK_WAV,
        ],
        check=True,
    )
    print(f"AudioLock source prepared: {LOCK_WAV} ({duration:.6f}s)", flush=True)


def build_graph(
    ref_size: str, prompt: str, *, length: int = LENGTH, seed: int = SEED,
    shot_id: str = SHOT_ID, lock_wav: str | None = LOCK_WAV,
    start_image: str | None = None, end_image: str | None = None, end_frame: int = -1,
    identity_image: str | None = None,
    scene_guides: tuple[tuple[int, str], ...] = (),
) -> dict:
    r2v_inputs = {
        "clip": ["128", 0],
        "vae": ["119", 0],
        "audio_vae": ["120", 0],
        "ref_images.ref_image_0": ["137", 0],
        "ref_images.ref_image_1": ["138", 0],
        "ref_images.ref_image_2": ["139", 0],
        "prompt": prompt,
        "width": 768,
        "height": 1344,
        "length": length,
        "ref_image_size": ref_size,
    }
    graph = {
        "127": {"class_type": "UNETLoader", "inputs": {"unet_name": "minimax_h3_ref2va_pruned_int8_convrot.safetensors", "weight_dtype": "default"}},
        "128": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "type": "minimax", "device": "default"}},
        "119": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_video_vae_fp16.safetensors"}},
        "120": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_audio_vae_fp32.safetensors"}},
        "137": {"class_type": "LoadImage", "inputs": {"image": identity_image or os.path.basename(REFS[0])}},
        "138": {"class_type": "LoadImage", "inputs": {"image": os.path.basename(REFS[1])}},
        "139": {"class_type": "LoadImage", "inputs": {"image": os.path.basename(REFS[2])}},
        "136": {"class_type": "MiniMaxH3ReferenceToVideo", "inputs": r2v_inputs},
        "200": {
            "class_type": "MiniMaxH3AudioLatentLock",
            "inputs": {"av_latent": ["136", 1], "audio_vae": ["120", 0], "audio_path": lock_wav, "lock_strength": 1.0},
        },
        "123": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
        "124": {"class_type": "BasicScheduler", "inputs": {"model": ["127", 0], "scheduler": "beta", "steps": 20, "denoise": 1.0}},
        "129": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "126": {"class_type": "BasicGuider", "inputs": {"model": ["127", 0], "conditioning": ["136", 0]}},
        "125": {
            "class_type": "SamplerCustomAdvanced",
            "inputs": {"noise": ["129", 0], "guider": ["126", 0], "sampler": ["123", 0], "sigmas": ["124", 0], "latent_image": ["200", 0]},
        },
        "122": {"class_type": "VAEDecode", "inputs": {"samples": ["125", 0], "vae": ["119", 0]}},
        "121": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["125", 0], "vae": ["120", 0]}},
        "130": {"class_type": "CreateVideo", "inputs": {"images": ["122", 0], "audio": ["121", 0], "fps": FPS}},
        "92": {"class_type": "SaveVideo", "inputs": {"video": ["130", 0], "filename_prefix": shot_id, "format": "auto", "codec": "auto"}},
    }
    if lock_wav is None:
        del graph["200"]
        graph["125"]["inputs"]["latent_image"] = ["136", 1]
    if start_image is not None:
        graph["140"] = {"class_type": "LoadImage", "inputs": {"image": start_image}}
        r2v_inputs["ref_images.ref_image_3"] = ["140", 0]
        graph["201"] = {
            "class_type": "MiniMaxH3AddGuide",
            "inputs": {"positive": ["136", 0], "latent": ["136", 1],
                       "vae": ["119", 0], "image": ["140", 0], "frame_idx": 0},
        }
        graph["126"]["inputs"]["conditioning"] = ["201", 0]
    if end_image is not None:
        if start_image is None:
            raise ValueError("The end guide expects a matching start guide.")
        graph["141"] = {"class_type": "LoadImage", "inputs": {"image": end_image}}
        r2v_inputs["ref_images.ref_image_4"] = ["141", 0]
        graph["202"] = {
            "class_type": "MiniMaxH3AddGuide",
            "inputs": {"positive": ["201", 0], "latent": ["136", 1],
                       "vae": ["119", 0], "image": ["141", 0], "frame_idx": end_frame},
        }
        graph["126"]["inputs"]["conditioning"] = ["202", 0]
    if scene_guides:
        if start_image is not None or end_image is not None:
            raise ValueError("Use one guide configuration per shot.")
        for index, node in enumerate(("137", "138", "139")):
            del graph[node]
            del r2v_inputs[f"ref_images.ref_image_{index}"]
        conditioning = ["136", 0]
        for index, (frame, name) in enumerate(scene_guides):
            load_id = str(150 + index)
            guide_id = str(210 + index)
            graph[load_id] = {"class_type": "LoadImage", "inputs": {"image": name}}
            r2v_inputs[f"ref_images.ref_image_{index}"] = [load_id, 0]
            graph[guide_id] = {
                "class_type": "MiniMaxH3AddGuide",
                "inputs": {"positive": conditioning, "latent": ["136", 1],
                           "vae": ["119", 0], "image": [load_id, 0], "frame_idx": frame},
            }
            conditioning = [guide_id, 0]
        graph["126"]["inputs"]["conditioning"] = conditioning
    return graph


def run_generation(graph: dict, *, timeout: int = 2400) -> str:
    preflight = {"MiniMaxH3ReferenceToVideo", "SaveVideo"}
    preflight.update(node["class_type"] for node in graph.values()
                     if node["class_type"] in {"MiniMaxH3AudioLatentLock", "MiniMaxH3AddGuide"})
    for name in sorted(preflight):
        if name not in api_get(f"/object_info/{name}"):
            raise SystemExit(f"Required ComfyUI node is missing: {name}")
    code, response = api_post("/prompt", {"prompt": graph})
    if code != 200 or not isinstance(response, dict) or not response.get("prompt_id"):
        raise SystemExit(f"Submit failed: HTTP {code} {str(response)[:1600]}")
    prompt_id = response["prompt_id"]
    shot_id = graph["92"]["inputs"]["filename_prefix"]
    started = time.monotonic()
    last_report = started
    print(f"Submitted {shot_id}: {prompt_id}", flush=True)
    while time.monotonic() - started < timeout:
        time.sleep(5)
        history = api_get(f"/history/{prompt_id}")
        if prompt_id not in history:
            now = time.monotonic()
            if now - last_report >= 60:
                print(f"{shot_id} still running ({(now - started) / 60:.1f} min)", flush=True)
                last_report = now
            continue
        item = history[prompt_id]
        status = item.get("status", {})
        if status.get("status_str") != "success":
            raise SystemExit("ComfyUI error: " + json.dumps(status, ensure_ascii=False)[:2400])
        save_output = item.get("outputs", {}).get("92", {})
        found = None
        for key in ("videos", "images", "gifs"):
            if save_output.get(key):
                saved = save_output[key][0]
                found = os.path.join(COMFY, "output", saved.get("subfolder", ""), saved["filename"])
                break
        if not found or not os.path.isfile(found):
            raise SystemExit(f"SaveVideo did not return a file for prompt {prompt_id}")
        print(f"Generation completed in {time.monotonic() - started:.1f}s: {found}", flush=True)
        return found
    raise SystemExit(f"Generation timed out for prompt {prompt_id}")


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    unpack_bundle()
    validate_inputs()
    wait_for_comfy()
    for src in REFS:
        shutil.copy2(src, os.path.join(COMFY, "input", os.path.basename(src)))
    prepare_audio()
    vram_mb = int(
        subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip().splitlines()[0]
    )
    ref_size = "max" if vram_mb >= 48000 else "match"
    print(f"VRAM={vram_mb} MiB -> ref_image_size={ref_size}", flush=True)
    prompt = Path(PROMPT_FILE).read_text(encoding="utf-8")
    output = run_generation(build_graph(ref_size, prompt))
    destination = os.path.join(OUT_DIR, f"{SHOT_ID}.mp4")
    shutil.copy2(output, destination)
    with tarfile.open("/content/onee_audiolock_out.tar", "w") as archive:
        archive.add(destination, arcname=os.path.basename(destination))
    print("ONEE_AUDIOLOCK_VALIDATION_DONE", destination, flush=True)


if __name__ == "__main__":
    main()
