"""YuE2 の Colab セル。make_audio_notebooks.py で書き出す。"""

HEADER = """# YuE2 on Google Colab（日本語の歌）

歌詞と曲調から、楽譜・歌声・伴奏をまとめて生成します。試聴で歌い回し、息継ぎ、歌詞の語尾、曲の終わり方を確認し、採用したテイクを 48 kHz ステレオ WAV で持ち帰ります。

1. Google AI Ultra の音声専用ランタイムを使い、プラン内の残ユニット、消費レート、GPU の空きを確認します。L4 を基本に、A100 または G4 も使えます。
2. ひらがなの歌詞を語ごとに区切り、`[Verse]` や `[Chorus]` で曲の構成を示します。曲調には雰囲気、声、楽器、サビでの変化を書きます。目標尺と BPM は目安として指定できます。使うテイクの実尺と拍を確認してください。
3. 同じ歌詞と曲調で複数テイクを試聴します。歌詞の読み、サビの力強さ、歌い終わりの余韻を比べます。
4. ダウンロードが終わったら停止セルを実行し、セッションの管理でこのランタイムの終了を確認します。

[YuE2 のモデル利用条件](https://github.com/multimodal-art-projection/YuE/blob/main/MODEL_LICENSE)には個人クリエイター向けの追加許諾があります。会社として商用利用する場合は権利者に確認してください。
"""

SETTINGS = '''SONG_ID = ""                    # 例: yugure
STYLE = (
    "Japanese vocals, warm acoustic J-pop at 96 BPM in 4/4, intimate clear female lead, "
    "fingerpicked acoustic guitar and soft piano in the verse, rounded bass and light "
    "live drums lifting the chorus, a memorable rising chorus melody, lightly layered "
    "harmony only in the last chorus phrase, centered lead vocal, tasteful room ambience, "
    "a short intro and a clean resolved ending after the final lyric. Aim for a 55-second mini song."
)
LYRICS = """[Verse]
かわべの みちを ひとり あるく
えきの あかりが みずに ゆれる
かえりみちに かぜが ふいて
きみと はなした ことを おもう

[Chorus]
ゆうやけの かわを こえて
きみの こえを さがしに いこう
かぜが そっと せなかを おす
あしたも ここで あおう"""
SEED = 20261128
TAKES = 3
MAX_SESSION_MINUTES = 30
'''

