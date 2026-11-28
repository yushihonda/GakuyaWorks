"""Irodori-TTS の Colab セル。make_audio_notebooks.py で書き出す。"""

HEADER = """# Irodori-TTS on Colab（日本語セリフ・ナレーション）

説明文から声を試作し、選んだ声を参照にして、台詞ごとに複数テイクを作ります。選んだテイクを 48 kHz WAV として Live3D へ持ち帰れます。

1. Google AI Ultra のアカウントで、Colab の「リソース」からプラン内の残ユニット、消費レート、GPU の空きを確認します。追加購入、従量課金、外部音声生成 API は使いません。複数テイクをまとめて作る場合は G4 または A100 を推奨します。L4 で `large` を試す場合は `TAKES = 1` から始めます。
2. 音声用の新規ランタイムで開き、設定セルに案件名と台詞を入力します。モデル、コーデック、依存関係はそのランタイム内に取得します。
3. 声を試聴して採用する参照を決め、各行を生成します。漢字の読み、間、息づかい、声の一貫性、ショット尺を聴いて採用テイクを選びます。
4. ZIP のダウンロード完了後、停止セルを実行します。中断時も、このノートブックのランタイムを接続解除して削除してください。

同じ原稿で `large`（声の設計・演技）と `small`（難読語・読みの比較）を試せます。両方とも非量子化モデル、モデルとコーデックは FP32、40 ステップです。

参照は自作の合成声や利用権限のある音声を使います。利用条件は [v4-Large のモデルカード](https://huggingface.co/Aratako/Irodori-TTS-v4-Large) または [v4.1-Small のモデルカード](https://huggingface.co/Aratako/Irodori-TTS-v4.1-Small) を確認してください。
"""

SETTINGS = '''RUN_ID = ""             # 案件名。例: tamagawa_voice
MODEL = "large"          # large / small
VOICE = "落ち着いた日本人女性。温かく聞き取りやすい声で、目の前の人に自然に話す。"
VOICE_TEXT = "川の向こうまで、夕焼けが広がっている。ここでなら、少しだけ素直に話せそうな気がする。"
TAKES = 3
SEED = 20261128
MAX_SESSION_MINUTES = 180
LINES = [
    # {"id": "scene01", "text": "明日は、午後五時半に多摩川で会おう。", "direction": "明るく、最後は相手を誘うように。", "max_seconds": 5.0},
    # {"id": "scene02", "text": "ねえ、ほんとうに来てくれたんだ。", "direction": "小さな驚きが、自然な喜びに変わる。"},
]
READY = False
'''

