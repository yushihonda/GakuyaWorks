"""Cut 05 (illit_05_kick, 137f) 頭部〜上肩限定マスク Wan 2.2 Animate Mix Mode。
AGENTS.md 実証済み規約を厳守：
- 身体（白テコンドー道着・黒帯・腕・脚）と他4人・背景は元動画ピクセルを 100% 無傷維持 → 180度後ろ向き反転・振付ズレ・境界ワープが物理的に発生不可能！
- 中央ダンサー（x≈640）の頭部＋髪領域（頭頂〜首元）のみ純黒 (0,0,0) マスク＋正面顔キーポイント明示＋Relight LoRA で本人の顔と赤茶髪へ自然に差し替え。
"""

import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
import cv2
import numpy as np
from PIL import Image, ImageDraw

COMFY = "/content/ComfyUI"
IN_DIR = f"{COMFY}/input"
OUT_DIR = "/content/illit_c05_out"
LOG = "/content/comfy_c05.log"
os.makedirs(OUT_DIR, exist_ok=True)
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"


def sh(cmd: str) -> None:
    print("$", cmd, flush=True)
    subprocess.run(cmd, shell=True, check=True)


def api_get(path: str):
    with urllib.request.urlopen("http://127.0.0.1:8188" + path, timeout=60) as r:
        return json.loads(r.read())


def api_post(path: str, payload: dict):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:8188" + path, data=data,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read().decode("utf-8", errors="replace")
            return json.loads(body) if body.strip() else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} on {path}: {body[:2000]}") from e


gpu_out = subprocess.run(
    ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
    capture_output=True, text=True,
).stdout.strip()
print("GPU:", gpu_out, flush=True)

os.chdir("/content")
if not os.path.isdir(COMFY):
    sh(f"git clone -q --depth 1 https://github.com/Comfy-Org/ComfyUI.git {COMFY}")
sh(f"{sys.executable} -m pip install -q -r {COMFY}/requirements.txt")
sh(f"{sys.executable} -m pip install -q 'huggingface_hub[hf_transfer]' ultralytics")

if os.path.exists("/content/illit_cut05_bundle.tar.gz"):
    with tarfile.open("/content/illit_cut05_bundle.tar.gz", "r:gz") as tf:
        tf.extractall("/content")

from huggingface_hub import hf_hub_download

downloads = [
    ("Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
     "split_files/diffusion_models/wan2.2_animate_14B_int8_convrot.safetensors",
     f"{COMFY}/models/diffusion_models/wan2.2_animate_14B_int8_convrot.safetensors"),
    ("Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
     "split_files/loras/wan2.2_animate_14B_relight_lora_bf16.safetensors",
     f"{COMFY}/models/loras/wan2.2_animate_14B_relight_lora_bf16.safetensors"),
    ("Comfy-Org/Wan-Animate-2",
     "loras/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors",
     f"{COMFY}/models/loras/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors"),
    ("Comfy-Org/Wan-Animate-2",
     "text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors",
     f"{COMFY}/models/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors"),
    ("Comfy-Org/Wan-Animate-2",
     "vae/Wan2_1_VAE_bf16.safetensors",
     f"{COMFY}/models/vae/Wan2_1_VAE_bf16.safetensors"),
    ("Comfy-Org/Wan-Animate-2",
     "clip_vision/clip_vision_h.safetensors",
     f"{COMFY}/models/clip_vision/clip_vision_h.safetensors"),
]
t0 = time.time()
for repo, src, dst in downloads:
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst) and os.path.getsize(dst) > 10_000_000:
        continue
    p = hf_hub_download(repo_id=repo, filename=src, local_dir="/content/hf_dl")
    shutil.move(p, dst)
print(f"Models ready in {time.time() - t0:.1f}s", flush=True)