LIB = r'''import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

ROOT = Path("/content/live3d_yue2")
PYTHON = ROOT / "venv/bin/python"
WHEEL = (
    "https://github.com/multimodal-art-projection/YuE/releases/download/"
    "yue2-v0.1.6/yue2_infer-0.1.6-py3-none-any.whl"
)
RUNTIME_STARTED = globals().setdefault("RUNTIME_STARTED", time.monotonic())
RESULTS = []

def requests():
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", SONG_ID):
        raise ValueError("SONG_ID に半角英数、ハイフン、アンダースコアで曲の ID を入力してください。")
    if not STYLE.strip() or not LYRICS.strip():
        raise ValueError("STYLE と LYRICS を入力してください。")
    if type(TAKES) is not int or not 1 <= TAKES <= 5:
        raise ValueError("TAKES は 1〜5 にしてください。")
    if type(SEED) is not int or not 0 <= SEED <= 2**63 - TAKES:
        raise ValueError("各テイクの seed を 0 以上 2**63 未満にしてください。")
    if type(MAX_SESSION_MINUTES) is not int or MAX_SESSION_MINUTES <= 0:
        raise ValueError("MAX_SESSION_MINUTES は正の整数にしてください。")
    return [
        {"id": f"{SONG_ID}_{number:02d}", "style": STYLE.strip(),
         "lyrics": LYRICS.strip(), "seed": SEED + number - 1, "cot": "full"}
        for number in range(1, TAKES + 1)
    ]

def stop_runtime():
    from google.colab import runtime
    runtime.unassign()

def run(argv, **kwargs):
    remaining = MAX_SESSION_MINUTES * 60 - (time.monotonic() - RUNTIME_STARTED)
    if remaining <= 0:
        raise TimeoutError("音声ランタイムの作業時間の上限に達しました。")
    return subprocess.run(list(map(str, argv)), check=True, timeout=remaining, **kwargs)

def level_sample(source, target):
    measured = run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", source, "-af", "ebur128=peak=true", "-f", "null", "-"],
        text=True, capture_output=True,
    ).stderr.rsplit("Summary:", 1)[-1]
    loudness_match = re.search(r"I:\s*(-?(?:[\d.]+|inf)) LUFS", measured)
    peak_match = re.search(r"Peak:\s*(-?(?:[\d.]+|inf)) dBFS", measured)
    if not loudness_match or not peak_match:
        raise ValueError("テイクの音量を測定できませんでした。")
    loudness, peak = float(loudness_match[1]), float(peak_match[1])
    if not math.isfinite(peak) or loudness <= -70:
        raise ValueError("テイクの音量を測定できませんでした。")
    gain = round(min(-17.0 - loudness, -1.0 - peak), 2)
    run(["ffmpeg", "-v", "error", "-n", "-i", source, "-af", f"volume={gain}dB",
         "-ar", "48000", "-c:a", "pcm_s24le", target])
    return {"source_lufs": loudness, "source_true_peak_dbtp": peak, "gain_db": gain}

def select_take(items, number):
    if type(number) is not int or not 1 <= number <= len(items):
        raise ValueError("試聴して選んだテイク番号を入力してください。")
    item = items[number - 1]
    if any(item["truncated"].values()):
        raise ValueError("生成上限に達したテイクです。歌詞や曲調を調整して生成してください。")
    return item
'''

WORKER = '''import json
import sys
from pathlib import Path

import torch
from yue2 import YuE2Pipeline

batch = Path(sys.argv[1])
requests = json.loads((batch / "requests.json").read_text(encoding="utf-8"))
with YuE2Pipeline.from_pretrained(
    "m-a-p/YuE2-3B",
    revision="8f24312f187763b9854adeec87e437e2b03bbff1",
    vae="m-a-p/YuE2-Vae",
    vae_revision="152733a19ad43aa67e367f9b5503ef8075bb5126",
    device="cuda",
    quantization="none",
    offload_ar=torch.cuda.mem_get_info()[0] < 24 * 2**30,
) as pipe:
    for request in requests:
        out = batch / request["id"]
        out.mkdir()
        song = pipe(**request)
        song.save(out / "raw.wav")
        if song.abc:
            (out / "score.abc").write_text(song.abc, encoding="utf-8")
        metadata = {
            **request, "model": "m-a-p/YuE2-3B", "runtime": "yue2-infer 0.1.6",
            "quantization": "none", "sample_rate": song.sample_rate,
            "seconds": len(song.audio) / song.sample_rate,
            "truncated": song.truncated, "weights": song.weights, "timing": song.timing,
        }
        (out / "take.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{out.name}: {metadata['seconds']:.2f} 秒", flush=True)
'''

SETUP = '''requests()
try:
    gpu = run(
        ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
        text=True, capture_output=True,
    ).stdout.strip()
    if not any(name in gpu for name in ("L4", "A100", "PRO 6000")):
        raise RuntimeError(f"L4、A100、G4 のいずれかを選んでください。検出した GPU: {gpu}")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg が見つかりません。")
    ROOT.mkdir(parents=True, exist_ok=True)
    if not shutil.which("uv"):
        run([sys.executable, "-m", "pip", "install", "-q", "uv"])
    uv = shutil.which("uv")
    if not PYTHON.is_file():
        run([uv, "venv", "--python", sys.executable, "--system-site-packages", PYTHON.parent.parent])
    version = run(
        [PYTHON, "-c", "import torch; torch.ones(1, device='cuda'); print(torch.__version__)"],
        text=True, capture_output=True,
    ).stdout.strip()
    if not version.startswith("2.10."):
        run([uv, "pip", "install", "--python", PYTHON, "--index-url", "https://download.pytorch.org/whl/cu128",
             "torch==2.10.0", "torchvision==0.25.0", "torchaudio==2.10.0"])
    run([uv, "pip", "install", "--python", PYTHON, WHEEL])
except (Exception, KeyboardInterrupt):
    stop_runtime()
    raise
print(f"{gpu}: 準備完了")
'''