LIB = '''import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

UPSTREAM = "https://github.com/Aratako/Irodori-TTS.git"
REVISION = "f01c08cd40c0afa62a862439a5de12f6dcf62054"
MODELS = {
    "large": ("Aratako/Irodori-TTS-v4-Large", "Gemma Terms of Use", 20, 35),
    "small": ("Aratako/Irodori-TTS-v4.1-Small", "MIT", 12, 20),
}
CODEC = "Aratako/Semantic-DACVAE-Japanese-32dim"
STEPS = 40
RUNTIME_STARTED = globals().setdefault("RUNTIME_STARTED", time.monotonic())

def safe_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", value):
        raise ValueError(f"ID は半角英数、ハイフン、アンダースコアで入力してください: {value!r}")
    return value

def validate():
    safe_id(RUN_ID)
    if MODEL not in MODELS or type(TAKES) is not int or TAKES < 1:
        raise ValueError("MODEL は large か small、TAKES は正の整数にしてください。")
    if type(SEED) is not int or not 0 <= SEED < 2**63 - len(LINES):
        raise ValueError("SEED は 0 以上 2**63 未満で指定してください。")
    if type(MAX_SESSION_MINUTES) is not int or MAX_SESSION_MINUTES <= 0:
        raise ValueError("MAX_SESSION_MINUTES は正の整数にしてください。")
    if not VOICE.strip() or not VOICE_TEXT.strip() or not LINES:
        raise ValueError("VOICE、VOICE_TEXT、LINES を入力してください。")
    ids = set()
    for line in LINES:
        name = safe_id(line["id"]).casefold()
        if name in ids or not line["text"].strip():
            raise ValueError(f"ID の重複または空の台詞: {line['id']}")
        ids.add(name)
        limit = line.get("max_seconds")
        if limit is not None and (type(limit) not in (float, int) or not math.isfinite(limit) or limit <= 0):
            raise ValueError(f"{line['id']} の max_seconds は正の秒数にしてください。")

def stop_runtime():
    from google.colab import runtime
    print("このノートブックのランタイムを接続解除して削除します。", flush=True)
    runtime.unassign()

def run_checked(argv, *, cwd=None):
    remaining = MAX_SESSION_MINUTES * 60 - (time.monotonic() - RUNTIME_STARTED)
    try:
        if remaining <= 0:
            raise TimeoutError("作業時間の上限に達しました。")
        subprocess.run(argv, cwd=cwd, check=True, timeout=remaining)
    except (Exception, KeyboardInterrupt):
        stop_runtime()
        raise

def infer_args(model, text, caption, refs, take_count, seed, dest):
    args = [
        "--hf-checkpoint", MODELS[model][0], "--codec-repo", CODEC,
        "--text", text, "--caption", caption,
        "--model-device", "cuda", "--codec-device", "cuda",
        "--model-precision", "fp32", "--codec-precision", "fp32",
        "--num-steps", str(STEPS), "--num-candidates", str(take_count),
        "--decode-mode", "sequential", "--seed", str(seed),
        "--output-wav", str(dest),
    ]
    return args + (["--ref-wavs", *map(str, refs)] if refs else ["--no-ref"])

def candidate_paths(dest, take_count):
    if take_count == 1:
        return [dest]
    return [dest.with_name(f"{dest.stem}_{number:03d}{dest.suffix}") for number in range(1, take_count + 1)]

def wav_info(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=codec_name,sample_rate,channels:format=format_name,duration", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    data = json.loads(result.stdout)
    stream, fmt = data["streams"][0], data["format"]
    duration = float(fmt["duration"])
    if fmt["format_name"] != "wav" or not stream["codec_name"].startswith("pcm_") or not math.isfinite(duration) or duration <= 0:
        raise ValueError(f"正の尺を持つ PCM WAV が必要です: {path}")
    return {"seconds": duration, "sample_rate": int(stream["sample_rate"]), "channels": stream["channels"]}

def audition(items):
    from IPython.display import Audio, display
    for number, (path, info) in enumerate(items, 1):
        limit = info["max_seconds"]
        exceeds = "（尺超過）" if limit is not None and info["seconds"] > limit else ""
        print(f"{number}: {path.name} / {info['seconds']:.2f} 秒{exceeds}")
        display(Audio(filename=str(path)))

def render(dest, text, caption, refs, seed, limit=None):
    args = infer_args(MODEL, text, caption, refs, TAKES, seed, dest)
    run_checked([*UV, "run", "--no-sync", "python", "infer.py", *args], cwd=REPO)
    reference_info = [{"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()} for path in refs]
    items = []
    for number, path in enumerate(candidate_paths(dest, TAKES), 1):
        info = wav_info(path)
        if info["sample_rate"] != 48000:
            raise ValueError(f"48 kHz WAV を想定しています: {path}")
        info.update(
            model=MODELS[MODEL][0], license=MODELS[MODEL][1], codec=CODEC, upstream_revision=REVISION,
            text=text, caption=caption, seed=seed, take=number, takes=TAKES, steps=STEPS,
            precision="fp32", references=reference_info, max_seconds=limit,
        )
        items.append((path, info))
    return items

def selected(items, number):
    if type(number) is not int or not 1 <= number <= len(items):
        raise ValueError(f"採用テイクを 1〜{len(items)} の番号で選んでください。")
    path, info = items[number - 1]
    limit = info["max_seconds"]
    if limit is not None and info["seconds"] > limit:
        raise ValueError(f"{path.name} は尺 {limit} 秒を超過しています。台詞を調整して再生成してください。")
    return path, info
'''