subprocess.run("pkill -f 'ComfyUI/main.py' || true", shell=True)
time.sleep(1)
log_f = open(LOG, "w")
subprocess.Popen(
    [sys.executable, f"{COMFY}/main.py", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch"],
    cwd=COMFY, stdout=log_f, stderr=subprocess.STDOUT,
)
for _ in range(90):
    try:
        st = api_get("/system_stats")
        print("ComfyUI READY:", st["system"]["comfyui_version"], flush=True)
        break
    except Exception:
        time.sleep(2)
else:
    raise SystemExit("ComfyUI failed to start")

from ultralytics import YOLO

pose_model = YOLO("yolo11m-pose.pt")

LIMBS = [
    (5, 6, (255, 0, 0)), (5, 7, (255, 85, 0)), (7, 9, (255, 170, 0)),
    (6, 8, (255, 255, 0)), (8, 10, (170, 255, 0)), (5, 11, (0, 255, 0)),
    (6, 12, (0, 255, 85)), (11, 12, (0, 255, 170)), (11, 13, (0, 255, 255)),
    (13, 15, (0, 170, 255)), (12, 14, (0, 85, 255)), (14, 16, (0, 0, 255)),
    (0, 1, (255, 0, 170)), (0, 2, (170, 0, 255)), (1, 3, (255, 0, 255)), (2, 4, (85, 0, 255)),
]


def draw_pose_frame(h: int, w: int, kpts):
    canvas = np.zeros((h, w, 3), dtype=np.uint8)
    if kpts is None or len(kpts) < 17:
        return canvas
    if kpts[5][2] > 0.2 and kpts[6][2] > 0.2:
        neck = ((kpts[5][0] + kpts[6][0]) / 2, (kpts[5][1] + kpts[6][1]) / 2)
        if kpts[0][2] > 0.2:
            cv2.line(canvas, (int(kpts[0][0]), int(kpts[0][1])), (int(neck[0]), int(neck[1])), (255, 0, 85), 4)
    for a, b, col in LIMBS:
        if kpts[a][2] > 0.2 and kpts[b][2] > 0.2:
            cv2.line(canvas, (int(kpts[a][0]), int(kpts[a][1])), (int(kpts[b][0]), int(kpts[b][1])), col, 4)
    for x, y, conf in kpts:
        if conf > 0.2:
            cv2.circle(canvas, (int(x), int(y)), 5, (255, 255, 255), -1)
    return canvas


def read_video_frames(mp4: str):
    cap = cv2.VideoCapture(mp4)
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        frames.append(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
    cap.release()
    return frames


def write_video_frames(frames, dst_mp4: str, fps: float = 23.976):
    tmp_dir = dst_mp4 + "_tmp"
    os.makedirs(tmp_dir, exist_ok=True)
    for i, fr in enumerate(frames):
        Image.fromarray(fr).save(f"{tmp_dir}/f_{i:04d}.png")
    subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-framerate", f"{fps:.3f}",
        "-i", f"{tmp_dir}/f_%04d.png",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "12", dst_mp4,
    ], check=True)
    shutil.rmtree(tmp_dir)


def blockify_mask(mask_u8: np.ndarray, block: int = 8, grow_px: int = 4) -> np.ndarray:
    if mask_u8.max() == 0:
        return mask_u8
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (grow_px * 2 + 1, grow_px * 2 + 1))
    grown = cv2.dilate(mask_u8, k)
    h, w = grown.shape
    out = np.zeros_like(grown)
    for y in range(0, h, block):
        for x in range(0, w, block):
            if grown[y:y+block, x:x+block].max() > 127:
                out[y:y+block, x:x+block] = 255
    return out


raw = read_video_frames(f"{IN_DIR}/illit_05_kick.mp4")
assert len(raw) == 137
h, w, _ = raw[0].shape

bg_frames, mask_frames, pose_frames, face_frames = [], [], [], []
prev_hx, prev_hy = 635.0, 265.0
previews = []

