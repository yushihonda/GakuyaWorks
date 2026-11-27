"""Wan 2.2 Animate Mix Mode の最重要規約（マスク内は必ず黒 (0,0,0) ＝生成トリガー）＋
4倍時間整列（Cut 15 高速パン）＋正面骨格固定（Cut 16）＋黄マント除外（Cut 03）を組み合わせて
残り 3 カット（Cut 03 / Cut 15 / Cut 16）を約 3 分で完璧に仕上げる。"""

import json
import os
import shutil
import subprocess
import time
import urllib.request
import cv2
import numpy as np
from PIL import Image
from ultralytics import SAM, YOLO

COMFY = "/content/ComfyUI"
IN_DIR = f"{COMFY}/input"
OUT_DIR = "/content/wan_r3_out"
os.makedirs(OUT_DIR, exist_ok=True)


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


pose_model = YOLO("yolo11m-pose.pt")
sam_model = SAM("sam2.1_b.pt")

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


def blockify_mask(mask_u8: np.ndarray, block: int = 16, grow_px: int = 8) -> np.ndarray:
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


def black_mask_bg(fr_rgb: np.ndarray, mask_u8: np.ndarray) -> np.ndarray:
    """Wan 2.2 Animate 公式規約：マスク領域を黒 (0, 0, 0) にすることでモデルへ人物生成トリガーを渡す。"""
    out = fr_rgb.copy()
    out[mask_u8 > 127] = 0
    return out


def run_mix_wf(cid: str, length: int, prompt: str, ref_img: str = "mori_mix_ref.jpg", seed: int = 7101) -> str:
    neg = "blurry, distorted face, blonde hair, back of head, turned away, empty background, black artifact, seam, jitter"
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
        "9": {"class_type": "LoadImage", "inputs": {"image": ref_img}},
        "10": {"class_type": "CLIPVisionEncode", "inputs": {"clip_vision": ["4", 0], "image": ["9", 0], "crop": "none"}},
        "v_bg": {"class_type": "LoadVideo", "inputs": {"file": f"r3_bg_{cid}.mp4"}},
        "c_bg": {"class_type": "GetVideoComponents", "inputs": {"video": ["v_bg", 0]}},
        "v_m": {"class_type": "LoadVideo", "inputs": {"file": f"r3_mask_{cid}.mp4"}},
        "c_m": {"class_type": "GetVideoComponents", "inputs": {"video": ["v_m", 0]}},
        "m_t": {"class_type": "ImageToMask", "inputs": {"image": ["c_m", 0], "channel": "red"}},
        "v_p": {"class_type": "LoadVideo", "inputs": {"file": f"r3_pose_{cid}.mp4"}},
        "c_p": {"class_type": "GetVideoComponents", "inputs": {"video": ["v_p", 0]}},
        "v_f": {"class_type": "LoadVideo", "inputs": {"file": f"r3_face_{cid}.mp4"}},
        "c_f": {"class_type": "GetVideoComponents", "inputs": {"video": ["v_f", 0]}},
        "13": {
            "class_type": "WanAnimateToVideo",
            "inputs": {
                "positive": ["7", 0], "negative": ["8", 0], "vae": ["3", 0],
                "width": 1280, "height": 720, "length": length, "batch_size": 1,
                "continue_motion_max_frames": 5, "video_frame_offset": 0,
                "clip_vision_output": ["10", 0], "reference_image": ["9", 0],
                "face_video": ["c_f", 0], "pose_video": ["c_p", 0],
                "background_video": ["c_bg", 0], "character_mask": ["m_t", 0],
            },
        },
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
        "18": {"class_type": "SaveVideo", "inputs": {"video": ["17", 0], "filename_prefix": f"wan_r3_{cid}", "format": "auto", "codec": "auto"}},
    }
    t0 = time.time()
    pid = api_post("/prompt", {"prompt": wf})["prompt_id"]
    print(f"[{cid}] Queued Mix {length}f -> {pid}", flush=True)
    while True:
        time.sleep(2)
        hist = api_get(f"/history/{pid}")
        if pid in hist:
            st = hist[pid].get("status", {})
            if st.get("status_str") == "error":
                raise RuntimeError(f"[{cid}] ERROR: {json.dumps(st)[:1500]}")
            outs = hist[pid].get("outputs", {})
            if outs:
                sv = outs.get("18", {})
                found = None
                for k in ("videos", "images", "gifs"):
                    if k in sv and sv[k]:
                        item = sv[k][0]
                        found = os.path.join(COMFY, "output", item.get("subfolder", ""), item["filename"])
                        break
                dst = f"{OUT_DIR}/{cid}.mp4"
                shutil.copyfile(found, dst)
                print(f"[{cid}] DONE in {time.time()-t0:.1f}s -> {dst}", flush=True)
                return dst


