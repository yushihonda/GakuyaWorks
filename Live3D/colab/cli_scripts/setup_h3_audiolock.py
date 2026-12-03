"""ComfyUI + MiniMax-H3 R2V + Native Audio Latent Lock ノードをセットアップする。"""

import glob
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


# 1. 環境確認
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
    raise SystemExit(f"VRAM または RAM 不足です: GPU={gpu_out}, RAM={ram:.1f}GB")
if free < 55:
    raise SystemExit(f"空きディスク不足: {free:.1f} GB")

# 2. ComfyUI インストール
os.chdir("/content")
if not os.path.isdir(COMFY):
    sh(f"git clone -q --depth 1 https://github.com/Comfy-Org/ComfyUI.git {COMFY}")
sh(f"{sys.executable} -m pip install -q -r {COMFY}/requirements.txt")
commit = subprocess.run(f"git -C {COMFY} log -1 --format=%h_%cs", shell=True, capture_output=True, text=True).stdout.strip()
import torch
print(f"ComfyUI: {commit} / PyTorch: {torch.__version__} / CUDA: {torch.version.cuda}", flush=True)

# 3. nodes_minimax.py の AV latent 構造を確認出力
for cand in glob.glob(f"{COMFY}/**/nodes_minimax*.py", recursive=True):
    print(f"=== FOUND {cand} ===", flush=True)
    txt = open(cand, encoding="utf-8", errors="replace").read()
    for kw in ("NestedTensor", "noise_mask", "audio_vae", "MiniMaxH3ReferenceToVideo", "def execute"):
        idx = txt.find(kw)
        if idx != -1:
            print(f"--- snippet ({kw}) ---\n" + txt[max(0, idx - 100):idx + 700], flush=True)

