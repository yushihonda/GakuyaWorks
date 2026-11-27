"""森さん「磁石(Magnet)」11秒 和室金屏風ダンス＆リップシンク MV 4カット連続生成（Round 2 全面改善版）
- Cut 1: 斜め3/4胸上ミディアムクローズアップ、片手を襟元・胸元へ添えたグルーヴ歌唱（正面棒立ち脱却）
- Cut 2: 5人全員フレーム内完結、スタイリッシュなシンクロダンス（ガニ股・直立不動解消）、森さんは黒レザーブーツ
- Cut 3: 他3カットと完全同照度の落ち着いた暖色アンバー照明（白飛び点光源ゼロ）、幅広固定ストラップ、腰に手を置くクールな表情
- Cut 4: 頭頂部ヘッドルーム十分な左3/4緩アーク＋控えめプッシュイン（Cut 1との差別化・頭切れゼロ）
"""

import glob
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

COMFY = "/content/ComfyUI"
BASE_URL = "http://127.0.0.1:8188"
SRC_WAV = "/content/magnet_source_full.wav"
VOCALS_WAV = "/content/magnet_vocals_only.wav"

if not os.path.exists(VOCALS_WAV):
    try:
        print("=== Running Demucs vocal separation (Magnet R2) ===", flush=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "demucs"], check=True)
        subprocess.run(
            [sys.executable, "-m", "demucs", "-n", "htdemucs", "--two-stems=vocals",
             SRC_WAV, "-o", "/content/sep_magnet"],
            check=True,
        )
        cand = sorted(glob.glob("/content/sep_magnet/**/vocals.wav", recursive=True))
        if cand:
            shutil.copyfile(cand[0], VOCALS_WAV)
            print(f"Demucs vocals ready: {VOCALS_WAV}", flush=True)
        else:
            raise RuntimeError("vocals.wav not found")
    except Exception as exc:
        print(f"Demucs fallback to source wav: {exc}", flush=True)
        shutil.copyfile(SRC_WAV, VOCALS_WAV)

BASE_ROOM = (
    "Live-action cinematic Japanese pop dance music video inside a moody luxurious traditional tatami room "
    "with lined tatami mats, ornate matte golden-leaf fusuma painted with Japanese pine trees and cranes, "
    "dark wooden beams, and small red decorative tassels hanging from the upper lintel, "
    "lit by consistent low-key warm golden-amber indirect room lighting and soft even diffused front fill on the faces, "
    "with balanced cinema exposure and rich dark shadows. "
)
MORI_ID = (
    "The young Japanese male performer from <Picture 1> and <Picture 2> (S1), preserving his exact face "
    "(eyes, eyebrows, nose, lips, jawline) and natural short textured dark black hair styled cleanly for a music video, "
)
BLACK_OUTFIT = (
    "wearing the cropped black lace-up jacket from <Picture 1> over a fitted black sleeveless mock-neck covering his chest, "
    "the hem ending just above the waist with only a narrow band of midriff visible, high-waisted full-length black trousers, "
    "and sleek black leather dance boots. "
)
OLIVE_OUTFIT = (
    "wearing the cropped olive-green overlay jacket with wide structured flat black fabric shoulder-to-hem straps sewn cleanly onto the garment from <Picture 1> "
    "over a fitted black long-sleeve shirt, the hem ending just above the waist with only a narrow band of midriff visible, and high-waisted full-length black trousers. "
)
BACKUP = (
    "Flanked cleanly left and right inside the frame by four backup dancers in cropped dark teal jackets over chest-covering black inner tops, "
    "a narrow band of midriff, high-waisted full-length black trousers, and sleek red dance shoes. "
)

