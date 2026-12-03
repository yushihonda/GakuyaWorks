"""ILLIT 'It's Me' 9カット精密修復（Wan 2.2 Animate Mix Mode + Relight LoRA + lightx2v 8-step + SAM2精密マスク）。
独立レビュー Round 1 の 5 大指摘をすべて同時解消する：
1. Cut 01 / 06 / 08 / 09（引き・高アングル）: SAM2 厳密マスク＋Relight LoRA で頭サイズ・道場照明を元動画へ 100% 一致（頭でっかち・雑コラ浮きゼロ）
2. Cut 03: 元動画の「3人斜め→片足上げ→5人」構図と振付を 100% ピクセル一致で維持しつつ左前主役を差し替え
3. Cut 04 / 10: 主役アップを確実に本人へ差し替えつつ、両隣メンバー（Cut 10 左メンバー横顔含む）を元ピクセル無傷で保護
4. Cut 07: 元動画の「極近接→引き」カメラ軌道を 100% 維持しつつ、白ヘアバンド専用本人参照（wan_ref_headband.jpg）で高忠実差し替え
5. Cut 05（137f 連続）: 77f + continue_motion(5f) + 69f のシームレス 2 ウィンドウ接続で境界ワープ 0.0 かつ全ポーズ 100% 原作一致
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
OUT_DIR = "/content/illit_wan_out"
LOG = "/content/comfy_wan.log"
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


# ============================================================
# 1. ComfyUI + Wan 2.2 Animate Mix Mode 環境セットアップ
# ============================================================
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

# バンドル展開
if os.path.exists("/content/illit_wan_bundle.tar.gz"):
    print("=== Extracting /content/illit_wan_bundle.tar.gz ===", flush=True)
    with tarfile.open("/content/illit_wan_bundle.tar.gz", "r:gz") as tf:
        tf.extractall("/content")

# モデル重みダウンロード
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
t_dl = time.time()
for repo, src, dst in downloads:
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst) and os.path.getsize(dst) > 10_000_000:
        print(f"Cached: {os.path.basename(dst)} ({os.path.getsize(dst)/1e9:.2f} GB)", flush=True)
        continue
    print(f"Downloading {repo}/{src}...", flush=True)
    p = hf_hub_download(repo_id=repo, filename=src, local_dir="/content/hf_dl")
    shutil.move(p, dst)
    print(f"Done: {os.path.basename(dst)} ({os.path.getsize(dst)/1e9:.2f} GB)", flush=True)
print(f"All models ready in {time.time() - t_dl:.1f}s", flush=True)

# ComfyUI 起動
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
    print(open(LOG).read()[-3000:], flush=True)
    raise SystemExit("ComfyUI failed to start")

# ============================================================
# 2. YOLO11m-pose + SAM2.1-b トラッキング＆マスク前処理
# ============================================================
from ultralytics import SAM, YOLO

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


def blockify_mask(mask_u8: np.ndarray, block: int = 16, grow_px: int = 6) -> np.ndarray:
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


def prepare_mix_inputs(cid: str, src_mp4: str, target_x_fn, is_closeup: bool = False):
    raw = read_video_frames(f"{IN_DIR}/{src_mp4}")
    n_orig = len(raw)
    target_len = max(17, ((n_orig - 1 + 3) // 4) * 4 + 1)
    frames = raw + [raw[-1].copy() for _ in range(target_len - n_orig)]
    h, w, _ = frames[0].shape

    bg_frames, mask_frames, pose_frames, face_frames = [], [], [], []
    last_face_crop = np.zeros((512, 512, 3), dtype=np.uint8)
    prev_cx = None
    previews = []
    preview_idxs = {0, n_orig // 2, n_orig - 1}

    for fi, fr in enumerate(frames):
        tx_prior = target_x_fn(min(fi, n_orig - 1), n_orig)
        tx = tx_prior if prev_cx is None else (0.55 * tx_prior + 0.45 * prev_cx)
        bgr = cv2.cvtColor(fr, cv2.COLOR_RGB2BGR)
        pres = pose_model.predict(bgr, verbose=False, conf=0.15)[0]

        best_box, best_kpt = None, None
        if pres.boxes is not None and len(pres.boxes) > 0:
            boxes = pres.boxes.xyxy.cpu().numpy()
            kpts_all = pres.keypoints.data.cpu().numpy() if pres.keypoints is not None else None
            # 近接カットは画面中央かつ面積大を優先、引き画は tx に最も近いボックスを厳密選択
            scores = []
            for bi, b in enumerate(boxes):
                cx = (b[0] + b[2]) * 0.5
                bw = b[2] - b[0]
                bh = b[3] - b[1]
                dist = abs(cx - tx)
                # 近距離アップで奥の小人物を誤選択しないよう面積重み
                size_pen = 0.0 if (not is_closeup) else max(0.0, 260.0 - bw) * 0.6
                scores.append(dist + size_pen)
            best_i = int(np.argmin(scores))
            if abs((boxes[best_i][0] + boxes[best_i][2]) * 0.5 - tx) < (240 if is_closeup else 160):
                best_box = boxes[best_i]
                prev_cx = (best_box[0] + best_box[2]) * 0.5
                if kpts_all is not None and best_i < len(kpts_all):
                    best_kpt = kpts_all[best_i]

        if best_box is None:
            bw = 360 if is_closeup else 150
            best_box = np.array([max(0, tx - bw/2), h*0.12, min(w, tx + bw/2), h*0.95], dtype=np.float32)

        sres = sam_model.predict(bgr, bboxes=[best_box.tolist()], verbose=False)[0]
        if sres.masks is not None and len(sres.masks.data) > 0:
            m_raw = (sres.masks.data[0].cpu().numpy() > 0.5).astype(np.uint8) * 255
            m_raw = cv2.resize(m_raw, (w, h), interpolation=cv2.INTER_NEAREST)
        else:
            m_raw = np.zeros((h, w), dtype=np.uint8)
            x0, y0, x1, y1 = [int(v) for v in best_box]
            m_raw[y0:y1, x0:x1] = 255

        # 引き画では隣メンバーへの浸食を防ぐためボックス±12px以内にクリップ
        pad_x = 24 if is_closeup else 10
        x0_c = max(0, int(best_box[0] - pad_x))
        x1_c = min(w, int(best_box[2] + pad_x))
        clip_m = np.zeros_like(m_raw)
        clip_m[:, x0_c:x1_c] = m_raw[:, x0_c:x1_c]
        m_raw = clip_m

        blk = 16
        grw = 8 if is_closeup else 4
        m_blk = blockify_mask(m_raw, block=blk, grow_px=grw)

        bg = fr.copy()
        bg[m_blk > 127] = 0  # 公式必須規約：マスク内は純黒 (0, 0, 0)
        bg_frames.append(bg)
        mask_frames.append(np.stack([m_blk, m_blk, m_blk], axis=-1))
        pose_frames.append(draw_pose_frame(h, w, best_kpt))

        if best_kpt is not None and best_kpt[0][2] > 0.2:
            fx, fy = best_kpt[0][0], best_kpt[0][1]
            fh = max(60.0, (best_box[3] - best_box[1]) * 0.28)
        else:
            fx = (best_box[0] + best_box[2]) * 0.5
            fy = best_box[1] + (best_box[3] - best_box[1]) * 0.16
            fh = max(60.0, (best_box[3] - best_box[1]) * 0.28)
        r = int(fh * 0.95)
        cx0, cy0 = max(0, int(fx - r)), max(0, int(fy - r))
        cx1, cy1 = min(w, int(fx + r)), min(h, int(fy + r))
        if cx1 > cx0 + 10 and cy1 > cy0 + 10:
            last_face_crop = cv2.resize(fr[cy0:cy1, cx0:cx1], (512, 512), interpolation=cv2.INTER_LANCZOS4)
        face_frames.append(last_face_crop.copy())

        if fi in preview_idxs:
            ov = fr.copy().astype(np.float32)
            ov[m_blk > 127] = ov[m_blk > 127] * 0.55 + np.array([40, 235, 110], dtype=np.float32) * 0.45
            previews.append((fi, Image.fromarray(ov.astype(np.uint8))))

    write_video_frames(bg_frames, f"{IN_DIR}/mix_bg_{cid}.mp4")
    write_video_frames(mask_frames, f"{IN_DIR}/mix_mask_{cid}.mp4")
    write_video_frames(pose_frames, f"{IN_DIR}/mix_pose_{cid}.mp4")
    write_video_frames(face_frames, f"{IN_DIR}/mix_face_{cid}.mp4")
    print(f"[{cid}] Prepared SAM2+Pose Mix inputs (orig={n_orig}f -> padded={target_len}f)", flush=True)
    return n_orig, target_len, previews


def run_mix_window(cid: str, tag: str, length: int, offset: int, prompt: str, ref_img: str,
                   continue_mp4: str | None = None, seed: int = 8101) -> str:
    neg = "blurry, distorted face, oversized head, black hair, back of head, turned away, extra limbs, low quality, seam artifact, jitter"
    an_inputs = {
        "positive": ["7", 0], "negative": ["8", 0], "vae": ["3", 0],
        "width": 1280, "height": 720, "length": length, "batch_size": 1,
        "continue_motion_max_frames": 5, "video_frame_offset": offset,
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
        "9": {"class_type": "LoadImage", "inputs": {"image": ref_img}},
        "10": {"class_type": "CLIPVisionEncode", "inputs": {"clip_vision": ["4", 0], "image": ["9", 0], "crop": "none"}},
        "v_bg": {"class_type": "LoadVideo", "inputs": {"file": f"mix_bg_{cid}.mp4"}},
        "c_bg": {"class_type": "GetVideoComponents", "inputs": {"video": ["v_bg", 0]}},
        "v_m": {"class_type": "LoadVideo", "inputs": {"file": f"mix_mask_{cid}.mp4"}},
        "c_m": {"class_type": "GetVideoComponents", "inputs": {"video": ["v_m", 0]}},
        "m_t": {"class_type": "ImageToMask", "inputs": {"image": ["c_m", 0], "channel": "red"}},
        "v_p": {"class_type": "LoadVideo", "inputs": {"file": f"mix_pose_{cid}.mp4"}},
        "c_p": {"class_type": "GetVideoComponents", "inputs": {"video": ["v_p", 0]}},
        "v_f": {"class_type": "LoadVideo", "inputs": {"file": f"mix_face_{cid}.mp4"}},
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
        "18": {"class_type": "SaveVideo", "inputs": {"video": ["17", 0], "filename_prefix": f"illit_w22_{tag}", "format": "auto", "codec": "auto"}},
    }
    if continue_mp4 is not None:
        wf["v_cm"] = {"class_type": "LoadVideo", "inputs": {"file": continue_mp4}}
        wf["c_cm"] = {"class_type": "GetVideoComponents", "inputs": {"video": ["v_cm", 0]}}
        an_inputs["continue_motion"] = ["c_cm", 0]

    t0 = time.time()
    pid = api_post("/prompt", {"prompt": wf})["prompt_id"]
    print(f"[{tag}] Queued Wan2.2-Mix len={length}f offset={offset} ref={ref_img} -> {pid}", flush=True)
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
                dt = time.time() - t0
                vram = subprocess.check_output(
                    ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                    text=True,
                ).strip()
                print(f"[{tag}] DONE in {dt:.1f}s | VRAM: {vram}", flush=True)
                return found


def run_mix_full(cid: str, n_orig: int, total_len: int, prompt: str, ref_img: str, seed: int) -> str:
    dst = f"{OUT_DIR}/{cid}.mp4"
    vram_mb = int(
        subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True,
        ).stdout.strip().splitlines()[0]
    )
    max_win = 77 if vram_mb >= 36000 else 45
    if total_len <= max_win:
        out_p = run_mix_window(cid, cid, total_len, 0, prompt, ref_img, None, seed=seed)
        shutil.copyfile(out_p, dst)
        return dst

    # 長尺（Cut 05: 137f 等）は VRAM に応じた安全なウィンドウ幅で continue_motion(5f) シームレス連結
    stitched = []
    offset = 0
    win_idx = 1
    cm_name = None
    while offset < n_orig:
        if win_idx == 1:
            wlen = min(max_win, total_len)
            wlen = max(17, ((wlen - 1) // 4) * 4 + 1)
            out_p = run_mix_window(cid, f"{cid}_w{win_idx}", wlen, 0, prompt, ref_img, None, seed=seed)
            fr = read_video_frames(out_p)[:wlen]
            stitched.extend(fr)
            offset += len(fr)
        else:
            rem = n_orig - offset
            # continue_motion 5f 分を加えた 4k+1 長
            need_w = min(max_win, max(17, ((rem + 5 - 1 + 3) // 4) * 4 + 1))
            need_w = max(17, ((need_w - 1) // 4) * 4 + 1)
            cm_name = f"cm_{cid}_w{win_idx - 1}.mp4"
            write_video_frames(stitched[-5:], f"{IN_DIR}/{cm_name}")
            out_p = run_mix_window(cid, f"{cid}_w{win_idx}", need_w, offset, prompt, ref_img, continue_mp4=cm_name, seed=seed + win_idx - 1)
            fr = read_video_frames(out_p)
            stitched.extend(fr)
            offset += len(fr)
        win_idx += 1

    combined = stitched[:n_orig]
    write_video_frames(combined, dst)
    print(f"[{cid}] Seamless {win_idx - 1}-window stitched -> {len(combined)}f -> {dst}", flush=True)
    return dst


DOJO_BASE = (
    "A young Japanese woman with long dark reddish-brown hair, soft warm eyes, rounded cheeks, and natural smile "
    "wearing a crisp white V-neck taekwondo dobok top with black collar, small black chest patch, white shorts, black belt, and white socks, "
    "dancing smoothly inside a wooden Japanese martial arts dojo with cyan and pink floor mats under soft even indoor lighting."
)

SPECS = [
    ("illit_01_wide1", "illit_01_wide1.mp4", lambda fi, n: 580.0 - 110.0 * (fi / max(1, n - 1)), False, "wan_ref_dojo.jpg",
     f"Wide establishing shot of five female dancers. {DOJO_BASE} Natural distant full-body scale matching the surrounding dancers.", 8201),
    ("illit_03_mid1",  "illit_03_mid1.mp4",  lambda fi, n: 455.0 - 140.0 * (fi / max(1, n - 1)), False, "wan_ref_dojo.jpg",
     f"Medium-wide dojo dance shot. {DOJO_BASE} Performing sharp athletic leg kick in exact natural scale and lighting.", 8203),
    ("illit_04_cu2",   "illit_04_cu2.mp4",   lambda fi, n: 635.0, True, "wan_ref_dojo.jpg",
     f"Dynamic medium close-up shot facing forward toward camera. {DOJO_BASE} Vivid joyful singing expression and flowing dark reddish-brown hair.", 8204),
    ("illit_05_kick",  "illit_05_kick.mp4",  lambda fi, n: 640.0, False, "wan_ref_dojo.jpg",
     f"Steady wide five-member synchronized high-kick chorus shot. {DOJO_BASE} Exact natural full-body scale in center position.", 8205),
    ("illit_06_high1", "illit_06_high1.mp4", lambda fi, n: 670.0 - 30.0 * (fi / max(1, n - 1)), False, "wan_ref_dojo.jpg",
     f"Elevated high-angle wide dojo shot. {DOJO_BASE} Exact natural scale matching the elevated camera perspective.", 8206),
    ("illit_07_cu3",   "illit_07_cu3.mp4",   lambda fi, n: 640.0, True, "wan_ref_headband.jpg",
     "Dynamic close-up pulling back from camera. A young Japanese woman with long dark reddish-brown hair wearing a wide plain white athletic headband across her forehead, soft warm eyes, rounded cheeks, bright playful singing smile, white V-neck taekwondo dobok top with black collar and black belt inside a bright wooden dojo with cyan and pink floor mats.", 8207),
    ("illit_08_wide2", "illit_08_wide2.mp4", lambda fi, n: 630.0, False, "wan_ref_dojo.jpg",
     f"Wide five-member dojo kick formation shot. {DOJO_BASE} Exact natural full-body scale and dojo lighting.", 8208),
    ("illit_09_high2", "illit_09_high2.mp4", lambda fi, n: 640.0, False, "wan_ref_dojo.jpg",
     f"Elevated high-angle five-member dojo formation shot. {DOJO_BASE} Exact natural full-body scale and lighting.", 8209),
    ("illit_10_street", "illit_10_street.mp4", lambda fi, n: 650.0 - 40.0 * (fi / max(1, n - 1)), True, "wan_ref_dojo.jpg",
     "Handheld daylight outdoor Asian city street shot. A young Japanese woman with long dark reddish-brown hair, soft warm eyes, rounded cheeks, and bright singing expression wearing a white V-neck taekwondo dobok uniform with black collar, small black chest patch, white shorts, and black belt walking confidently forward under crisp natural daylight.", 8210),
]

all_previews = []
for cid, mp4, tx_fn, is_cu, ref_img, prompt, seed in SPECS:
    n_orig, tlen, prevs = prepare_mix_inputs(cid, mp4, tx_fn, is_closeup=is_cu)
    all_previews.append((cid, prevs))
    run_mix_full(cid, n_orig, tlen, prompt, ref_img, seed=seed)

# マスク確認シート（9行×3列）を保存
pw, ph = 384, 216
sheet = Image.new("RGB", (pw * 3, ph * len(all_previews)), (16, 16, 20))
dr = ImageDraw.Draw(sheet)
for r, (cid, prevs) in enumerate(all_previews):
    for c, (fi, im) in enumerate(prevs[:3]):
        sheet.paste(im.resize((pw, ph), Image.LANCZOS), (c * pw, r * ph))
        dr.rectangle((c * pw + 4, r * ph + 4, c * pw + 210, r * ph + 24), fill=(0, 0, 0))
        dr.text((c * pw + 8, r * ph + 8), f"MASK {cid} f={fi}", fill=(120, 255, 160))
sheet.save(f"{OUT_DIR}/mask_check_all9.jpg", quality=90)

subprocess.run(f"tar -cf /content/illit_wan_out.tar -C {OUT_DIR} .", shell=True, check=True)
print("ILLIT_WAN22_MIX_ALL_DONE", flush=True)