# 4. Native Audio Latent Lock カスタムノード配置（外部パッケージ不要・ComfyUI標準APIのみ）
node_dir = f"{COMFY}/custom_nodes/live3d_h3_audiolock"
os.makedirs(node_dir, exist_ok=True)
node_code = r'''
import os
import wave
import struct
import torch
import torch.nn.functional as F
import comfy.nested_tensor as nested_tensor


def _load_wav_tensor(path: str):
    """WAVファイルを [1, C, T] float32 (-1..1) と sample_rate で読み込む（torchaudio非依存フォールバック付き）。"""
    try:
        import torchaudio
        wav, sr = torchaudio.load(path)
        return wav.unsqueeze(0).float(), int(sr)
    except Exception:
        pass
    with wave.open(path, "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        sw = wf.getsampwidth()
        n = wf.getnframes()
        raw = wf.readframes(n)
    if sw == 2:
        data = torch.frombuffer(bytearray(raw), dtype=torch.int16).float() / 32768.0
    else:
        raise RuntimeError(f"Unsupported wav sample width: {sw}")
    data = data.view(-1, ch).t().unsqueeze(0)  # [1, C, T]
    return data, int(sr)


def _resample_audio(waveform: torch.Tensor, orig_sr: int, target_sr: int) -> torch.Tensor:
    if orig_sr == target_sr:
        return waveform
    try:
        import torchaudio
        return torchaudio.functional.resample(waveform, orig_sr, target_sr)
    except Exception:
        new_len = int(round(waveform.shape[-1] * target_sr / orig_sr))
        return F.interpolate(waveform, size=new_len, mode="linear", align_corners=False)


class MiniMaxH3AudioLatentLock:
    """MiniMax-H3 の nested AV latent の音声側へ実音源を encode して埋め込み、noise_mask=0 でロックする。"""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "av_latent": ("LATENT",),
                "audio_vae": ("VAE",),
                "audio_path": ("STRING", {"default": "/content/slice_01.wav"}),
                "lock_strength": ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.05}),
            }
        }

    RETURN_TYPES = ("LATENT",)
    RETURN_NAMES = ("av_latent",)
    FUNCTION = "lock"
    CATEGORY = "Live3D/MiniMaxH3"

    def lock(self, av_latent, audio_vae, audio_path, lock_strength=1.0):
        samples = av_latent["samples"]
        if not isinstance(samples, nested_tensor.NestedTensor):
            raise RuntimeError(f"Expected NestedTensor in av_latent['samples'], got {type(samples)}")
        tensors = list(samples.unbind())
        if len(tensors) != 2:
            raise RuntimeError(f"Expected 2 tensors (video, audio) in NestedTensor, got {len(tensors)}")
        vid_lat, aud_lat = tensors[0], tensors[1]
        print(f"[AudioLock] Original vid_lat={tuple(vid_lat.shape)} {vid_lat.dtype}, aud_lat={tuple(aud_lat.shape)} {aud_lat.dtype}", flush=True)

        wav, sr = _load_wav_tensor(audio_path)
        if wav.shape[1] == 1:
            wav = wav.repeat(1, 2, 1)
        elif wav.shape[1] > 2:
            wav = wav[:, :2, :]
        target_sr = int(getattr(audio_vae, "audio_sample_rate", 32000))
        print(f"[AudioLock] Loaded {audio_path}: shape={tuple(wav.shape)} sr={sr} -> target_sr={target_sr}", flush=True)
        if sr != target_sr:
            try:
                import comfy.audio
                wav = comfy.audio.resample(wav, sr, target_sr)
            except Exception:
                wav = _resample_audio(wav, sr, target_sr)

        # 公式 nodes_minimax_h3._encode_ref_audio と完全同一: [1, C, L] -> movedim(1, -1) ([1, L, C]) -> [1, 32, 2, T]
        enc = audio_vae.encode(wav[:1].movedim(1, -1))
        print(f"[AudioLock] Encoded via audio_vae.encode(movedim(1,-1)) -> {tuple(enc.shape)} {enc.dtype}", flush=True)

        enc = enc.to(device=aud_lat.device, dtype=aud_lat.dtype)
        # 長さ軸を aud_lat に厳密一致させる（末尾パディングまたはトリム）
        if enc.ndim != aud_lat.ndim:
            raise RuntimeError(f"Encoded audio ndim mismatch: enc={tuple(enc.shape)} vs aud_lat={tuple(aud_lat.shape)}")
        for dim in range(enc.ndim):
            if enc.shape[dim] != aud_lat.shape[dim]:
                diff = aud_lat.shape[dim] - enc.shape[dim]
                if diff > 0:
                    pad_shape = list(enc.shape)
                    pad_shape[dim] = diff
                    pad = torch.zeros(pad_shape, dtype=enc.dtype, device=enc.device)
                    enc = torch.cat([enc, pad], dim=dim)
                else:
                    enc = enc.narrow(dim, 0, aud_lat.shape[dim])
        print(f"[AudioLock] Aligned enc={tuple(enc.shape)} to aud_lat={tuple(aud_lat.shape)}", flush=True)

        # MiniMaxH3.scale_latent_inpaint / _denoise_mask_values 用に完全同形状の NestedTensor noise_mask を生成
        vid_mask = torch.ones_like(vid_lat)
        aud_mask = torch.full_like(aud_lat, float(1.0 - lock_strength))
        out = av_latent.copy()
        out["samples"] = nested_tensor.NestedTensor((vid_lat, enc))
        out["noise_mask"] = nested_tensor.NestedTensor((vid_mask, aud_mask))
        print(f"[AudioLock] Packed locked AV latent! vid_mask={tuple(vid_mask.shape)} aud_mask={tuple(aud_mask.shape)} val={1.0 - lock_strength}", flush=True)
        return (out,)


class LoadVideoFramesLive3D:
    """MP4動画の全フレームを ComfyUI の IMAGE バッチ [N, H, W, 3] (float32 0..1) として読み込む（外部ノード不要）。"""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "video_path": ("STRING", {"default": "/content/ref_solo_c1.mp4"}),
                "max_frames": ("INT", {"default": 141, "min": 5, "max": 360}),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("images",)
    FUNCTION = "load"
    CATEGORY = "Live3D/MiniMaxH3"

    def load(self, video_path, max_frames=141):
        import json as _json
        import subprocess as _sp
        probe = _sp.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "json", video_path],
            capture_output=True, text=True, check=True,
        )
        st = _json.loads(probe.stdout)["streams"][0]
        w, h = int(st["width"]), int(st["height"])
        raw = _sp.run(
            ["ffmpeg", "-v", "error", "-i", video_path, "-vframes", str(max_frames),
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            capture_output=True, check=True,
        ).stdout
        frame_bytes = w * h * 3
        n = len(raw) // frame_bytes
        arr = torch.frombuffer(bytearray(raw[: n * frame_bytes]), dtype=torch.uint8).clone()
        imgs = arr.view(n, h, w, 3).float() / 255.0
        print(f"[LoadVideoFramesLive3D] Loaded {video_path}: {tuple(imgs.shape)}", flush=True)
        return (imgs,)


NODE_CLASS_MAPPINGS = {
    "MiniMaxH3AudioLatentLock": MiniMaxH3AudioLatentLock,
    "LoadVideoFramesLive3D": LoadVideoFramesLive3D,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "MiniMaxH3AudioLatentLock": "MiniMax H3 Audio Latent Lock (Live3D)",
    "LoadVideoFramesLive3D": "Load Video Frames (Live3D)",
}
'''
with open(f"{node_dir}/__init__.py", "w", encoding="utf-8") as fh:
    fh.write(node_code)