SHOTS = [
    {
        "id": "magnet_01_intro",
        "prefix": "video/magnet_r2_c01",
        "anchor_src": "/content/mori_magnet_black.jpg",
        "anchor_name": "mori_magnet_black.jpg",
        "start_sec": 0.00,
        "length": 56,  # 2.333s (1.84s使用)
        "seed": 2026112751,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] {BASE_ROOM}"
            f"{MORI_ID}{BLACK_OUTFIT}"
            "Shot on a 50mm cinema lens with creamy shallow depth of field and comfortable headroom above his hair. "
            "Start framing: stylish chest-up medium close-up angled at a cool 20-degree three-quarter turn, positioned slightly off-center right against the softly blurred golden pine fusuma. "
            "Camera movement and action: smooth lateral glide left-to-right with a gentle push-in as (S1) raises one hand casually near his jacket lapel, rolls his shoulder smoothly on the beat with an intense composed gaze into the lens, and begins singing in expressive, clear lip synchronization with the supplied Japanese vocal track.\n\n"
            "overall_soundscape: Stylish Japanese R&B pop dance song with crisp beat and smooth male vocal.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "id": "magnet_02_group",
        "prefix": "video/magnet_r2_c02",
        "anchor_src": "/content/mori_magnet_black.jpg",
        "anchor_name": "mori_magnet_black.jpg",
        "start_sec": 1.84,
        "length": 73,  # 3.042s (2.73s使用)
        "seed": 2026112752,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] {BASE_ROOM}"
            f"At center foreground in sleek black boots, a half-step ahead of the formation on the tatami floor, {MORI_ID}{BLACK_OUTFIT}"
            f"{BACKUP}"
            "Shot on a 28mm wide cinema lens with generous side margins so all five dancers remain completely visible inside the frame from head to toe throughout the entire shot. "
            "Camera movement and action: smooth energetic subtle push-in as all five dancers perform sharp synchronized pop-idol choreography in tight unison—stepping forward diagonally on the beat, sweeping both arms cleanly across their chests and snapping out into a sleek angled stance with crisp body isolation, holding a stylish dynamic dance finish while (S1) sings in clear lip synchronization with the supplied Japanese vocal track.\n\n"
            "overall_soundscape: Energetic stylish Japanese pop dance track with punchy rhythm and clear male vocal.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "id": "magnet_03_olive",
        "prefix": "video/magnet_r2_c03",
        "anchor_src": "/content/mori_magnet_olive.jpg",
        "anchor_name": "mori_magnet_olive.jpg",
        "start_sec": 4.57,
        "length": 90,  # 3.750s (3.57s使用)
        "seed": 2026112753,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] {BASE_ROOM}"
            f"{MORI_ID}{OLIVE_OUTFIT}"
            "Shot on a 50mm portrait cinema lens with rich softly lit matte golden-leaf pine and crane fusuma screens and warm dim amber shadows matching the moody low-key exposure of the room, with soft even lighting across the background walls and comfortable headroom. "
            "Start framing: waist-up three-quarter view from behind his left shoulder, (S1) resting his visible right hand firmly on his hip while looking back over his shoulder into the camera with a cool, intense, charismatic expression. "
            "Camera movement and action: smooth cinematic 25-degree arc glide right as (S1) smoothly turns his shoulders toward a composed front three-quarter pose on the beat, keeping his cool magnetic expression and singing continuously in clear, precise lip synchronization with the supplied Japanese vocal track.\n\n"
            "overall_soundscape: Smooth rhythmic Japanese R&B pop music video vocal and groovy beat.\n"
            "non_diegetic_music: N/A"
        ),
    },
    {
        "id": "magnet_04_climax",
        "prefix": "video/magnet_r2_c04",
        "anchor_src": "/content/mori_magnet_black.jpg",
        "anchor_name": "mori_magnet_black.jpg",
        "start_sec": 8.14,
        "length": 73,  # 3.042s (2.84s使用)
        "seed": 2026112754,
        "prompt": (
            f"integrated_multimodal_description: [Shot 1] {BASE_ROOM}"
            f"{MORI_ID}{BLACK_OUTFIT}"
            "Shot on an 85mm portrait cinema lens with creamy shallow depth of field, warm golden rim light outlining his short black hair, and generous headroom above the top of his head maintained through the final frame. "
            "Start framing: intimate chest-up close-up from a dynamic left three-quarter angle with softly blurred golden-leaf pine screens and hanging red tassels in the deep background. "
            "Camera movement and action: slow smooth orbital arc drifting toward eye-level center with a very gentle controlled push-in that preserves full headroom, as (S1) brings one hand up smoothly near his collar on the beat, locks an intense charismatic gaze into the lens, and delivers the final phrase in expressive, precise lip synchronization with the supplied Japanese vocal track.\n\n"
            "overall_soundscape: Climax vocal phrase of a sleek Japanese R&B pop track with warm bass and crisp percussion.\n"
            "non_diegetic_music: N/A"
        ),
    },
]