SETUP = '''READY = False
validate()
ROOT = Path("/content/live3d_irodori")
REPO = ROOT / "Irodori-TTS"
OUTPUT = ROOT / "takes" / RUN_ID / MODEL
_, _, min_vram, min_disk = MODELS[MODEL]

try:
    gpu = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
        capture_output=True, text=True, check=True,
    ).stdout.splitlines()
    if not gpu or int(gpu[0]) < min_vram * 1024:
        raise RuntimeError(f"{MODEL} の FP32 設定には空き VRAM {min_vram} GiB を確保してください。")
    if not REPO.exists() and shutil.disk_usage("/content").free < min_disk * 2**30:
        raise RuntimeError(f"空きディスクが {min_disk} GiB 未満です。")
    if not shutil.which("ffprobe"):
        raise RuntimeError("ffprobe が見つかりません。")
except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError):
    stop_runtime()
    raise

ROOT.mkdir(parents=True, exist_ok=True)
uv = shutil.which("uv")
UV = [uv] if uv else [sys.executable, "-m", "uv"]
if not uv:
    run_checked([sys.executable, "-m", "pip", "install", "uv"])
if not (REPO / ".git").is_dir():
    run_checked(["git", "init", "-q", str(REPO)])
    run_checked(["git", "-C", str(REPO), "fetch", "--depth", "1", UPSTREAM, REVISION])
    run_checked(["git", "-C", str(REPO), "checkout", "--detach", "FETCH_HEAD"])
run_checked(["git", "-C", str(REPO), "diff", "--exit-code", REVISION, "--"])
run_checked([*UV, "sync", "--locked", "--extra", "cu128"], cwd=REPO)
OUTPUT.mkdir(parents=True, exist_ok=True)
VOICE_TAKES = []
LINE_TAKES = {}
APPROVED_DESIGN = None
READY = True
'''

DESIGN = '''if not READY:
    raise RuntimeError("先にセットアップを完了してください。")

voice_batch = Path(tempfile.mkdtemp(prefix="voice-", dir=OUTPUT))
VOICE_TAKES = render(voice_batch / "reference.wav", VOICE_TEXT, VOICE, [], SEED)
audition(VOICE_TAKES)
'''

LINES = '''VOICE_TAKE = 0          # 試聴した声の採用番号。例: 2
REFERENCE_WAVS = []     # 既存の参照を使う場合に WAV のパスを指定。同じ話者のものを選ぶ。

if not READY:
    raise RuntimeError("先にセットアップを完了してください。")
LINE_TAKES = {}
APPROVED_DESIGN = None if REFERENCE_WAVS else selected(VOICE_TAKES, VOICE_TAKE)
refs = [Path(path) for path in REFERENCE_WAVS] if REFERENCE_WAVS else [APPROVED_DESIGN[0]]
if sum(wav_info(path)["seconds"] for path in refs) > 120:
    raise ValueError("参照の合計尺を 120 秒以内に調整してください。")

line_batch = Path(tempfile.mkdtemp(prefix="lines-", dir=OUTPUT))
for index, line in enumerate(LINES, 1):
    line_id = safe_id(line["id"])
    direction = line.get("direction", "").strip()
    caption = f"{VOICE} {direction}".strip()
    items = render(line_batch / f"{line_id}.wav", line["text"].strip(), caption, refs, SEED + index, line.get("max_seconds"))
    LINE_TAKES[line_id] = items
    print(line_id, line["text"])
    audition(items)
'''