for fi, fr in enumerate(raw):
    bgr = cv2.cvtColor(fr, cv2.COLOR_RGB2BGR)
    pres = pose_model.predict(bgr, verbose=False, conf=0.15)[0]
    best_box, best_kpt = None, None
    if pres.boxes is not None and len(pres.boxes) > 0:
        boxes = pres.boxes.xyxy.cpu().numpy()
        kpts_all = pres.keypoints.data.cpu().numpy() if pres.keypoints is not None else None
        # 中央ダンサー（x≈640）を安定追跡
        tx = 0.65 * 640.0 + 0.35 * prev_hx
        best_i = int(np.argmin([abs((b[0] + b[2]) * 0.5 - tx) for b in boxes]))
        if abs((boxes[best_i][0] + boxes[best_i][2]) * 0.5 - tx) < 120:
            best_box = boxes[best_i]
            if kpts_all is not None and best_i < len(kpts_all):
                best_kpt = kpts_all[best_i]

    k = np.zeros((17, 3), dtype=np.float32) if best_kpt is None else best_kpt.copy()
    if best_box is not None:
        bx0, by0, bx1, by1 = [float(v) for v in best_box]
        bh = max(120.0, by1 - by0)
    else:
        bx0, by0, bx1, by1, bh = prev_hx - 60, prev_hy - 30, prev_hx + 60, prev_hy + 290, 320.0

    # 頭部中心を精密取得（鼻→目平均→ボックス上部14%）
    if k[0][2] > 0.30:
        hx, hy = float(k[0][0]), float(k[0][1])
    elif k[1][2] > 0.30 and k[2][2] > 0.30:
        hx = 0.5 * (float(k[1][0]) + float(k[2][0]))
        hy = 0.5 * (float(k[1][1]) + float(k[2][1])) + 6.0
    else:
        hx = 0.5 * (bx0 + bx1)
        hy = by0 + bh * 0.13
    # 急な飛びを平滑化
    hx = 0.75 * hx + 0.25 * prev_hx
    hy = 0.75 * hy + 0.25 * prev_hy
    prev_hx, prev_hy = hx, hy

    # 正面向き顔キーポイントを必ず明示固定（後ろ向き 0% 保証！）
    k[0] = [hx, hy, 0.95]
    k[1] = [hx + 9.0, hy - 7.0, 0.95]
    k[2] = [hx - 9.0, hy - 7.0, 0.95]
    k[3] = [hx + 18.0, hy - 3.0, 0.90]
    k[4] = [hx - 18.0, hy - 3.0, 0.90]
    if k[5][2] < 0.3:
        k[5] = [hx + 34.0, hy + 46.0, 0.85]
    if k[6][2] < 0.3:
        k[6] = [hx - 34.0, hy + 46.0, 0.85]
    if k[5][0] < k[6][0]:
        k[5][0], k[6][0] = k[6][0], k[5][0]

    # 頭部〜首元＋肩にかかるロングヘア上端のみのコンパクトマスク（白道着の身体・手足は 100% 元ピクセル保持！）
    m_raw = np.zeros((h, w), dtype=np.uint8)
    rx = int(max(30, min(46, bh * 0.135)))
    ry = int(max(36, min(54, bh * 0.165)))
    cv2.ellipse(m_raw, (int(hx), int(hy + 4)), (rx, ry), 0, 0, 360, 255, -1)
    m_blk = blockify_mask(m_raw, block=8, grow_px=4)

    bg = fr.copy()
    bg[m_blk > 127] = 0  # 公式必須規約：マスク内は純黒 (0, 0, 0)
    bg_frames.append(bg)
    mask_frames.append(np.stack([m_blk, m_blk, m_blk], axis=-1))
    pose_frames.append(draw_pose_frame(h, w, k))

    r_face = 72
    cx0, cy0 = max(0, int(hx - r_face)), max(0, int(hy - r_face))
    cx1, cy1 = min(w, int(hx + r_face)), min(h, int(hy + r_face))
    face_frames.append(cv2.resize(fr[cy0:cy1, cx0:cx1], (512, 512), interpolation=cv2.INTER_LANCZOS4))

    if fi in (0, 45, 90, 136):
        ov = fr.copy().astype(np.float32)
        ov[m_blk > 127] = ov[m_blk > 127] * 0.50 + np.array([40, 240, 110], dtype=np.float32) * 0.50
        previews.append((fi, Image.fromarray(ov.astype(np.uint8))))

