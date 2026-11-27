"""MiniMax-H3 + akatz-ai/MiniMax-H3-Character-Swap-LoRA (V1.5) + Native AudioLock パイロット検証。
- `h3_character_swap_v1.5.safetensors`（155MB, strength=1.0）を MiniMax-H3 Ref2VA (int8_convrot + fp16 Video VAE) に接続
- 歌唱ソロ（Cut 09 / Cut 10）は Demucs 分離ボーカルによる AudioLock=1.0 で口元・音声同期・歌唱表情を最大検証
- 複数人グループ（Cut 06 タイトル5人 / Cut 15 高速パン / Cut 16 エンディング5人マント翻し）は AudioLock=0.0 で
  「LoRA V1.5 単体で他4人・カメラ・高速動きを崩さず中央の1人だけ自然に差し替えられるか」を検証
"""

import glob
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
from huggingface_hub import hf_hub_download

COMFY = "/content/ComfyUI"
BASE_URL = "http://127.0.0.1:8188"
SRC_WAV = "/content/h3swap_source_full.wav"
VOCALS_WAV = "/content/h3swap_vocals_only.wav"
FPS_SRC = 24000.0 / 1001.0
OUT_DIR = "/content/h3swap_out"
os.makedirs(OUT_DIR, exist_ok=True)
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"

# 1. バンドル展開
if os.path.exists("/content/h3swap_bundle.tar.gz") and not os.path.exists(SRC_WAV):
    print("=== Extracting /content/h3swap_bundle.tar.gz ===", flush=True)
    with tarfile.open("/content/h3swap_bundle.tar.gz", "r:gz") as tf:
        tf.extractall("/content")

# 2. akatz-ai/MiniMax-H3-Character-Swap-LoRA V1.5 をダウンロード
lora_name = "h3_character_swap_v1.5.safetensors"
lora_path = f"{COMFY}/models/loras/{lora_name}"
os.makedirs(os.path.dirname(lora_path), exist_ok=True)
if not os.path.exists(lora_path) or os.path.getsize(lora_path) < 50_000_000:
    print(f"=== Downloading akatz-ai/MiniMax-H3-Character-Swap-LoRA/{lora_name} ===", flush=True)
    dl = hf_hub_download(
        repo_id="akatz-ai/MiniMax-H3-Character-Swap-LoRA",
        filename=lora_name,
        local_dir="/content/hf_dl_lora",
    )
    shutil.move(dl, lora_path)
    print(f"Downloaded LoRA: {lora_path} ({os.path.getsize(lora_path)/1e6:.1f} MB)", flush=True)
else:
    print(f"Cached LoRA: {lora_path}", flush=True)

# 3. Demucs ボーカル分離（AudioLock 用）
if not os.path.exists(VOCALS_WAV):
    try:
        print("=== Running Demucs vocal separation ===", flush=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "demucs"], check=True)
        subprocess.run(
            [sys.executable, "-m", "demucs", "-n", "htdemucs", "--two-stems=vocals",
             SRC_WAV, "-o", "/content/sep_h3swap"],
            check=True,
        )
        cand = sorted(glob.glob("/content/sep_h3swap/**/vocals.wav", recursive=True))
        shutil.copyfile(cand[0] if cand else SRC_WAV, VOCALS_WAV)
        print("Demucs vocals ready:", VOCALS_WAV, flush=True)
    except Exception as ex:
        print("Demucs fallback:", ex, flush=True)
        shutil.copyfile(SRC_WAV, VOCALS_WAV)


def api_get(path: str):
    with urllib.request.urlopen(BASE_URL + path, timeout=60) as r:
        return json.loads(r.read())


def api_post(path: str, payload: dict):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(BASE_URL + path, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read().decode("utf-8", errors="replace")
            return r.status, (json.loads(body) if body.strip() else {})
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")


for _ in range(60):
    try:
        st = api_get("/system_stats")
        print("ComfyUI ready:", st["system"].get("comfyui_version"), flush=True)
        break
    except Exception:
        time.sleep(2)
else:
    raise SystemExit("ComfyUI not running")

vram_mb = int(
    subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
        capture_output=True, text=True,
    ).stdout.strip().splitlines()[0]
)
ref_size = "max" if vram_mb >= 48000 else "match"
print(f"VRAM={vram_mb} MiB -> ref_image_size={ref_size}", flush=True)