print("Installed custom node: live3d_h3_audiolock", flush=True)

# 5. R2V に必要なモデル一式を Xet 高速転送で取得（約 43GB）
os.environ["HF_XET_HIGH_PERFORMANCE"] = "1"
os.environ["HF_XET_NUM_CONCURRENT_RANGE_GETS"] = "24"
from huggingface_hub import hf_hub_download

repo = "Comfy-Org/MiniMax-H3"
files = [
    "diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors",
    "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
    "vae/minimax_h3_video_vae_fp16.safetensors",
    "vae/minimax_h3_audio_vae_fp32.safetensors",
]
t0 = time.time()
for name in files:
    ts = time.time()
    p = hf_hub_download(repo_id=repo, filename=name, local_dir=f"{COMFY}/models")
    print(f"  {os.path.getsize(p) / 2**30:6.2f} GB  {time.time() - ts:5.1f}s  {name}", flush=True)
print(f"Models total: {(time.time() - t0) / 60:.1f} min", flush=True)

# 6. ComfyUI 起動
os.makedirs(f"{COMFY}/input", exist_ok=True)
os.makedirs(f"{COMFY}/output", exist_ok=True)
running = False
try:
    stats = api("/system_stats")
    running = True
except Exception:
    pass

if not running:
    os.chdir(COMFY)
    log_fh = open(LOG, "w")
    proc = subprocess.Popen(
        [sys.executable, "main.py", "--listen", "127.0.0.1", "--port", "8188",
         "--input-directory", f"{COMFY}/input", "--output-directory", f"{COMFY}/output"],
        stdout=log_fh, stderr=subprocess.STDOUT,
    )
    for _ in range(180):
        time.sleep(2)
        if proc.poll() is not None:
            print(open(LOG, errors="replace").read()[-2000:])
            raise SystemExit("ComfyUI 起動失敗")
        try:
            stats = api("/system_stats")
            break
        except Exception:
            continue
    else:
        raise SystemExit("ComfyUI 起動タイムアウト")

print("ComfyUI ready:", stats["system"].get("comfyui_version"), flush=True)
info = api("/object_info/MiniMaxH3AudioLatentLock")
print("AudioLock node registered:", "MiniMaxH3AudioLatentLock" in info, flush=True)
print("SETUP_AUDIOLOCK_DONE", flush=True)