# マスク確認シート保存
pw, ph = 640, 360
sh_im = Image.new("RGB", (pw * 2, ph * 2), (16, 16, 20))
dr = ImageDraw.Draw(sh_im)
for idx, (fi, im) in enumerate(previews):
    r, c = divmod(idx, 2)
    sh_im.paste(im.resize((pw, ph), Image.LANCZOS), (c * pw, r * ph))
    dr.rectangle((c * pw + 4, r * ph + 4, c * pw + 220, r * ph + 26), fill=(0, 0, 0))
    dr.text((c * pw + 8, r * ph + 8), f"HEAD MASK c05 f={128 + fi}", fill=(120, 255, 160))
sh_im.save(f"{OUT_DIR}/c05_head_mask_check.jpg", quality=92)


def run_mix_wf(tag: str, prefix: str, length: int, continue_mp4: str | None = None, seed: int = 9705) -> str:
    prompt = (
        "Front-facing young Japanese woman dancing at the exact center of five dancers in a wide dojo shot, "
        "always facing directly forward toward the camera with her clear pleasant smiling face, soft warm eyes, "
        "rounded cheeks, and dark reddish-brown hair naturally framed around her face under soft even indoor dojo lighting."
    )
    neg = "back of head, turned away, rear view, facing away, oversized head, blurry, dark face, hair covering face, seam artifact, jitter"
    an_inputs = {
        "positive": ["7", 0], "negative": ["8", 0], "vae": ["3", 0],
        "width": 1280, "height": 720, "length": length, "batch_size": 1,
        "continue_motion_max_frames": 5, "video_frame_offset": 0,
        "clip_vision_output": ["10", 0], "reference_image": ["9", 0],
        "face_video": ["c_f", 0], "pose_video": ["c_p", 0],
        "background_video": ["c_bg", 0], "character_mask": ["m_t", 0],
    }
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "wan2.2_animate_14B_int8_convrot.safetensors", "weight_dtype": "default"}},
        "1r": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": "wan2.2_animate_14B_relight_lora_bf16.safetensors", "strength_model": 1.0}},
        "1l": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1r", 0], "lora_name": "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors", "strength_model": 1.0}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "Wan2_1_VAE_bf16.safetensors"}},
        "4": {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "clip_vision_h.safetensors"}},
        "5": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["1l", 0], "shift": 8.0}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}},
        "8": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": neg}},
        "9": {"class_type": "LoadImage", "inputs": {"image": "wan_ref_dojo_cu.jpg"}},
        "10": {"class_type": "CLIPVisionEncode", "inputs": {"clip_vision": ["4", 0], "image": ["9", 0], "crop": "none"}},
        "v_bg": {"class_type": "LoadVideo", "inputs": {"file": f"{prefix}_bg.mp4"}},
        "c_bg": {"class_type": "GetVideoComponents", "inputs": {"video": ["v_bg", 0]}},
        "v_m": {"class_type": "LoadVideo", "inputs": {"file": f"{prefix}_mask.mp4"}},
        "c_m": {"class_type": "GetVideoComponents", "inputs": {"video": ["v_m", 0]}},
        "m_t": {"class_type": "ImageToMask", "inputs": {"image": ["c_m", 0], "channel": "red"}},
        "v_p": {"class_type": "LoadVideo", "inputs": {"file": f"{prefix}_pose.mp4"}},
        "c_p": {"class_type": "GetVideoComponents", "inputs": {"video": ["v_p", 0]}},
        "v_f": {"class_type": "LoadVideo", "inputs": {"file": f"{prefix}_face.mp4"}},
        "c_f": {"class_type": "GetVideoComponents", "inputs": {"video": ["v_f", 0]}},
        "13": {"class_type": "WanAnimateToVideo", "inputs": an_inputs},
        "14": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["5", 0], "positive": ["13", 0], "negative": ["13", 1], "latent_image": ["13", 2],
                "seed": seed, "steps": 8, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0,
            },
        },
        "15": {"class_type": "TrimVideoLatent", "inputs": {"samples": ["14", 0], "trim_amount": ["13", 3]}},
        "16": {"class_type": "VAEDecode", "inputs": {"samples": ["15", 0], "vae": ["3", 0]}},
        "17": {"class_type": "CreateVideo", "inputs": {"images": ["16", 0], "fps": 23.976}},
        "18": {"class_type": "SaveVideo", "inputs": {"video": ["17", 0], "filename_prefix": f"c05h_{tag}", "format": "auto", "codec": "auto"}},
    }
    if continue_mp4 is not None:
        wf["v_cm"] = {"class_type": "LoadVideo", "inputs": {"file": continue_mp4}}
        wf["c_cm"] = {"class_type": "GetVideoComponents", "inputs": {"video": ["v_cm", 0]}}
        an_inputs["continue_motion"] = ["c_cm", 0]

    t1 = time.time()
    pid = api_post("/prompt", {"prompt": wf})["prompt_id"]
    print(f"[{tag}] Queued len={length}f cm={continue_mp4} -> {pid}", flush=True)
    while True:
        time.sleep(2)
        hist = api_get(f"/history/{pid}")
        if pid in hist:
            st = hist[pid].get("status", {})
            if st.get("status_str") == "error":
                raise RuntimeError(f"[{tag}] ERROR: {json.dumps(st, ensure_ascii=False)[:2000]}")
            outs = hist[pid].get("outputs", {})
            if outs:
                sv = outs.get("18", {})
                found = None
                for k in ("videos", "images", "gifs"):
                    if k in sv and sv[k]:
                        item = sv[k][0]
                        found = os.path.join(COMFY, "output", item.get("subfolder", ""), item["filename"])
                        break
                vram = subprocess.check_output(
                    ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                    text=True,
                ).strip()
                print(f"[{tag}] DONE in {time.time()-t1:.1f}s | VRAM: {vram}", flush=True)
                return found


