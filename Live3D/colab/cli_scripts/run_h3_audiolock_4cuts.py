"""ComfyUI API 経由で MiniMax-H3 R2V + Native Audio Latent Lock により
1番サビ 4 カット（各 141f = 5.875s・1344x768・実音源ロック精密リップシンク）を連続生成する。"""

import glob
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request

COMFY = "/content/ComfyUI"
BASE_URL = "http://127.0.0.1:8188"
SRC_REF = "/content/mori_ref_face.jpg"
REF_NAME = "mori_ref_face.jpg"
DST_REF = os.path.join(COMFY, "input", REF_NAME)
SRC_REF2 = "/content/mori_sheet_3quarter.jpg"
REF2_NAME = "mori_sheet_3quarter.jpg"
DST_REF2 = os.path.join(COMFY, "input", REF2_NAME)

COMMON_BASE = (
    "Live-action 35mm concert film at a deeply darkened Yokohama Arena concert hall with house lights turned off. "
    "The young Japanese male vocalist from <Picture 1> and <Picture 2> (S1), maintaining the exact face, hairstyle, and the exact sleek dark black tailored jacket over a clean white crew-neck t-shirt "
    "with the wide, solid tan leather guitar strap from <Picture 2> firmly attached to his warm natural wooden acoustic guitar (plain unmarked wooden headstock with no text or logo). "
    "A single sleek matte-black boom microphone stand enters steadily from the right side of the frame, with the microphone head positioned 4 centimeters below and slightly in front of his lips "
    "so his face, lips, and chin remain completely unobstructed and clean. "
    "Consistent warm golden-amber and deep cobalt-blue concert spotlight beams cut through dark stage haze, "
    "with balanced cinematic skin exposure and soft warm frontal key light evenly illuminating his smiling mouth and face without overexposure or harsh shadows. "
    "He sings the exact supplied vocal audio naturally with precise, relaxed lip synchronization, natural jaw movement, and a bright, joyful, uplifting smile."
)

DARK_ENDSTAGE_BG = (
    "Behind him is ONLY the deeply darkened concert stage floor and vast pitch-dark arena upper ceiling trusses (no audience behind him, no curtains, no drapery, no bright TV-studio wall or gold arch panels), "
    "lit dramatically by sweeping golden-amber and deep cobalt-blue spotlight beams through dark concert haze with faint out-of-focus silhouettes of the live band in deep shadow."
)

SHOTS = [
    {
        "id": "chorus_01_aishiteru",
        "prefix": "video/mori_sync_c01",
        "audio_path": "/content/slice_01.wav",
        "seed": 2026112621,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] {COMMON_BASE} "
            f"Shot on a 35mm cinema lens with shallow depth of field. {DARK_ENDSTAGE_BG} "
            "Start framing: heroic waist-up medium shot from slightly front-left at center-front of the concert stage, with the matte-black boom microphone entering cleanly from the right so the front of his acoustic guitar is completely unobstructed as both hands strum rhythmically on beat. "
            "Camera movement and end framing: smooth slow dolly-in advancing gently toward a chest-up medium close-up, heightening anticipation and intimacy as subtle volumetric amber and cobalt-blue beams shift gently through light dark stage haze. "
            "(S1) smiles brightly with relaxed eyebrows and sings warmly in precise lip sync with the vocal track, "
            "<d>[Japanese] 愛してるの響きだけで</d>\n\n"
            "overall_soundscape: Uplifting 90s Japanese pop-rock arena concert performance with bright acoustic guitar, live band rhythm, clear joyful male vocal, and arena reverb.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "id": "chorus_02_tsuyoku",
        "prefix": "video/mori_sync_c02",
        "audio_path": "/content/slice_02.wav",
        "seed": 2026112622,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] {COMMON_BASE} "
            "Shot on a 35mm cinema lens with shallow depth of field. "
            "Start framing: cinematic three-quarter over-the-shoulder side-front angle from stage-left looking past (S1) out across the deeply darkened tiered Yokohama Arena audience stretching far into the background "
            "— the arena house lights are completely off so the huge dark crowd is illuminated ONLY by tens of thousands of tiny glowing warm golden and white penlights and phone lights like a starry night sky beneath dark ceiling trusses and sweeping cobalt-blue and amber volumetric beams. "
            "The single matte-black boom microphone stays steadily in place in front of his mouth throughout the entire shot, and the wide solid tan leather strap stays firmly across his black-jacketed shoulder. "
            "Camera movement and end framing: gentle 25-degree arc glide right with subtle organic handheld presence, keeping (S1)'s radiant three-quarter profile and singing mouth clearly visible the whole time while revealing the vast glowing sea of fan lights as he smiles warmly and sings in precise lip sync with the vocal track, "
            "<d>[Japanese] 強くなれる気がしたよ</d>\n\n"
            "overall_soundscape: Energetic 90s Japanese pop-rock arena live band with crisp acoustic guitar, warm bass, live drums, echoing hall reverb, and joyful arena crowd.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "id": "chorus_03_sasayaka",
        "prefix": "video/mori_sync_c03",
        "audio_path": "/content/slice_03.wav",
        "seed": 2026112623,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] {COMMON_BASE} "
            f"Shot on a 50mm portrait cinema lens with creamy shallow depth of field. {DARK_ENDSTAGE_BG} "
            "Start framing: eye-level chest-up medium close-up keeping the upper edge of his acoustic guitar and wide tan leather strap steadily visible at the bottom of the frame, with warm golden rim light outlining his hair and shoulders. "
            "Atmosphere: glistening silver confetti begins drifting visibly through both the out-of-focus foreground and dark hazy background, catching the golden-amber and cobalt-blue volumetric concert beams as soft shimmering bokeh. "
            "Camera movement and end framing: subtle slow handheld dolly-in toward an intimate emotional close-up as (S1) keeps relaxed eyebrows and a bright, radiant, heartfelt smile, singing continuously throughout the entire shot in precise lip sync with the vocal track, "
            "<d>[Japanese] ささやかな喜びを</d>\n\n"
            "overall_soundscape: Heartfelt bright Japanese male pop-rock vocal with live acoustic guitar, shimmering electric guitar, warm arena reverb, and celebratory crowd atmosphere.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "id": "chorus_04_dakishimete",
        "prefix": "video/mori_sync_c04",
        "audio_path": "/content/slice_04.wav",
        "seed": 2026112624,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] {COMMON_BASE} "
            f"Shot on a 35mm cinema lens with subtle natural anamorphic lens flare and shallow depth of field. {DARK_ENDSTAGE_BG} "
            "Start framing: bright eye-level chest-up medium close-up of (S1) at center stage under glowing golden rim light. "
            "Camera movement and end framing: celebratory slow dolly-out and gentle slight crane-up pulling back to a grand heroic waist-up concert view, opening up the vast dark arena space filled with soaring volumetric golden-amber and cobalt-blue spotlight beams and sparkling silver confetti showering visibly across both foreground and background. "
            "The single matte-black boom microphone remains completely steady from the right side with clean unobstructed lighting on his lips and chin (no double stand, no shadow across his chin). "
            "(S1) lifts his chin slightly with a triumphant, radiant smile, strumming his acoustic guitar energetically and singing the climax continuously in precise lip sync with the vocal track, "
            "<d>[Japanese] つぶれるほど抱きしめて</d>\n\n"
            "overall_soundscape: Soaring Japanese pop-rock arena chorus climax with full live band crescendo, crisp acoustic guitar, crashing cymbals, passionate clear male vocal, and huge arena acoustics.\n"
            "non_diegetic_music: N/A"
        ),
    },
]


