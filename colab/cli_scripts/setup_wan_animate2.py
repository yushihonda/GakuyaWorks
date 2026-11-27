"""Colab 上に ComfyUI + Wan-Animate-2（Comfy-Org/Wan-Animate-2）および SAM2 追跡マスク環境を構築し、
実際のノード仕様（WanAnimate2ToVideo / WanAnimateToVideo）と重みをプリフライト確認する。"""

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

COMFY = "/content/ComfyUI"
LOG = "/content/comfy.log"


def sh(cmd: str) -> None:
    print("$", cmd, flush=True)
    subprocess.run(cmd, shell=True, check=True)


def api(path: str):
    with urllib.request.urlopen("http://127.0.0.1:8188" + path, timeout=60) as res:
        return json.loads(res.read())


# 1. GPU / RAM / Disk 確認
gpu_out = subprocess.run(
    ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
    capture_output=True, text=True,
).stdout.strip()
import psutil
ram = psutil.virtual_memory().total / 2**30
free = shutil.disk_usage("/content").free / 2**30
vram_mb = int(gpu_out.split(",")[-1].strip()) if "," in gpu_out else 0
print(f"GPU: {gpu_out} MiB / RAM: {ram:.1f} GB / Free disk: {free:.1f} GB", flush=True)
if vram_mb < 22000 or ram < 30:
    raise SystemExit(f"VRAM または RAM 不足: GPU={gpu_out}, RAM={ram:.1f}GB")

# 2. ComfyUI 最新版クローン＆依存導入
os.chdir("/content")
if not os.path.isdir(COMFY):
    sh(f"git clone -q --depth 1 https://github.com/Comfy-Org/ComfyUI.git {COMFY}")
sh(f"{sys.executable} -m pip install -q -r {COMFY}/requirements.txt")
sh(f"{sys.executable} -m pip install -q 'huggingface_hub[hf_transfer]' ultralytics")

# SAM2（元動画から中央メンバーのみを高精度トラッキングマスク化するため）
try:
    import sam2  # noqa: F401
    print("sam2 already installed", flush=True)
except Exception:
    sh(f"{sys.executable} -m pip install -q --no-deps git+https://github.com/facebookresearch/sam2.git")
    sh(f"{sys.executable} -m pip install -q hydra-core iopath")

# 3. Hugging Face 実ファイル一覧の確認
from huggingface_hub import HfApi, hf_hub_download

os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"
hf = HfApi()
for repo in ["Comfy-Org/Wan-Animate-2", "Comfy-Org/Wan_2.2_ComfyUI_Repackaged", "Kijai/WanVideo_comfy"]:
    try:
        files = hf.list_repo_files(repo)
        matched = [f for f in files if any(k in f.lower() for k in ["animate", "relight", "umt5", "clip_vision", "vae", "lightx2v"])]
        print(f"=== HF REPO: {repo} ({len(matched)} matched / {len(files)} total) ===", flush=True)
        for m in matched[:40]:
            print("  ", m, flush=True)
    except Exception as ex:
        print(f"HF repo {repo} check failed: {ex}", flush=True)

# 4. Wan-Animate-2 公式重みダウンロード（VRAM >= 70GB なら bf16、未満は int8_convrot を優先）
models_dir = f"{COMFY}/models"
repo_files = set(hf.list_repo_files("Comfy-Org/Wan-Animate-2"))
want_files = []

# Diffusion model
if vram_mb >= 70000 and "diffusion_models/wan_animate_2_bf16.safetensors" in repo_files:
    want_files.append(("Comfy-Org/Wan-Animate-2", "diffusion_models/wan_animate_2_bf16.safetensors", f"{models_dir}/diffusion_models/wan_animate_2_bf16.safetensors"))
elif "diffusion_models/wan_animate_2_int8_convrot.safetensors" in repo_files:
    want_files.append(("Comfy-Org/Wan-Animate-2", "diffusion_models/wan_animate_2_int8_convrot.safetensors", f"{models_dir}/diffusion_models/wan_animate_2_int8_convrot.safetensors"))
elif "split_files/diffusion_models/wan_animate_2_int8_convrot.safetensors" in repo_files:
    want_files.append(("Comfy-Org/Wan-Animate-2", "split_files/diffusion_models/wan_animate_2_int8_convrot.safetensors", f"{models_dir}/diffusion_models/wan_animate_2_int8_convrot.safetensors"))