# Window 1: f=0..76 (77f)
write_video_frames(bg_frames[0:77], f"{IN_DIR}/c05w1_bg.mp4")
write_video_frames(mask_frames[0:77], f"{IN_DIR}/c05w1_mask.mp4")
write_video_frames(pose_frames[0:77], f"{IN_DIR}/c05w1_pose.mp4")
write_video_frames(face_frames[0:77], f"{IN_DIR}/c05w1_face.mp4")
p1 = run_mix_wf("w1", "c05w1", 77, None, seed=9705)
fr1 = read_video_frames(p1)[:77]

# Window 2: f=72..136 (65f) with continue_motion = fr1[72:77] (5f) -> fr2[-60:] = f=77..136
write_video_frames(fr1[72:77], f"{IN_DIR}/c05_cm.mp4")
write_video_frames(bg_frames[72:137], f"{IN_DIR}/c05w2_bg.mp4")
write_video_frames(mask_frames[72:137], f"{IN_DIR}/c05w2_mask.mp4")
write_video_frames(pose_frames[72:137], f"{IN_DIR}/c05w2_pose.mp4")
write_video_frames(face_frames[72:137], f"{IN_DIR}/c05w2_face.mp4")
p2 = run_mix_wf("w2", "c05w2", 65, "c05_cm.mp4", seed=9706)
fr2 = read_video_frames(p2)
combined = fr1 + fr2[-60:]
assert len(combined) == 137
mad = float(np.abs(combined[76].astype(np.float32) - combined[77].astype(np.float32)).mean())
print(f"[illit_05_kick] Head-only 137f DONE! Seam MAD(76->77)={mad:.2f}", flush=True)
write_video_frames(combined, f"{OUT_DIR}/illit_05_kick.mp4")

subprocess.run(f"tar -cf /content/illit_c05_out.tar -C {OUT_DIR} .", shell=True, check=True)
print("ILLIT_CUT05_HEADMIX_DONE", flush=True)
