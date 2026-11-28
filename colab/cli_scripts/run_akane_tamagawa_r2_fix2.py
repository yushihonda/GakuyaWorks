"""多摩川河川敷 MV（mv/akane-tamagawa）Round 2 精密修正（2 ショットのみ）。
独立レビュー Round 1（7.4/10）の最優先指摘 2 点を根本解消する：
1. tama_02_river (4.25s〜8.67s): 50mm 胸上クローズアップ参照（tamagawa_ref_cu_river.jpg）を <Picture 1> にして、
   0.00s から明確なサイズ差・角度差のあるクローズアップで開始（tama_01_walk との同軸ジャンプカットを完全解消）
2. tama_04_finale (12.17s〜15.54s): 85mm 胸上ポートレート参照（tamagawa_ref_cu_front.jpg）を <Picture 1> にして、
   0.00s から tama_03_feel 終端よりさらに寄った胸上アップ＋自然な笑顔で開始（引き画巻き戻しジャンプカットを完全解消）
3. 袖口は soft thin translucent gray sheer chiffon cuffs と明記し、厚手リストバンド硬質化を防止。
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

COMFY = "/content/ComfyUI"
BASE_URL = "http://127.0.0.1:8188"
SRC_WAV = "/content/akane_tamagawa_source_full.wav"
VOCALS_WAV = "/content/akane_tamagawa_vocals_only.wav"
OUT_DIR = "/content/akane_tamagawa_r2_out"
os.makedirs(OUT_DIR, exist_ok=True)

if os.path.exists("/content/akane_tamagawa_r2_bundle.tar.gz"):
    print("=== Extracting /content/akane_tamagawa_r2_bundle.tar.gz ===", flush=True)
    with tarfile.open("/content/akane_tamagawa_r2_bundle.tar.gz", "r:gz") as tf:
        tf.extractall("/content")

if not os.path.exists(VOCALS_WAV):
    try:
        print("=== Running Demucs vocal separation ===", flush=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "demucs"], check=True)
        subprocess.run(
            [sys.executable, "-m", "demucs", "-n", "htdemucs", "--two-stems=vocals",
             SRC_WAV, "-o", "/content/sep_akane_tamagawa"],
            check=True,
        )
        cand = sorted(glob.glob("/content/sep_akane_tamagawa/**/vocals.wav", recursive=True))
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

CHAR_BIBLE = (
    "the young Japanese woman from <Picture 1> and <Picture 2>, "
    "preserving her exact facial features (soft warm eyes, gentle eyelids, rounded cheeks, delicate nose, warm smile, jawline) "
    "and long dark reddish-brown hair softly stirred by the riverside breeze, "
    "wearing the exact dark charcoal-black buttoned knit cardigan layered over a black mock-neck top "
    "with very thin soft translucent dark gray sheer chiffon sleeves delicately folded at her wrists"
)
SPACE_BIBLE = (
    "filmed outdoors along the Tamagawa River in Japan under soft overcast natural daylight, "
    "with calm shallow river water, grassy gravel sandbars, lush green opposite bank and low wooded hills softly blurred in creamy shallow depth of field under a pale gray overcast sky, "
    "balanced natural skin exposure with soft even diffused sky light across her face, subtle organic 35mm live-action indie music video color tone"
)

SHOTS = [
    {
        "id": "tama_02_river",
        "start_sec": 4.25,
        "length": 107,
        "pic1": "tamagawa_ref_cu_river.jpg",
        "pic2": "tamagawa_ref_front.jpg",
        "seed": 2026112822,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] Intimate 50mm lens chest-up close-up portrait shot of {CHAR_BIBLE}, {SPACE_BIBLE}. "
            "From the very first frame at 0.00 seconds, the camera is already framed tightly on her upper chest, shoulders, and smiling face from a slight right-side three-quarter angle with the wide calm river and grassy sandbars stretching softly blurred behind her. "
            "In fluid continuous motion right from frame 1, she turns her eyes brightly to the lens, tilts her head playfully, and lifts her right hand gently to gesture toward the river across the frame as she sings <d>[Japanese] 横浜と東京を繋いでる</d> with vivid natural mouth synchronization and sparkling joyful eyes. "
            "Gentle handheld sideways arc keeps her close-up face crisp, expressive, and warmly framed.\n\n"
            "overall_soundscape: Soft riverside wind and cheerful clear Japanese pop vocal singing.\n"
            "non_diegetic_music: Bright gentle J-pop accompaniment."
        ),
    },
    {
        "id": "tama_04_finale",
        "start_sec": 12.17,
        "length": 90,
        "pic1": "tamagawa_ref_cu_front.jpg",
        "pic2": "tamagawa_ref_3q.jpg",
        "seed": 2026112824,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] Intimate 85mm portrait lens tight chest-up close-up shot of {CHAR_BIBLE}, {SPACE_BIBLE}. "
            "From the very first frame at 0.00 seconds, the camera starts already close on her upper chest, shoulders, and face from a gentle warm eye-level angle slightly off-center, with the pale embankment and wide serene river melting into creamy bokeh behind her. "
            "Already mid-motion from frame 1 with her long dark reddish-brown hair drifting gently in the breeze, she opens both palms warmly at chest height and leans slightly toward the lens with a radiant affectionate smile as she sings <d>[Japanese] 関係みたいねー</d> with precise natural lip movement, finishing on a tender happy smile directly into the camera. "
            "Subtle slow emotional push-in with dreamy shallow depth of field.\n\n"
            "overall_soundscape: Gentle riverside breeze and warm melodic J-pop vocal finale.\n"
            "non_diegetic_music: Bright warm J-pop ending phrase."
        ),
    },
]

for idx, shot in enumerate(SHOTS, 1):
    sid = shot["id"]
    dst = f"{OUT_DIR}/{sid}.mp4"
    dur_sec = shot["length"] / 24.0
    aud_slice = f"/content/aud_r2_{sid}.wav"
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-ss", f"{shot['start_sec']:.4f}", "-t", f"{dur_sec:.4f}",
        "-i", VOCALS_WAV, "-ar", "32000", "-ac", "2", aud_slice,
    ], check=True)

    r2v_inputs = {
        "clip": ["128", 0], "vae": ["119", 0], "audio_vae": ["120", 0],
        "ref_images.ref_image_0": ["137", 0],
        "ref_images.ref_image_1": ["138", 0],
        "prompt": shot["prompt"], "width": 1344, "height": 768,
        "length": shot["length"], "ref_image_size": ref_size,
    }
    graph = {
        "127": {"class_type": "UNETLoader", "inputs": {"unet_name": "minimax_h3_ref2va_pruned_int8_convrot.safetensors", "weight_dtype": "default"}},
        "128": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "type": "minimax", "device": "default"}},
        "119": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_video_vae_fp16.safetensors"}},
        "120": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_audio_vae_fp32.safetensors"}},
        "137": {"class_type": "LoadImage", "inputs": {"image": shot["pic1"]}},
        "138": {"class_type": "LoadImage", "inputs": {"image": shot["pic2"]}},
        "136": {"class_type": "MiniMaxH3ReferenceToVideo", "inputs": r2v_inputs},
        "200": {
            "class_type": "MiniMaxH3AudioLatentLock",
            "inputs": {"av_latent": ["136", 1], "audio_vae": ["120", 0], "audio_path": aud_slice, "lock_strength": 1.0},
        },
        "123": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
        "124": {"class_type": "BasicScheduler", "inputs": {"model": ["127", 0], "scheduler": "beta", "steps": 20, "denoise": 1.0}},
        "129": {"class_type": "RandomNoise", "inputs": {"noise_seed": shot["seed"]}},
        "126": {"class_type": "BasicGuider", "inputs": {"model": ["127", 0], "conditioning": ["136", 0]}},
        "125": {
            "class_type": "SamplerCustomAdvanced",
            "inputs": {"noise": ["129", 0], "guider": ["126", 0], "sampler": ["123", 0], "sigmas": ["124", 0], "latent_image": ["200", 0]},
        },
        "122": {"class_type": "VAEDecode", "inputs": {"samples": ["125", 0], "vae": ["119", 0]}},
        "121": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["125", 0], "vae": ["120", 0]}},
        "130": {"class_type": "CreateVideo", "inputs": {"images": ["122", 0], "audio": ["121", 0], "fps": 24.0}},
        "92": {"class_type": "SaveVideo", "inputs": {"video": ["130", 0], "filename_prefix": f"tama_r2_{sid}", "format": "auto", "codec": "auto"}},
    }

    print(f"\n=== [R2 {idx}/{len(SHOTS)}] START {sid} (start={shot['start_sec']}s, len={shot['length']}f, pic1={shot['pic1']}) ===", flush=True)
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
                hits = sorted(glob.glob(f"{COMFY}/output/tama_r2_{sid}*.mp4"), key=os.path.getmtime)
                found = hits[-1]
            shutil.copyfile(found, dst)
            vram = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                text=True,
            ).strip()
            print(f"[R2 {sid}] DONE in {time.time()-t0:.1f}s | VRAM: {vram} | -> {dst}", flush=True)
            break

with tarfile.open("/content/akane_tamagawa_r2_out.tar", "w") as tf:
    for p in sorted(glob.glob(f"{OUT_DIR}/*.mp4")):
        tf.add(p, arcname=os.path.basename(p))
print("AKANE_TAMAGAWA_R2_ALL_DONE", flush=True)