# ============================================================
# 1. Cut 03 (wan_03_capes): 奥の佐野さん頭部（x=415..560, y=145..295）のみ黒マスク＋黄マント完全保護＋骨格描画
# ============================================================
raw03 = read_video_frames(f"{IN_DIR}/wan_03_capes.mp4")
frames03 = raw03 + [raw03[-1].copy() for _ in range(17 - len(raw03))]
bg03, m03, p03, f03 = [], [], [], []
for fi, fr in enumerate(frames03):
    h, w, _ = fr.shape
    r_c, g_c, b_c = fr[:, :, 0].astype(np.int16), fr[:, :, 1].astype(np.int16), fr[:, :, 2].astype(np.int16)
    yellow_cape = (r_c > 110) & (g_c > 85) & ((r_c - b_c) > 55) & ((g_c - b_c) > 40)
    # 佐野さんの頭は f=0..11 で少しずつ左へズームアウト (x: 475->515, y: 205->255)
    cx = int(475 + min(fi, 11) * 3.5)
    cy = int(205 + min(fi, 11) * 4.2)
    m_raw = np.zeros((h, w), dtype=np.uint8)
    cv2.ellipse(m_raw, (cx, cy), (62, 66), 0, 0, 360, 255, -1)
    m_raw[yellow_cape] = 0
    m_blk = blockify_mask(m_raw, block=16, grow_px=4)
    # 頭部位置の簡易正面・左向きキーポイントを明示描画（モデルが頭部を確実に描くため！）
    kpt03 = np.zeros((17, 3), dtype=np.float32)
    kpt03[0] = [cx - 12, cy, 0.9]
    kpt03[1] = [cx - 5, cy - 10, 0.9]
    kpt03[2] = [cx - 18, cy - 10, 0.9]
    kpt03[3] = [cx + 12, cy - 6, 0.9]
    kpt03[5] = [cx + 20, cy + 55, 0.9]
    kpt03[6] = [cx - 20, cy + 55, 0.9]
    bg03.append(black_mask_bg(fr, m_blk))
    m03.append(np.stack([m_blk, m_blk, m_blk], axis=-1))
    p03.append(draw_pose_frame(h, w, kpt03))
    f03.append(cv2.resize(fr[max(0, cy-85):min(h, cy+85), max(0, cx-85):min(w, cx+85)], (512, 512), interpolation=cv2.INTER_LANCZOS4))

write_video_frames(bg03, f"{IN_DIR}/r3_bg_wan_03_capes.mp4")
write_video_frames(m03, f"{IN_DIR}/r3_mask_wan_03_capes.mp4")
write_video_frames(p03, f"{IN_DIR}/r3_pose_wan_03_capes.mp4")
write_video_frames(f03, f"{IN_DIR}/r3_face_wan_03_capes.mp4")
run_mix_wf("wan_03_capes", 17,
           "Japanese male pop idol with short natural black hair in crimson-pink matador jacket looking left in stage line under cool blue concert lighting.",
           seed=7103)