os.makedirs(os.path.join(COMFY, "input"), exist_ok=True)
shutil.copyfile("/content/mori_ref_face.jpg", os.path.join(COMFY, "input", "mori_ref_face.jpg"))
for s in SHOTS:
    shutil.copyfile(s["anchor_src"], os.path.join(COMFY, "input", s["anchor_name"]))
    dur_sec = s["length"] / 24.0
    slice_wav = f"/content/vocal_slice_{s['id']}.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-ss", f"{s['start_sec']:.3f}", "-t", f"{dur_sec:.4f}",
         "-i", VOCALS_WAV, "-ac", "2", "-ar", "48000", slice_wav],
        check=True,
    )
    s["audio_path"] = slice_wav
    print(f"Prepared {s['id']}: start={s['start_sec']:.2f}s len={s['length']}f ({dur_sec:.2f}s)", flush=True)


def api_get(path: str):
    with urllib.request.urlopen(BASE_URL + path, timeout=60) as res:
        return json.loads(res.read())


def api_post(path: str, payload: dict):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        BASE_URL + path, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as res:
            return 200, json.loads(res.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")


for _ in range(60):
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


def build_graph(shot: dict, ref_size: str) -> dict:
    return {
        "127": {"class_type": "UNETLoader", "inputs": {"unet_name": "minimax_h3_ref2va_pruned_int8_convrot.safetensors", "weight_dtype": "default"}},
        "128": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "type": "minimax", "device": "default"}},
        "119": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_video_vae_fp16.safetensors"}},
        "120": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_audio_vae_fp32.safetensors"}},
        "137": {"class_type": "LoadImage", "inputs": {"image": shot["anchor_name"]}},
        "139": {"class_type": "LoadImage", "inputs": {"image": "mori_ref_face.jpg"}},
        "136": {
            "class_type": "MiniMaxH3ReferenceToVideo",
            "inputs": {
                "clip": ["128", 0],
                "vae": ["119", 0],
                "audio_vae": ["120", 0],
                "ref_images.ref_image_0": ["137", 0],
                "ref_images.ref_image_1": ["139", 0],
                "prompt": shot["prompt"],
                "width": 1344,
                "height": 768,
                "length": shot["length"],
                "ref_image_size": ref_size,
            },
        },
        "200": {
            "class_type": "MiniMaxH3AudioLatentLock",
            "inputs": {
                "av_latent": ["136", 1],
                "audio_vae": ["120", 0],
                "audio_path": shot["audio_path"],
                "lock_strength": 1.0,
            },
        },
        "126": {"class_type": "BasicGuider", "inputs": {"model": ["127", 0], "conditioning": ["136", 0]}},
        "123": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "res_multistep"}},
        "124": {"class_type": "BasicScheduler", "inputs": {"model": ["127", 0], "scheduler": "beta", "steps": 20, "denoise": 1.0}},
        "129": {"class_type": "RandomNoise", "inputs": {"noise_seed": shot["seed"]}},
        "125": {"class_type": "SamplerCustomAdvanced", "inputs": {"noise": ["129", 0], "guider": ["126", 0], "sampler": ["123", 0], "sigmas": ["124", 0], "latent_image": ["200", 0]}},
        "122": {"class_type": "VAEDecode", "inputs": {"samples": ["125", 0], "vae": ["119", 0]}},
        "121": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["125", 0], "vae": ["120", 0]}},
        "130": {"class_type": "CreateVideo", "inputs": {"images": ["122", 0], "audio": ["121", 0], "fps": 24.0}},
        "92": {"class_type": "SaveVideo", "inputs": {"video": ["130", 0], "filename_prefix": shot["prefix"], "format": "auto", "codec": "auto"}},
    }


results = {}
for shot in SHOTS:
    sid = shot["id"]
    print(f"\n=== START MAGNET R2 SHOT: {sid} (len={shot['length']}f) ===", flush=True)
    graph = build_graph(shot, ref_size)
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
            for line in open("/content/comfy.log", errors="replace").read().splitlines()[-60:]:
                if "[AudioLock]" in line:
                    print(" ", line, flush=True)
            if status.get("status_str") != "success":
                print("ERROR:", json.dumps(status.get("messages", []), ensure_ascii=False)[:2500], flush=True)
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

print("\nALL_MAGNET_R2_DONE:", json.dumps(results), flush=True)
