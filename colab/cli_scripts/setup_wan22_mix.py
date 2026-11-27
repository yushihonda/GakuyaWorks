"""Wan 2.2 Animate Mix Mode（WanAnimateToVideo + Relighting LoRA + SAM2 マスク）を同じ A100 に追加セットアップし、
nodes_wan.py の実コードから character_mask / background_video / pose_video / face_video の厳密仕様を確認する。"""

import os
import shutil
import subprocess
from huggingface_hub import hf_hub_download

COMFY = "/content/ComfyUI"
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"

# 1. Wan 2.2 Animate 14B int8_convrot + Relighting LoRA をダウンロード
downloads = [
    ("Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
     "split_files/diffusion_models/wan2.2_animate_14B_int8_convrot.safetensors",
     f"{COMFY}/models/diffusion_models/wan2.2_animate_14B_int8_convrot.safetensors"),
    ("Comfy-Org/Wan_2.2_ComfyUI_Repackaged",
     "split_files/loras/wan2.2_animate_14B_relight_lora_bf16.safetensors",
     f"{COMFY}/models/loras/wan2.2_animate_14B_relight_lora_bf16.safetensors"),
]
for repo, src, dst in downloads:
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst) and os.path.getsize(dst) > 10_000_000:
        print(f"Cached: {dst} ({os.path.getsize(dst)/1e9:.2f} GB)", flush=True)
        continue
    print(f"Downloading {repo}/{src}...", flush=True)
    p = hf_hub_download(repo_id=repo, filename=src, local_dir="/content/hf_dl")
    shutil.move(p, dst)
    print(f"Done: {dst} ({os.path.getsize(dst)/1e9:.2f} GB)", flush=True)

# 2. nodes_wan.py の WanAnimateToVideo 実装をそのまま出力して mask / background_video の規約を 100% 確定
nw_path = f"{COMFY}/comfy_extras/nodes_wan.py"
txt = open(nw_path).read()
idx = txt.find("class WanAnimateToVideo")
print("=== nodes_wan.py: WanAnimateToVideo ===", flush=True)
print(txt[idx:idx+4500], flush=True)

# 3. video_wan2_2_14B_animate.json 内の mask / DrawMaskOnImage / BlockifyMask / GrowMask / DWPreprocessor 配線を確認
import json
tpl = json.load(open("/content/video_wan2_2_14B_animate.json"))
print("=== video_wan2_2_14B_animate.json key nodes ===", flush=True)
for n in tpl.get("nodes", []):
    if n.get("type") in ("GrowMask", "BlockifyMask", "DrawMaskOnImage", "DWPreprocessor", "Sam2Segmentation", "LoraLoaderModelOnly", "ModelSamplingSD3"):
        print(" ", n.get("id"), n.get("type"), n.get("widgets_values"), flush=True)

# 4. ultralytics SAM2 + YOLO-pose の動作確認
from ultralytics import SAM, YOLO
print("ultralytics SAM & YOLO import OK", flush=True)
print("SETUP_WAN22_MIX_DONE", flush=True)