# ============================================================
# 2. Cut 15 (wan_15_end_pan): 4x時間整列 (7f -> 29f) ＋ 黒マスク (0,0,0) トリガー！
# ============================================================
raw15 = read_video_frames(f"{IN_DIR}/wan_15_end_pan.mp4")
orig_idx_map = [oi for oi in range(len(raw15)) for _ in range(4)] + [len(raw15) - 1]
cache15 = {}
for oi, fr in enumerate(raw15):
    h, w, _ = fr.shape
    tx = max(120.0, 980.0 - oi * 124.0)
    bgr = cv2.cvtColor(fr, cv2.COLOR_RGB2BGR)
    pres = pose_model.predict(bgr, verbose=False, conf=0.15)[0]
    best_box, best_kpt = None, None
    if pres.boxes is not None and len(pres.boxes) > 0:
        boxes = pres.boxes.xyxy.cpu().numpy()
        kpts_all = pres.keypoints.data.cpu().numpy() if pres.keypoints is not None else None
        best_i = int(np.argmin([abs((b[0] + b[2]) * 0.5 - tx) for b in boxes]))
        if abs((boxes[best_i][0] + boxes[best_i][2]) * 0.5 - tx) < 180:
            best_box = boxes[best_i]
            if kpts_all is not None and best_i < len(kpts_all):
                best_kpt = kpts_all[best_i]
    if best_box is None:
        best_box = np.array([max(0, tx - 170), h * 0.08, min(w, tx + 170), h * 0.99], dtype=np.float32)
    sres = sam_model.predict(bgr, bboxes=[best_box.tolist()], verbose=False)[0]
    m_raw = (sres.masks.data[0].cpu().numpy() > 0.5).astype(np.uint8) * 255
    m_raw = cv2.resize(m_raw, (w, h), interpolation=cv2.INTER_NEAREST)
    m_blk = blockify_mask(m_raw, block=16, grow_px=10)
    bg_blk = black_mask_bg(fr, m_blk)
    pose_fr = draw_pose_frame(h, w, best_kpt)
    fx = best_kpt[0][0] if (best_kpt is not None and best_kpt[0][2] > 0.2) else (best_box[0] + best_box[2]) * 0.5
    fy = best_kpt[0][1] if (best_kpt is not None and best_kpt[0][2] > 0.2) else best_box[1] + 100
    r = 140
    cx0, cy0, cx1, cy1 = max(0, int(fx - r)), max(0, int(fy - r)), min(w, int(fx + r)), min(h, int(fy + r))
    face_fr = cv2.resize(fr[cy0:cy1, cx0:cx1], (512, 512), interpolation=cv2.INTER_LANCZOS4)
    cache15[oi] = (bg_blk, np.stack([m_blk, m_blk, m_blk], axis=-1), pose_fr, face_fr)

bg15, m15, p15, f15 = [], [], [], []
for oi in orig_idx_map:
    b, m, p, f = cache15[oi]
    bg15.append(b); m15.append(m); p15.append(p); f15.append(f)

write_video_frames(bg15, f"{IN_DIR}/r3_bg_wan_15_end_pan_4x.mp4")
write_video_frames(m15, f"{IN_DIR}/r3_mask_wan_15_end_pan_4x.mp4")
write_video_frames(p15, f"{IN_DIR}/r3_pose_wan_15_end_pan_4x.mp4")
write_video_frames(f15, f"{IN_DIR}/r3_face_wan_15_end_pan_4x.mp4")
out15_4x = run_mix_wf("wan_15_end_pan_4x", 29,
                      "Front-facing Japanese male pop idol with short natural black hair in ornate crimson-pink and gold matador jacket standing at vintage silver microphone under misty blue concert spotlights, looking straight ahead at the camera.",
                      seed=7115)