EXPORT = '''PICKS = {
    # "scene01": 2,
    # "scene02": 1,
}

if not READY or not LINE_TAKES or not PICKS or not PICKS.keys() <= LINE_TAKES.keys():
    raise ValueError("採用する台詞 ID とテイク番号を PICKS に入力してください。")

chosen = {name: selected(LINE_TAKES[name], number) for name, number in PICKS.items()}
export_dir = Path(tempfile.mkdtemp(prefix="export-", dir=OUTPUT))
archive = export_dir / f"{RUN_ID}-{MODEL}-narration.zip"
with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as pack:
    for name, (path, info) in chosen.items():
        path_in_zip = f"audio/narration/{name}.wav"
        pack.write(path, path_in_zip)
        pack.writestr(path_in_zip + ".json", json.dumps(info, ensure_ascii=False, indent=2))
    if APPROVED_DESIGN is not None:
        ref_path, ref_info = APPROVED_DESIGN
        path_in_zip = "voice_refs/" + ref_path.name
        pack.write(ref_path, path_in_zip)
        pack.writestr(path_in_zip + ".json", json.dumps(ref_info, ensure_ascii=False, indent=2))

print(archive)
from google.colab import files
files.download(str(archive))
'''

CELLS = [
    ("md", HEADER),
    ("md", "## 0. 原稿と声の設定\n\n1 行を 1 ショットの短い台詞にし、尺が決まっていれば `max_seconds` を指定します。読み違えやすい固有名詞・数字は、必要に応じてかなに直します。"),
    ("code", SETTINGS + "\n" + LIB),
    ("md", "## 1. セットアップ\n\nプラン内の残ユニットと GPU を確認してから、このセルを実行します。Irodori の公式コードとロックファイルを使用します。"),
    ("code", SETUP),
    ("md", "## 2. 声の試聴\n\n声の輪郭、アクセント、話す速さが企画に合うテイクを選びます。既存の参照 WAV がある場合は、このセルをスキップできます。"),
    ("code", DESIGN),
    ("md", "## 3. 台詞のテイク作成\n\n`VOICE_TAKE` に採用した声の番号を入れます。手元の権限のある WAV を使う場合は `REFERENCE_WAVS` にファイルのパスを指定します。"),
    ("code", LINES),
    ("md", "## 4. 採用テイクのダウンロード\n\n`PICKS` に ID とテイク番号を書きます。ZIP の `audio/narration/` を案件フォルダにコピーし、`narration_src = \"audio/narration/<id>.wav\"` をショットに指定します。隣の JSON を元に `assets.toml` に出所を記録します。合成した参照は `voice_refs/` に入るので、次回は `REFERENCE_WAVS` で同じ声を使えます。"),
    ("code", EXPORT),
    ("md", "## 5. 停止\n\n転送完了後にこのセルを実行し、セッションの管理でこのランタイムの終了を確認してタブを閉じます。"),
    ("code", "stop_runtime()"),
]


def check() -> None:
    """GPU やネットワークを使わず、公式 CLI に渡す引数と選択を検査する。"""
    ns: dict = {}
    exec(SETTINGS + "\n" + LIB, ns)
    ns.update(RUN_ID="test", LINES=[{"id": "scene01", "text": "テストです。"}])
    ns["validate"]()
    dest = ns["Path"]("scene01.wav")
    design = ns["infer_args"]("large", "テストです。", "自然な声", [], 3, 42, dest)
    assert design[-1] == "--no-ref"
    assert design[1] == "Aratako/Irodori-TTS-v4-Large"
    refs = [ns["Path"]("voice 1.wav"), ns["Path"]("voice2.wav")]
    production = ns["infer_args"]("small", "テストです。", "自然な声", refs, 1, 42, dest)
    assert production[-3:] == ["--ref-wavs", "voice 1.wav", "voice2.wav"]
    assert production[1] == "Aratako/Irodori-TTS-v4.1-Small"
    candidates = ns["candidate_paths"](dest, 3)
    assert [item.name for item in candidates] == ["scene01_001.wav", "scene01_002.wav", "scene01_003.wav"]
    assert ns["candidate_paths"](dest, 1) == [dest]
    records = [(dest, {"seconds": 4.0, "max_seconds": 5.0}), (dest, {"seconds": 6.0, "max_seconds": 5.0})]
    assert ns["selected"](records, 1) == records[0]
    for invalid in (0, 2, 3):
        try:
            ns["selected"](records, invalid)
        except ValueError:
            continue
        raise AssertionError(f"無効なテイクを選択できました: {invalid}")