# パイロット対象 5 カット（歌唱ソロ2本 + グループ難所3本）
SHOTS = [
    {
        "id": "h3s_09_mori_c1",
        "src_video": f"{COMFY}/input/wan_09_mori_c1.mp4",
        "start_frame": 178, "length": 39, "seed": 2026112791,
        "pic1": "mori_ref_face.jpg", "pic2": "mori_solo_c1.jpg",
        "lock_strength": 1.0,
        "prompt": (
            "integrated_multimodal_description: [Shot 1] Replace only the blonde young man in <Video 1> with the young Japanese man in <Picture 1> and <Picture 2>. "
            "Keep his exact face, eyes, eyebrows, nose, lips, jawline, and short natural dark black hair, wearing the exact ornate crimson-pink and gold embroidered matador jacket from <Video 1> and <Picture 2>. "
            "Match the exact head turn, shoulder posture, camera framing, warm theatrical stage lighting, rainbow diagonal lens flare, and dark theater bokeh of <Video 1> cleanly without adding overlaid text.\n\n"
            "overall_soundscape: Energetic Japanese pop idol song verse with clear male vocals.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "id": "h3s_10_mori_c2",
        "src_video": f"{COMFY}/input/wan_10_mori_c2.mp4",
        "start_frame": 213, "length": 45, "seed": 2026112792,
        "pic1": "mori_ref_face.jpg", "pic2": "mori_solo_c2.jpg",
        "lock_strength": 1.0,
        "prompt": (
            "integrated_multimodal_description: [Shot 1] Replace only the blonde young man in <Video 1> with the young Japanese man in <Picture 1> and <Picture 2>. "
            "Keep his exact face, short natural dark black hair, and ornate crimson-pink and gold embroidered matador jacket while singing naturally in precise sync with the vocals into the vintage silver microphone, matching the exact raised right hand, head movement, warm smile transition, rainbow lens flares, and dark theater seats of <Video 1>.\n\n"
            "overall_soundscape: Expressive Japanese pop idol male solo vocal singing on stage.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "id": "h3s_06_title5",
        "src_video": f"{COMFY}/input/wan_06_title5.mp4",
        "start_frame": 88, "length": 27, "seed": 2026112793,
        "pic1": "mori_ref_face.jpg", "pic2": None,
        "lock_strength": 0.0,
        "prompt": (
            "integrated_multimodal_description: [Shot 1] Replace only the center blonde young man in the crimson-pink matador jacket in <Video 1> with the young Japanese man with short natural dark black hair in <Picture 1>, keeping the exact same crimson-pink matador outfit, head scale, position, pose, and cool blue concert lighting. "
            "Preserve all four flanking idol members, the rapid camera zoom-out, falling red rose petals, blue spotlights, and glowing white Japanese title logo from <Video 1> unchanged.\n\n"
            "overall_soundscape: Japanese pop idol song title reveal with brass hit.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "id": "h3s_15_end_pan",
        "src_video": f"{COMFY}/input/wan_15_end_pan.mp4",
        "start_frame": 420, "length": 15, "seed": 2026112794,
        "pic1": "mori_ref_face.jpg", "pic2": None,
        "lock_strength": 0.0,
        "prompt": (
            "integrated_multimodal_description: [Shot 1] Replace only the blonde young man in the crimson-pink matador jacket in <Video 1> with the young Japanese man with short natural dark black hair in <Picture 1>, wearing the exact same crimson-pink matador jacket at the vintage silver microphone. "
            "Preserve the fast rightward camera pan across the flanking idol members in blue, gold-yellow, and red matador outfits, misty blue concert spotlights, and exact framing of <Video 1> unchanged.\n\n"
            "overall_soundscape: Fast rhythmic Japanese pop idol song bridge.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "id": "h3s_16_end_cape",
        "src_video": f"{COMFY}/input/wan_16_end_cape.mp4",
        "start_frame": 427, "length": 33, "seed": 2026112795,
        "pic1": "mori_ref_face.jpg", "pic2": None,
        "lock_strength": 0.0,
        "prompt": (
            "integrated_multimodal_description: [Shot 1] Replace only the center blonde young man in the crimson-pink matador jacket in <Video 1> with the young Japanese man with short natural dark black hair in <Picture 1>, keeping the exact same crimson-pink matador outfit, head size, front-facing stance, and misty blue lighting. "
            "Preserve all four flanking idol members, the synchronized overhead cape flip of all five members, and the explosive rapid zoom-in finish of <Video 1> unchanged.\n\n"
            "overall_soundscape: Dramatic Japanese pop idol chorus climax with cape swoosh.\n"
            "non_diegetic_music: N/A"
        ),
    },
]

only_env = os.environ.get("ONLY_SHOTS", "").strip()
active = [s for s in SHOTS if s["id"] in {x.strip() for x in only_env.split(",") if x.strip()}] if only_env else SHOTS

for idx, shot in enumerate(active, 1):
    sid = shot["id"]
    # Audio slice for AudioLock
    st_sec = shot["start_frame"] / FPS_SRC
    dur_sec = shot["length"] / 24.0
    aud_slice = f"/content/aud_{sid}.wav"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-ss", f"{st_sec:.4f}", "-t", f"{dur_sec:.4f}",
        "-i", VOCALS_WAV, "-ar", "32000", "-ac", "2", aud_slice,
    ], check=True)

    r2v_inputs = {
        "clip": ["128", 0],
        "vae": ["119", 0],
        "audio_vae": ["120", 0],
        "ref_images.ref_image_0": ["137", 0],
        "ref_videos.ref_video_0": ["140", 0],
        "prompt": shot["prompt"],
        "width": 1344,
        "height": 768,
        "length": shot["length"],
        "ref_image_size": ref_size,
    }
    graph = {
        "127": {"class_type": "UNETLoader", "inputs": {"unet_name": "minimax_h3_ref2va_pruned_int8_convrot.safetensors", "weight_dtype": "default"}},
        "127b": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["127", 0], "lora_name": lora_name, "strength_model": 1.0}},
        "128": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "type": "minimax", "device": "default"}},
        "119": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_video_vae_fp16.safetensors"}},
        "120": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_audio_vae_fp32.safetensors"}},
        "137": {"class_type": "LoadImage", "inputs": {"image": shot["pic1"]}},
        "140": {"class_type": "LoadVideoFramesLive3D", "inputs": {"video_path": shot["src_video"], "max_frames": shot["length"]}},
        "136": {"class_type": "MiniMaxH3ReferenceToVideo", "inputs": r2v_inputs},
        "200": {
            "class_type": "MiniMaxH3AudioLatentLock",
            "inputs": {
                "av_latent": ["136", 1],
                "audio_vae": ["120", 0],
                "audio_path": aud_slice,
                "lock_strength": float(shot["lock_strength"]),
            },
        },
        "123": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
        "124": {"class_type": "BasicScheduler", "inputs": {"model": ["127b", 0], "scheduler": "beta", "steps": 20, "denoise": 1.0}},
        "129": {"class_type": "RandomNoise", "inputs": {"noise_seed": shot["seed"]}},
        "126": {"class_type": "BasicGuider", "inputs": {"model": ["127b", 0], "conditioning": ["136", 0]}},
        "125": {
            "class_type": "SamplerCustomAdvanced",
            "inputs": {
                "noise": ["129", 0], "guider": ["126", 0], "sampler": ["123", 0],
                "sigmas": ["124", 0], "latent_image": ["200", 0],
            },
        },
        "122": {"class_type": "VAEDecode", "inputs": {"samples": ["125", 0], "vae": ["119", 0]}},
        "121": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["125", 0], "vae": ["120", 0]}},
        "130": {"class_type": "CreateVideo", "inputs": {"images": ["122", 0], "audio": ["121", 0], "fps": 24.0}},
        "92": {"class_type": "SaveVideo", "inputs": {"video": ["130", 0], "filename_prefix": f"h3swap_{sid}", "format": "auto", "codec": "auto"}},
    }
    if shot["pic2"]:
        graph["139"] = {"class_type": "LoadImage", "inputs": {"image": shot["pic2"]}}
        r2v_inputs["ref_images.ref_image_1"] = ["139", 0]

    print(f"\n=== [{idx}/{len(active)}] START {sid} (len={shot['length']}f, lock={shot['lock_strength']}, LoRA V1.5=1.0) ===", flush=True)
    code, resp = api_post("/prompt", {"prompt": graph})
    if code != 200 or not isinstance(resp, dict) or not resp.get("prompt_id"):
        raise SystemExit(f"Submit failed for {sid}: HTTP {code} {str(resp)[:1200]}")
    pid = resp["prompt_id"]
    t0 = time.time()
    while True:
        time.sleep(5)
        hist = api_get(f"/history/{pid}")
        if pid in hist:
            st = hist[pid].get("status", {})
            if st.get("status_str") != "success":
                raise SystemExit(f"ComfyUI error on {sid}: {json.dumps(st, ensure_ascii=False)[:2000]}")
            outs = hist[pid].get("outputs", {})
            sv = outs.get("92", {})
            found = None
            for k in ("videos", "images", "gifs"):
                if k in sv and sv[k]:
                    item = sv[k][0]
                    found = os.path.join(COMFY, "output", item.get("subfolder", ""), item["filename"])
                    break
            if not found:
                hits = sorted(glob.glob(f"{COMFY}/output/h3swap_{sid}*.mp4"), key=os.path.getmtime)
                found = hits[-1] if hits else None
            if not found:
                raise SystemExit(f"No output found for {sid}: {outs}")
            dst = f"{OUT_DIR}/{sid}.mp4"
            shutil.copyfile(found, dst)
            vram = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                text=True,
            ).strip()
            print(f"[{sid}] DONE in {time.time()-t0:.1f}s | VRAM: {vram} | -> {dst}", flush=True)
            break

with tarfile.open("/content/h3swap_out.tar", "w") as tf:
    for p in sorted(glob.glob(f"{OUT_DIR}/*.mp4")):
        tf.add(p, arcname=os.path.basename(p))
print("H3_CHAR_SWAP_PILOT_ALL_DONE", flush=True)