gen15_4x = read_video_frames(out15_4x)
picked15 = [gen15_4x[min(oi * 4 + 2, len(gen15_4x) - 1)] for oi in range(7)]
write_video_frames(picked15, f"{OUT_DIR}/wan_15_end_pan.mp4")
print("[wan_15_end_pan] Extracted 7 sharp temporally-aligned black-trigger frames!", flush=True)

# ============================================================
# 3. Cut 16 (wan_16_end_cape): f=0..7 黒マスク（頭部〜上肩）＋明示的な正面向きキーポイント固定！
# ============================================================
raw16 = read_video_frames(f"{IN_DIR}/wan_16_end_cape.mp4")
frames16 = raw16 + [raw16[-1].copy() for _ in range(29 - len(raw16))]
bg16, m16, p16, f16 = [], [], [], []
last_f16 = np.zeros((512, 512, 3), dtype=np.uint8)
# 明示的な正面向き骨格（nose, L/R eye, L/R ear, L/R shoulder を左右反転しない正面座標で固定！）
kpt16 = np.zeros((17, 3), dtype=np.float32)
kpt16[0] = [640, 260, 0.95]   # nose
kpt16[1] = [650, 250, 0.95]   # left eye (viewer right)
kpt16[2] = [630, 250, 0.95]   # right eye (viewer left)
kpt16[3] = [664, 256, 0.90]   # left ear
kpt16[4] = [616, 256, 0.90]   # right ear
kpt16[5] = [682, 326, 0.95]   # left shoulder (viewer right)
kpt16[6] = [598, 326, 0.95]   # right shoulder (viewer left)
kpt16[11] = [668, 490, 0.90]  # left hip
kpt16[12] = [612, 490, 0.90]  # right hip

for fi, fr in enumerate(frames16):
    h, w, _ = fr.shape
    if fi >= 8:
        bg16.append(fr.copy())
        m16.append(np.zeros((h, w, 3), dtype=np.uint8))
        p16.append(np.zeros((h, w, 3), dtype=np.uint8))
        f16.append(last_f16.copy())
        continue
    r_c, g_c, b_c = fr[:, :, 0].astype(np.int16), fr[:, :, 1].astype(np.int16), fr[:, :, 2].astype(np.int16)
    red_cape = (r_c > 110) & ((r_c - g_c) > 35) & ((r_c - b_c) > 20)
    m_raw = np.zeros((h, w), dtype=np.uint8)
    # 頭部〜上胸（y=205..375, x=585..695）に黒マスク（赤マント上昇時は前面保護）
    cv2.ellipse(m_raw, (640, 278), (54, 72), 0, 0, 360, 255, -1)
    if fi >= 5:
        m_raw[red_cape] = 0
    m_blk = blockify_mask(m_raw, block=16, grow_px=6)
    bg16.append(black_mask_bg(fr, m_blk))
    m16.append(np.stack([m_blk, m_blk, m_blk], axis=-1))
    p16.append(draw_pose_frame(h, w, kpt16))
    last_f16 = cv2.resize(fr[190:350, 560:720], (512, 512), interpolation=cv2.INTER_LANCZOS4)
    f16.append(last_f16.copy())

write_video_frames(bg16, f"{IN_DIR}/r3_bg_wan_16_end_cape.mp4")
write_video_frames(m16, f"{IN_DIR}/r3_mask_wan_16_end_cape.mp4")
write_video_frames(p16, f"{IN_DIR}/r3_pose_wan_16_end_cape.mp4")
write_video_frames(f16, f"{IN_DIR}/r3_face_wan_16_end_cape.mp4")
run_mix_wf("wan_16_end_cape", 29,
           "Front-facing Japanese male pop idol with short natural black hair facing directly forward looking into the camera at a vintage microphone in crimson-pink matador jacket under misty blue spotlights.",
           seed=7116)

subprocess.run(f"tar -cf /content/wan_r3_out.tar -C {OUT_DIR} .", shell=True, check=True)
print("WAN_R3_FINAL3_DONE", flush=True)
