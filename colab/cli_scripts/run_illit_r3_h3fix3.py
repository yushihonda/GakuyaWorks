"""ILLIT 'It's Me' Round 3 最終仕上げ 3 カット（Cut 04 / Cut 05 137f 1パス / Cut 10）。
独立レビュー Round 2 で唯一残った 3 カットの課題を MiniMax-H3 Ref2VA + Character Swap LoRA V1.5 + Demucs AudioLock で一挙解決する：
1. Cut 05 (137f 1パス一括): 分割ワープ 0.0・後ろ向き反転 0%・全身道着参照 (target_dojo_ref.jpg) 1枚＋strength=0.80 で頭肥大ゼロ＆5人全員正面向きキック完全一致
2. Cut 04 (24f->39f): target_face_tight.jpg + target_dojo_ref.jpg 2枚参照＋strength=1.15＋AudioLock=1.0 で顔潰れ根絶＆Cut 02 同等の鮮明本人歌唱アップ
3. Cut 10 (37f->39f): target_face_tight.jpg + target_dojo_ref.jpg 2枚参照＋strength=1.15＋AudioLock=1.0 で黒い口破綻・左メンバー溶け根絶＆赤茶ロングヘアの柔和な笑顔でラスト着地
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
SRC_WAV = "/content/illit_source_full.wav"
VOCALS_WAV = "/content/illit_vocals_only.wav"
FPS_SRC = 24000.0 / 1001.0
OUT_DIR = "/content/illit_r3_out"
os.makedirs(OUT_DIR, exist_ok=True)
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"

# 1. バンドル展開
if os.path.exists("/content/illit_r3_bundle.tar.gz"):
    print("=== Extracting /content/illit_r3_bundle.tar.gz ===", flush=True)
    with tarfile.open("/content/illit_r3_bundle.tar.gz", "r:gz") as tf:
        tf.extractall("/content")

# 2. Character Swap LoRA V1.5 ダウンロード
lora_name = "h3_character_swap_v1.5.safetensors"
lora_path = f"{COMFY}/models/loras/{lora_name}"
os.makedirs(os.path.dirname(lora_path), exist_ok=True)
if not os.path.exists(lora_path) or os.path.getsize(lora_path) < 50_000_000:
    print(f"=== Downloading {lora_name} ===", flush=True)
    dl = hf_hub_download(
        repo_id="akatz-ai/MiniMax-H3-Character-Swap-LoRA",
        filename=lora_name,
        local_dir="/content/hf_dl_lora",
    )
    shutil.move(dl, lora_path)
    print(f"Downloaded LoRA: {os.path.getsize(lora_path)/1e6:.1f} MB", flush=True)

# 3. Demucs ボーカル分離
if not os.path.exists(VOCALS_WAV):
    try:
        print("=== Running Demucs vocal separation ===", flush=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "demucs"], check=True)
        subprocess.run(
            [sys.executable, "-m", "demucs", "-n", "htdemucs", "--two-stems=vocals",
             SRC_WAV, "-o", "/content/sep_illit"],
            check=True,
        )
        cand = sorted(glob.glob("/content/sep_illit/**/vocals.wav", recursive=True))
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

SHOTS = [
    {
        "id": "illit_04_cu2",
        "src": "illit_04_cu2_39f.mp4",
        "start_frame": 104,
        "length": 39,
        "lora_strength": 1.15,
        "pic1": "target_face_tight.jpg",
        "pic2": "target_dojo_ref.jpg",
        "lock_strength": 1.0,
        "seed": 2026120401,
        "prompt": (
            "integrated_multimodal_description: [Shot 1] Single continuous uninterrupted medium close-up shot matching every frame, exact camera movement, and exact choreography of <Video 1> from frame 1. "
            "Replace only the center foreground woman in <Video 1> with the young Japanese woman from <Picture 1> and <Picture 2>, featuring her exact warm gentle eyes, soft rounded cheeks, natural pleasant smile, clear unobstructed face, and long dark reddish-brown hair flowing cleanly behind her shoulders, "
            "wearing the crisp white V-neck taekwondo dobok uniform with black collar, small black chest patch, white shorts, and black belt from <Picture 2> and <Video 1>. "
            "Start with her exact angled forward lean close to the lens in frame 1, transitioning smoothly into her upright dance kick pose with natural expressive singing lips synced closely to the vocals and soft even bright dojo lighting. "
            "Preserve all flanking dancers, white taekwondo outfits, wooden dojo interior, and cyan-and-pink floor mats of <Video 1> crisp and unchanged.\n\n"
            "overall_soundscape: Energetic K-pop female vocal phrase and crisp upbeat dance beat.\nnon_diegetic_music: N/A"
        ),
    },
    {
        "id": "illit_10_street",
        "src": "illit_10_street_39f.mp4",
        "start_frame": 384,
        "length": 39,
        "lora_strength": 1.15,
        "pic1": "target_face_tight.jpg",
        "pic2": "target_dojo_ref.jpg",
        "lock_strength": 1.0,
        "seed": 2026121001,
        "prompt": (
            "integrated_multimodal_description: [Shot 1] Single continuous uninterrupted handheld outdoor daylight street shot matching every frame and exact forward walking timing of <Video 1> from frame 1 to the end. "
            "Replace only the center foreground lead woman in <Video 1> with the young Japanese woman from <Picture 1> and <Picture 2>, preserving her exact soft warm eyes, rounded cheeks, bright gentle smile, clear unobstructed face, and long dark reddish-brown hair flowing naturally back over her shoulders, "
            "wearing the white V-neck taekwondo dobok uniform with black collar, small black chest patch, white shorts, and black belt from <Picture 2> and <Video 1>. "
            "Follow the exact frame-by-frame motion of <Video 1> as she strides confidently down the sunlit Asian city street raising her arms with a natural graceful singing expression synced to the vocals under crisp daylight. "
            "Preserve every flanking dancer with sharp clean faces, the sunlit Asian city street buildings, asphalt road, and natural handheld camera movement of <Video 1> unchanged throughout all frames.\n\n"
            "overall_soundscape: Bright K-pop chorus vocal finale on an urban street.\nnon_diegetic_music: N/A"
        ),
    },
    {
        "id": "illit_05_kick",
        "src": "illit_05_kick_137f.mp4",
        "start_frame": 128,
        "length": 137,
        "lora_strength": 0.80,
        "pic1": "target_dojo_ref.jpg",
        "pic2": None,
        "lock_strength": 0.0,
        "seed": 2026120501,
        "prompt": (
            "integrated_multimodal_description: [Shot 1] Single continuous uninterrupted wide full-body five-member dance shot matching every frame, exact steady distant camera framing, exact small natural head-to-body scale, and exact synchronized choreography of <Video 1> from start to finish. "
            "Replace only the middle center dancer (third from left) in <Video 1> with the young Japanese woman in <Picture 1>, keeping her natural small distant full-body proportions, always facing directly forward toward the camera with her dark reddish-brown hair and natural dojo lighting matching the four surrounding dancers. "
            "Preserve all four flanking dancers, exact synchronized high-kick choreography, final upright standing pose at the end, wooden dojo architecture, and cyan-and-pink floor mats of <Video 1> completely steady and unchanged across the entire continuous shot.\n\n"
            "overall_soundscape: Energetic K-pop girl group dance chorus with crisp synchronized rhythm.\nnon_diegetic_music: N/A"
        ),
    },
]

for idx, shot in enumerate(SHOTS, 1):
    sid = shot["id"]
    dst = f"{OUT_DIR}/{sid}.mp4"
    st_sec = shot["start_frame"] / FPS_SRC
    dur_sec = shot["length"] / 24.0
    aud_slice = f"/content/aud_r3_{sid}.wav"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-ss", f"{st_sec:.4f}", "-t", f"{dur_sec:.4f}",
        "-i", VOCALS_WAV, "-ar", "32000", "-ac", "2", aud_slice,
    ], check=True)

    r2v_inputs = {
        "clip": ["128", 0], "vae": ["119", 0], "audio_vae": ["120", 0],
        "ref_images.ref_image_0": ["137", 0],
        "ref_videos.ref_video_0": ["140", 0],
        "prompt": shot["prompt"], "width": 1344, "height": 768,
        "length": shot["length"], "ref_image_size": ref_size,
    }
    graph = {
        "127": {"class_type": "UNETLoader", "inputs": {"unet_name": "minimax_h3_ref2va_pruned_int8_convrot.safetensors", "weight_dtype": "default"}},
        "127b": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["127", 0], "lora_name": lora_name, "strength_model": float(shot["lora_strength"])}},
        "128": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "type": "minimax", "device": "default"}},
        "119": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_video_vae_fp16.safetensors"}},
        "120": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_audio_vae_fp32.safetensors"}},
        "137": {"class_type": "LoadImage", "inputs": {"image": shot["pic1"]}},
        "140": {"class_type": "LoadVideoFramesLive3D", "inputs": {"video_path": f"{COMFY}/input/{shot['src']}", "max_frames": shot["length"]}},
        "136": {"class_type": "MiniMaxH3ReferenceToVideo", "inputs": r2v_inputs},
        "200": {
            "class_type": "MiniMaxH3AudioLatentLock",
            "inputs": {"av_latent": ["136", 1], "audio_vae": ["120", 0], "audio_path": aud_slice, "lock_strength": float(shot["lock_strength"])},
        },
        "123": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
        "124": {"class_type": "BasicScheduler", "inputs": {"model": ["127b", 0], "scheduler": "beta", "steps": 20, "denoise": 1.0}},
        "129": {"class_type": "RandomNoise", "inputs": {"noise_seed": shot["seed"]}},
        "126": {"class_type": "BasicGuider", "inputs": {"model": ["127b", 0], "conditioning": ["136", 0]}},
        "125": {
            "class_type": "SamplerCustomAdvanced",
            "inputs": {"noise": ["129", 0], "guider": ["126", 0], "sampler": ["123", 0], "sigmas": ["124", 0], "latent_image": ["200", 0]},
        },
        "122": {"class_type": "VAEDecode", "inputs": {"samples": ["125", 0], "vae": ["119", 0]}},
        "121": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["125", 0], "vae": ["120", 0]}},
        "130": {"class_type": "CreateVideo", "inputs": {"images": ["122", 0], "audio": ["121", 0], "fps": 24.0}},
        "92": {"class_type": "SaveVideo", "inputs": {"video": ["130", 0], "filename_prefix": f"illit_r3_{sid}", "format": "auto", "codec": "auto"}},
    }
    if shot.get("pic2"):
        graph["139"] = {"class_type": "LoadImage", "inputs": {"image": shot["pic2"]}}
        r2v_inputs["ref_images.ref_image_1"] = ["139", 0]

    print(f"\n=== [R3 {idx}/{len(SHOTS)}] START {sid} (len={shot['length']}f, lora={shot['lora_strength']}, lock={shot['lock_strength']}) ===", flush=True)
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
                hits = sorted(glob.glob(f"{COMFY}/output/illit_r3_{sid}*.mp4"), key=os.path.getmtime)
                found = hits[-1]
            shutil.copyfile(found, dst)
            vram = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                text=True,
            ).strip()
            print(f"[R3 {sid}] DONE in {time.time()-t0:.1f}s | VRAM: {vram} | -> {dst}", flush=True)
            break

with tarfile.open("/content/illit_r3_out.tar", "w") as tf:
    for shot in SHOTS:
        p = f"{OUT_DIR}/{shot['id']}.mp4"
        tf.add(p, arcname=os.path.basename(p))
print("ILLIT_R3_H3FIX3_DONE", flush=True)
