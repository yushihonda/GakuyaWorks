"""多摩川河川敷 MV 雰囲気再現（mv/akane-tamagawa）4 ショット一括生成スクリプト。
- MiniMax-H3 Ref2VA（int8_convrot + fp16 Video VAE + Qwen3-VL nvfp4_awq, 1344x768, 20 steps non-Turbo）
- 多角度参照 2 枚（正面護岸 tamagawa_ref_front.jpg / 斜め45度川辺 tamagawa_ref_3q.jpg）
- Demucs 分離ボーカルによる MiniMaxH3AudioLatentLock (lock_strength=1.0) で全 4 フレーズ精密リップシンク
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
OUT_DIR = "/content/akane_tamagawa_out"
os.makedirs(OUT_DIR, exist_ok=True)

# 1. バンドル展開
if os.path.exists("/content/akane_tamagawa_bundle.tar.gz"):
    print("=== Extracting /content/akane_tamagawa_bundle.tar.gz ===", flush=True)
    with tarfile.open("/content/akane_tamagawa_bundle.tar.gz", "r:gz") as tf:
        tf.extractall("/content")

# 2. Demucs ボーカル分離（歌声のみ精密 AudioLock 用）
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

# 固定層バイブル（全4ショット完全一致・肯定表現のみ・多摩川2アングル参照でピースサイン/居酒屋混入0%）
CHAR_BIBLE = (
    "the young Japanese woman from <Picture 1> and <Picture 2>, "
    "preserving her exact facial features (soft warm eyes, gentle eyelids, rounded cheeks, delicate nose, warm smile, jawline) "
    "and long dark reddish-brown hair softly stirred by the riverside breeze, "
    "wearing the exact dark charcoal-black buttoned knit cardigan layered over a black mock-neck top "
    "with subtle pale gray inner cuffs peeking at her wrists"
)
SPACE_BIBLE = (
    "filmed outdoors along the Tamagawa River embankment in Japan under soft overcast natural daylight, "
    "featuring angled pale concrete revetment blocks along the left bank, calm shallow river water, "
    "gravel and grassy sandbars across the riverbed, lush green opposite bank, low wooded hills and distant low-rise buildings "
    "under a soft pale gray overcast sky, balanced natural skin exposure with soft even diffused sky light across her face, "
    "subtle organic 35mm live-action indie music video color tone"
)

SHOTS = [
    {
        "id": "tama_01_walk",
        "start_sec": 0.00,
        "length": 107,  # 4.46s (project.toml trims cleanly to 4.25s = 102f)
        "seed": 2026112801,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] Live-action 35mm cinema lens waist-up medium shot of {CHAR_BIBLE}, {SPACE_BIBLE}. "
            "She walks gently along the riverside concrete embankment path, glancing briefly toward the calm river on her left before turning warmly to face the camera with a bright natural smile, "
            "her hands relaxed by her sides and swaying gently as she strolls and sings softly <d>[Japanese] 多摩川で恋してみたい</d> with natural clear lip synchronization and relaxed expressive eyes. "
            "Subtle organic handheld cinema camera glides smoothly alongside her at eye level, keeping her face crisp, brightly lit, and centered in frame.\n\n"
            "overall_soundscape: Gentle riverside breeze and warm melodic J-pop singing voice outdoors.\n"
            "non_diegetic_music: Upbeat warm acoustic-pop backing track."
        ),
    },
    {
        "id": "tama_02_river",
        "start_sec": 4.25,
        "length": 107,  # 4.46s (project.toml trims cleanly to 4.42s = 106f)
        "seed": 2026112802,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] Live-action 50mm lens chest-up medium close-up shot of {CHAR_BIBLE}, {SPACE_BIBLE}. "
            "Framed slightly closer against the wide calm shallow Tamagawa River and grassy gravel sandbars behind her, she smiles joyfully toward the lens, "
            "gesturing playfully with her right hand pointing lightly across the river and then opening both palms gently as she sings <d>[Japanese] 横浜と東京を繋いでる</d> with vivid natural mouth movement and sparkling eyes. "
            "Smooth gentle handheld push-in keeps her upper body and smiling expression crisp and unobstructed under soft even overcast daylight.\n\n"
            "overall_soundscape: Soft riverside wind and cheerful clear Japanese pop vocal singing.\n"
            "non_diegetic_music: Bright gentle J-pop accompaniment."
        ),
    },
    {
        "id": "tama_03_feel",
        "start_sec": 8.67,
        "length": 90,  # 3.75s (project.toml trims cleanly to 3.50s = 84f)
        "seed": 2026112803,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] Live-action 35mm cinema lens waist-up frontal medium shot of {CHAR_BIBLE}, {SPACE_BIBLE}. "
            "Standing directly facing the camera along the pale concrete revetment slope on the left with the open river stretching across the right, "
            "she sways her shoulders gently to the rhythm and lifts both hands lightly near her collarbones with an affectionate warm smile as she sings <d>[Japanese] まるで君と僕の</d> with precise natural lip movement. "
            "Steady smooth slow dolly-in highlights the open riverside atmosphere and her warm intimate expression.\n\n"
            "overall_soundscape: Soft outdoor riverside ambience and warm Japanese singing voice.\n"
            "non_diegetic_music: Warm uplifting J-pop chorus arrangement."
        ),
    },
    {
        "id": "tama_04_finale",
        "start_sec": 12.17,
        "length": 90,  # 3.75s (project.toml trims cleanly to 3.375s = 81f)
        "seed": 2026112804,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] Live-action 50mm portrait lens chest-up medium close-up shot of {CHAR_BIBLE}, {SPACE_BIBLE}. "
            "Facing directly into the camera with the concrete embankment on the left and wide serene river behind her, her long dark reddish-brown hair floats softly in the riverside breeze "
            "as she opens both hands warmly outward in a welcoming gesture and sings <d>[Japanese] 関係みたいねー</d> with a radiant heartfelt smile and natural synced lip movements, holding a gentle happy smile at the end. "
            "Gentle smooth slow push-in with creamy shallow depth of field across the distant river hills.\n\n"
            "overall_soundscape: Gentle riverside breeze and warm melodic J-pop vocal finale.\n"
            "non_diegetic_music: Bright warm J-pop ending phrase."
        ),
    },
]

only_env = os.environ.get("ONLY_SHOTS", "").strip()
active = [s for s in SHOTS if s["id"] in {x.strip() for x in only_env.split(",") if x.strip()}] if only_env else SHOTS

for idx, shot in enumerate(active, 1):
    sid = shot["id"]
    dst = f"{OUT_DIR}/{sid}.mp4"
    dur_sec = shot["length"] / 24.0
    aud_slice = f"/content/aud_tama_{sid}.wav"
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
        "137": {"class_type": "LoadImage", "inputs": {"image": "tamagawa_ref_front.jpg"}},
        "138": {"class_type": "LoadImage", "inputs": {"image": "tamagawa_ref_3q.jpg"}},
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
        "92": {"class_type": "SaveVideo", "inputs": {"video": ["130", 0], "filename_prefix": f"tama_{sid}", "format": "auto", "codec": "auto"}},
    }

    print(f"\n=== [{idx}/{len(active)}] START {sid} (start={shot['start_sec']}s, len={shot['length']}f, AudioLock=1.0) ===", flush=True)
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
                hits = sorted(glob.glob(f"{COMFY}/output/tama_{sid}*.mp4"), key=os.path.getmtime)
                found = hits[-1]
            shutil.copyfile(found, dst)
            vram = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                text=True,
            ).strip()
            print(f"[{sid}] DONE in {time.time()-t0:.1f}s | VRAM: {vram} | -> {dst}", flush=True)
            break

with tarfile.open("/content/akane_tamagawa_out.tar", "w") as tf:
    for p in sorted(glob.glob(f"{OUT_DIR}/*.mp4")):
        tf.add(p, arcname=os.path.basename(p))
print("AKANE_TAMAGAWA_ALL_DONE", flush=True)