GENERATE = f"WORKER = {WORKER!r}\n" + '''from IPython.display import Audio, display

song_requests = requests()
RESULTS = []
batch = Path(tempfile.mkdtemp(prefix=f"{SONG_ID}-", dir=ROOT))
(batch / "requests.json").write_text(json.dumps(song_requests, ensure_ascii=False), encoding="utf-8")
worker = batch / "render_song.py"
worker.write_text(WORKER, encoding="utf-8")
try:
    run([PYTHON, "-u", worker, batch])
    for request in song_requests:
        out = batch / request["id"]
        item = json.loads((out / "take.json").read_text(encoding="utf-8"))
        sample = out / "listen.wav"
        try:
            item.update(level_sample(out / "raw.wav", sample))
        except ValueError as exc:
            print(f"{request['id']}：{exc}")
            continue
        number = len(RESULTS) + 1
        item["take"] = number
        RESULTS.append(item)
        note = "（生成上限に到達）" if any(item["truncated"].values()) else ""
        print(f"{number}. {item['seconds']:.2f} 秒 {note}")
        display(Audio(filename=str(sample), normalize=False))
    if not RESULTS:
        raise ValueError("試聴できるテイクがありませんでした。")
except (Exception, KeyboardInterrupt):
    stop_runtime()
    raise
'''

EXPORT = '''PICK = 0  # 試聴して選んだ番号を入力

chosen = select_take(RESULTS, PICK)
out = batch / chosen["id"]
archive = batch / f"{chosen['id']}-yue2.zip"
name = f"audio/songs/{chosen['id']}.wav"
with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as pack:
    pack.write(out / "listen.wav", name)
    pack.writestr(name + ".json", json.dumps(chosen, ensure_ascii=False, indent=2))
    if (out / "score.abc").is_file():
        pack.write(out / "score.abc", f"audio/songs/{chosen['id']}.abc")

from google.colab import files
files.download(str(archive))
'''

CELLS = [
    ("md", HEADER),
    ("md", "## 0. 曲を設定\n\n`SONG_ID`、`STYLE`、`LYRICS` を設定します。"),
    ("code", SETTINGS + "\n" + LIB),
    ("md", "## 1. セットアップ"),
    ("code", SETUP),
    ("md", "## 2. テイクを生成して試聴\n\n音量差が比較に影響しないようにゲインを揃えます。"),
    ("code", GENERATE),
    ("md", '## 3. 採用テイクをダウンロード\n\n`PICK` に番号を入力します。ZIP を案件フォルダに展開し、`[audio]` の `bgm` に WAV を指定します。出所は隣の JSON を元に `assets.toml` に記録します。'),
    ("code", EXPORT),
    ("md", "## 4. 停止\n\n転送が終わったら実行します。"),
    ("code", "stop_runtime()"),
]


def check() -> None:
    """モデルを起動せず、テイクの設定と選択を検査する。"""
    compile(WORKER, "render_song.py", "exec")
    ns: dict = {}
    exec(SETTINGS + "\n" + LIB, ns)
    ns.update(SONG_ID="song-test")
    req = ns["requests"]()
    assert [item["seed"] for item in req] == [20261128, 20261129, 20261130]
    assert len({item["id"] for item in req}) == 3
    assert len({item["lyrics"] for item in req}) == 1
    items = [{"truncated": {"abc": False}}, {"truncated": {"semantic": True}}]
    assert ns["select_take"](items, 1) is items[0]
    for invalid in (0, 2, 3):
        try:
            ns["select_take"](items, invalid)
        except ValueError:
            pass
        else:
            raise AssertionError(f"採用できないテイクを拒否する: {invalid}")