def api_get(path: str):
    with urllib.request.urlopen(BASE_URL + path, timeout=60) as res:
        return json.loads(res.read())


def api_post(path: str, payload: dict):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        BASE_URL + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return 200, json.loads(res.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")


def build_graph(prompt_text: str, prefix: str, audio_path: str, seed: int, ref_size: str = "max") -> dict:
    return {
        "127": {
            "class_type": "UNETLoader",
            "inputs": {
                "unet_name": "minimax_h3_ref2va_pruned_int8_convrot.safetensors",
                "weight_dtype": "default",
            },
        },
        "128": {
            "class_type": "CLIPLoader",
            "inputs": {
                "clip_name": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
                "type": "minimax",
                "device": "default",
            },
        },
        "119": {
            "class_type": "VAELoader",
            "inputs": {"vae_name": "minimax_h3_video_vae_fp16.safetensors"},
        },
        "120": {
            "class_type": "VAELoader",
            "inputs": {"vae_name": "minimax_h3_audio_vae_fp32.safetensors"},
        },
        "137": {
            "class_type": "LoadImage",
            "inputs": {"image": REF_NAME},
        },
        "139": {
            "class_type": "LoadImage",
            "inputs": {"image": REF2_NAME},
        },
        "136": {
            "class_type": "MiniMaxH3ReferenceToVideo",
            "inputs": {
                "clip": ["128", 0],
                "vae": ["119", 0],
                "audio_vae": ["120", 0],
                "ref_images.ref_image_0": ["137", 0],
                "ref_images.ref_image_1": ["139", 0],
                "prompt": prompt_text,
                "width": 1344,
                "height": 768,
                "length": 141,  # 5.875s @ 24fps
                "ref_image_size": ref_size,
            },
        },
        "200": {
            "class_type": "MiniMaxH3AudioLatentLock",
            "inputs": {
                "av_latent": ["136", 1],
                "audio_vae": ["120", 0],
                "audio_path": audio_path,
                "lock_strength": 1.0,
            },
        },
        "126": {
            "class_type": "BasicGuider",
            "inputs": {
                "model": ["127", 0],
                "conditioning": ["136", 0],
            },
        },
        "123": {
            "class_type": "KSamplerSelect",
            "inputs": {"sampler_name": "res_multistep"},
        },
        "124": {
            "class_type": "BasicScheduler",
            "inputs": {
                "model": ["127", 0],
                "scheduler": "beta",
                "steps": 20,
                "denoise": 1.0,
            },
        },
        "129": {
            "class_type": "RandomNoise",
            "inputs": {"noise_seed": seed},
        },
        "125": {
            "class_type": "SamplerCustomAdvanced",
            "inputs": {
                "noise": ["129", 0],
                "guider": ["126", 0],
                "sampler": ["123", 0],
                "sigmas": ["124", 0],
                "latent_image": ["200", 0],
            },
        },
        "122": {
            "class_type": "VAEDecode",
            "inputs": {
                "samples": ["125", 0],
                "vae": ["119", 0],
            },
        },
        "121": {
            "class_type": "VAEDecodeAudio",
            "inputs": {
                "samples": ["125", 0],
                "vae": ["120", 0],
            },
        },
        "130": {
            "class_type": "CreateVideo",
            "inputs": {
                "images": ["122", 0],
                "audio": ["121", 0],
                "fps": 24.0,
            },
        },
        "92": {
            "class_type": "SaveVideo",
            "inputs": {
                "video": ["130", 0],
                "filename_prefix": prefix,
                "format": "auto",
                "codec": "auto",
            },
        },
    }


os.makedirs(os.path.join(COMFY, "input"), exist_ok=True)
if not os.path.exists(SRC_REF) or not os.path.exists(SRC_REF2):
    raise SystemExit(f"参照画像が見つかりません: {SRC_REF} / {SRC_REF2}")
shutil.copyfile(SRC_REF, DST_REF)
shutil.copyfile(SRC_REF2, DST_REF2)
for shot in SHOTS:
    if not os.path.exists(shot["audio_path"]):
        raise SystemExit(f"音声スライスが見つかりません: {shot['audio_path']}")
print("All inputs verified (2-angle character sheet + 4 audio slices)", flush=True)

for i in range(60):
    try:
        stats = api_get("/system_stats")
        print("ComfyUI ready:", stats["system"].get("comfyui_version"), flush=True)
        break
    except Exception:
        time.sleep(2)
else:
    raise SystemExit("ComfyUI が起動していません")

vram_mb = int(
    subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
        capture_output=True, text=True,
    ).stdout.strip().splitlines()[0]
)
ref_size = "max" if vram_mb >= 38000 else "match"
print(f"Detected VRAM={vram_mb} MiB -> ref_image_size={ref_size}", flush=True)