else:
    # フォールバック：一覧から diffusion_models の wan_animate を自動検出
    cands = [f for f in sorted(repo_files) if "diffusion_models" in f and "wan_animate" in f and "distill" not in f]
    if cands:
        pick = [f for f in cands if "int8" in f or "fp8" in f] or cands
        want_files.append(("Comfy-Org/Wan-Animate-2", pick[0], f"{models_dir}/diffusion_models/{os.path.basename(pick[0])}"))

# Text encoder / VAE / CLIP Vision
for key, dst_sub in [
    ("umt5_xxl_fp8_e4m3fn_scaled.safetensors", "text_encoders"),
    ("Wan2_1_VAE_bf16.safetensors", "vae"),
    ("clip_vision_h.safetensors", "clip_vision"),
]:
    hits = [f for f in sorted(repo_files) if f.endswith(key)]
    if hits:
        want_files.append(("Comfy-Org/Wan-Animate-2", hits[0], f"{models_dir}/{dst_sub}/{key}"))

# Relighting LoRA / Wan2.2 Animate 補助確認（Wan-Animate-2 本体に不要なら使わないが、有無を確認）
for repo_id, hf_path, local_path in want_files:
    os.makedirs(os.path.dirname(local_path), exist_ok=True)
    if os.path.exists(local_path) and os.path.getsize(local_path) > 10_000_000:
        print(f"Cached: {local_path} ({os.path.getsize(local_path)/1e9:.2f} GB)", flush=True)
        continue
    print(f"Downloading {repo_id}/{hf_path} -> {local_path}", flush=True)
    dl = hf_hub_download(repo_id=repo_id, filename=hf_path, local_dir="/content/hf_dl")
    if os.path.abspath(dl) != os.path.abspath(local_path):
        shutil.move(dl, local_path)
    print(f"Done: {local_path} ({os.path.getsize(local_path)/1e9:.2f} GB)", flush=True)

# 5. 公式テンプレート JSON も取得して構造確認
for tpl in [
    "https://raw.githubusercontent.com/Comfy-Org/workflow_templates/main/templates/video_wan_animate2.json",
    "https://raw.githubusercontent.com/Comfy-Org/workflow_templates/main/templates/video_wan2_2_14B_animate.json",
]:
    name = os.path.basename(tpl)
    try:
        urllib.request.urlretrieve(tpl, f"/content/{name}")
        print(f"Fetched template: /content/{name}", flush=True)
    except Exception as ex:
        print(f"Template {name} not found: {ex}", flush=True)

# 6. ComfyUI サーバ起動＆ノード仕様ダンプ
subprocess.run("pkill -f 'ComfyUI/main.py' || true", shell=True)
time.sleep(1)
log_f = open(LOG, "w")
subprocess.Popen(
    [sys.executable, f"{COMFY}/main.py", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch"],
    cwd=COMFY, stdout=log_f, stderr=subprocess.STDOUT,
)
for _ in range(90):
    try:
        st = api("/system_stats")
        print("ComfyUI READY:", st["system"]["comfyui_version"], flush=True)
        break
    except Exception:
        time.sleep(2)
else:
    print(open(LOG).read()[-3000:], flush=True)
    raise SystemExit("ComfyUI failed to start")

for node in ["WanAnimate2ToVideo", "WanAnimateToVideo", "WanAnimate2Cache", "CLIPVisionEncode", "ModelSamplingSD3"]:
    try:
        info = api(f"/object_info/{node}")
        if node in info:
            print(f"=== NODE: {node} ===", flush=True)
            print(json.dumps(info[node]["input"], ensure_ascii=False, indent=2)[:2000], flush=True)
            print("OUTPUTS:", info[node].get("output_name"), info[node].get("output"), flush=True)
        else:
            print(f"NODE NOT FOUND: {node}", flush=True)
    except Exception as ex:
        print(f"NODE ERROR {node}: {ex}", flush=True)

# テンプレートのノード種別一覧も確認
for p in ["/content/video_wan_animate2.json", "/content/video_wan2_2_14B_animate.json"]:
    if os.path.exists(p):
        data = json.load(open(p))
        types = sorted({n.get("type") for n in data.get("nodes", []) if isinstance(n, dict)})
        print(f"=== TEMPLATE {os.path.basename(p)} nodes ({len(types)}) ===", types, flush=True)
        # subgraphs があれば中身も確認
        sgs = data.get("definitions", {}).get("subgraphs", [])
        for sg in sgs:
            sg_types = sorted({n.get("type") for n in sg.get("nodes", []) if isinstance(n, dict)})
            print(f"  SUBGRAPH {sg.get('name')}:", sg_types, flush=True)

print("SETUP_WAN_ANIMATE2_DONE", flush=True)