results = {}
for shot in SHOTS:
    sid = shot["id"]
    print(f"\n=== START AUDIO-LOCKED SHOT: {sid} (seed={shot['seed']}, audio={shot['audio_path']}, ref_size={ref_size}) ===", flush=True)
    graph = build_graph(shot["prompt"], shot["prefix"], shot["audio_path"], shot["seed"], ref_size=ref_size)
    code, resp = api_post("/prompt", {"prompt": graph})
    if code != 200 or not isinstance(resp, dict) or not resp.get("prompt_id"):
        raise SystemExit(f"Submit failed for {sid}: HTTP {code} {str(resp)[:1200]}")
    prompt_id = resp["prompt_id"]
    print(f"Queued {sid}: prompt_id={prompt_id}", flush=True)

    t0 = time.time()
    last_tail = ""
    while True:
        time.sleep(5)
        hist = api_get(f"/history/{prompt_id}")
        if prompt_id in hist:
            entry = hist[prompt_id]
            status = entry.get("status", {})
            print(f"Finished {sid} in {time.time() - t0:.1f}s | status={status.get('status_str')}", flush=True)
            # AudioLock ログを確認出力
            for line in open("/content/comfy.log", errors="replace").read().splitlines()[-60:]:
                if "[AudioLock]" in line:
                    print(" ", line, flush=True)
            if status.get("status_str") != "success":
                print("ERROR:", json.dumps(status.get("messages", []), ensure_ascii=False)[:2500], flush=True)
                print(open("/content/comfy.log", errors="replace").read()[-2500:], flush=True)
                raise SystemExit(f"ComfyUI error on {sid}")
            break
        elapsed = time.time() - t0
        try:
            lines = open("/content/comfy.log", errors="replace").read().splitlines()
            tail = lines[-1] if lines else ""
            if tail != last_tail or int(elapsed) % 30 < 5:
                gpu_mem = subprocess.run(
                    ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total", "--format=csv,noheader"],
                    capture_output=True, text=True,
                ).stdout.strip()
                print(f"[{sid} {elapsed:4.0f}s] GPU({gpu_mem}) | {tail[-120:]}", flush=True)
                last_tail = tail
        except Exception:
            pass
        if elapsed > 2400:
            raise SystemExit(f"Timeout on {sid}")

    hits = sorted(glob.glob(f"{COMFY}/output/{shot['prefix']}*.mp4"), key=os.path.getmtime)
    if not hits:
        raise SystemExit(f"Output MP4 not found for {sid}")
    out_mp4 = hits[-1]
    print(f"OUTPUT_MP4[{sid}]: {out_mp4} ({os.path.getsize(out_mp4) / 2**20:.2f} MB)", flush=True)
    results[sid] = out_mp4

print("\nALL_SYNC_SHOTS_DONE:", json.dumps(results), flush=True)
