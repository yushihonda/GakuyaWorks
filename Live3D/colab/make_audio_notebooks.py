"""Colab で話し声と歌を作るノートブックを書き出す。

  python3 colab/make_audio_notebooks.py           # 音声ノートを書き出す
  python3 colab/make_audio_notebooks.py --check   # セルの構文と、音声グラフの組み立てを検査する

ノートブックを直接編集せず、このファイルを直してから書き出す。

話し声: Irodori-TTS または Fish Audio Drama 3 の日本語版を動かす。
歌:     YuE2 または MiniMax Music 3 を動かす。
"""

import ast
import json
import sys
from pathlib import Path

if __package__:
    from . import irodori_cells, yue2_cells
else:
    import irodori_cells
    import yue2_cells

IRODORI_OUT = Path(__file__).with_name("voice_irodori.ipynb")
VOICE_OUT = Path(__file__).with_name("voice_drama3.ipynb")
MUSIC_OUT = Path(__file__).with_name("music_minimax3.ipynb")
YUE2_OUT = Path(__file__).with_name("music_yue2.ipynb")

VOICE_HEADER = """# Drama 3 日本語版 on Google Colab（話し声）

Fish Audio Drama 3 の日本語版で、説明文から声を1本作り、その声でナレーションを読む。できた wav は Google ドライブに残し、Live3D のショットでは `narration_src` に書く（macOS の `say` は使わない）。

日本語の歌は `music_yue2.ipynb`、MiniMax Music 3 の試聴比較は `music_minimax3.ipynb` を使う。

## 始める前に

1. 右上のアカウントが、使いたい Google アカウントになっているか確かめる。
2. 「ランタイム → ランタイムのタイプを変更」で **G4（RTX PRO 6000・96GB）** を選ぶ。空いていなければ **A100**（80GB なら重みを GPU に置く。40GB はメモリ側に置く）。T4 / L4 では止める。
3. 右上の「リソース」を開き、**ユニットの残数**と**1時間あたりの消費**を控える。H100 は使わない。
4. セル 0 の `VOICE` / `REF_LINE` / `LINES` を書いてから、上から実行する。`LINES` が空のままなら音声は作らない。
5. ドライブへの接続を許可する。wav は `Colab Notebooks/Live3D_work/projects/<PROJECT_PATH>/audio/narration/`（`PROJECT_PATH` が空のときは `test/audio/narration/`）に入る。

## 費用を増やさないために

- 使うのは、加入しているプランに付いてくるコンピューティング ユニットだけ。**ユニットの購入や上位プランへの変更の画面が出ても、押さなければ追加の請求は発生しない。**
- 最後のセルが見張り役になり、何も生成していない時間が続くとランタイムを接続解除して削除する。準備に失敗したときも止める。
- 手で止めるときは「ランタイム → ランタイムを接続解除して削除」のあと、「セッションの管理」で 0 件を確認し、タブを閉じる。

## 声の作り方

1. `VOICE`（例: 若い日本人男性。明るく、息が近く、客席に話しかける）で参照の一文を読む。
2. その wav を同じ話者の参照にして、`LINES` の各文を同じ声で読む。
3. 気に入った参照を残すときは、次の実行で `REDESIGN = False` にする。

承認済みの声を使う場合は、`VOICE_PROFILE` に `voice.toml` のパスを指定し、参照WAVを同じフォルダに置く。`LINES` の `direction` で、強調する言葉、間、語尾を指定できる。

他人の声を同意なくクローンしない。ここでの参照は、説明文から作った合成音声だけにする。

## ライセンス（Fish Audio Community License 1.0）

研究・非商用と、年間売上 50 万米ドル未満の商用利用ができる。音声合成を他人向けのサービスとして出すには別契約が要る。生成音を別の音声モデルの学習に使わない。仕事で使う前に、モデルカードの原文を確かめる。
"""

MUSIC_HEADER = """# MiniMax Music 3 on Google Colab（歌）

MiniMax Music 3 で、歌詞と曲の説明から歌を作る。できた wav は Google ドライブに残し、Live3D では `[audio] bgm` に書く。映像に焼き付いた H3 の音を使わないショットは `keep_audio = false` にする。口の形は映像のまま残る。

話し声は `voice_drama3.ipynb`（G4、Drama 3）。このノートは歌専用。

## 始める前に

1. 「ランタイム → ランタイムのタイプを変更」で **A100** を選ぶ（G4 でも動く）。T4 / L4 では止める。H100 は使わない。
2. 右上の「リソース」でユニットの残数を控える。
3. 生成セルの `SONGS` に歌詞と説明を書いてから、そのセルを実行する。リストが空のときは何も生成しない。
4. 聞き終わったら最後のセルを実行し、ランタイムを止める。

## ライセンス（MiniMax Music 3 Community）

公開するときは MiniMax-Music3 で作ったことを書く。年間売上が大きい場合は事前の許可が要る、とモデルカードにある。仕事で使う前に原文を確かめる。
"""

GUARD = '''# ==== 設定（ここだけ書き換える）====
USE_DRIVE = True
DRIVE_DIR = "Colab Notebooks/Live3D_work"
PROJECT_PATH = ""           # 例: "live/mori-yokohama-arena"（空なら test/ に入る）
IDLE_MINUTES = 20
MAX_HOURS = 3
AUTO_STOP = True
ALLOWED_GPUS = __ALLOWED__
MIN_FREE_GB = __MIN_FREE__

import glob, json, os, shutil, subprocess, sys, time, traceback, urllib.error, urllib.request

STARTED = time.time()

def stop_runtime(reason):
    """ランタイムを接続解除して削除する。セルの出力は画面に残る。"""
    print(f"\\n[停止] {reason}（起動から {(time.time() - STARTED) / 60:.0f} 分）")
    if not AUTO_STOP:
        print("AUTO_STOP = False のため、ランタイムは動いたままです。手で「ランタイムを接続解除して削除」を選んでください。")
        return
    print("15 秒後にランタイムを接続解除して削除します。終了後は「ランタイム → セッションの管理」で 0 件を確認し、タブを閉じてください。")
    time.sleep(15)
    from google.colab import runtime
    runtime.unassign()

def guarded(step):
    def run(fn):
        try:
            fn()
        except BaseException as exc:
            traceback.print_exc()
            stop_runtime(f"「{step}」で失敗しました: {exc}")
            raise SystemExit(f"{step} で停止")
    return run

@guarded("環境の確認")
def _():
    try:
        gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
    except FileNotFoundError:
        gpu = ""
    import psutil
    ram = psutil.virtual_memory().total / 2**30
    free = shutil.disk_usage("/content").free / 2**30
    print(f"GPU: {gpu or 'なし'} / メモリ: {ram:.0f} GB / ディスクの空き: {free:.0f} GB")
    if not gpu:
        raise RuntimeError("GPU がありません。ランタイムのタイプを変えてください。")
    if not any(name in gpu for name in ALLOWED_GPUS):
        raise RuntimeError(f"この GPU は対象外です（対象: {ALLOWED_GPUS}）。H100 は音声には使いません。")
    if free < MIN_FREE_GB:
        raise RuntimeError(f"ディスクの空きが {MIN_FREE_GB}GB 未満です。")
    if ram < 40:
        print("注意: メモリが 40GB 未満です。モデルが載らないときはハイメモリのランタイムにしてください。")
    print("OK")
'''

SPEECH_LIB = '''
MODEL_REPO = "norrskain/Drama-3-Japanese-ComfyUI"
MODEL_REVISION = "675f34a7292486d0a53d28413c7fa49423edd0ba"
MODEL_FILE = "drama3_ja_fp8experts_bf16.safetensors"
CODEC_FILE = "drama3_codec.safetensors"
ASR_FILE = "qwen3_asr_1.7b_bf16.safetensors"

def experts_mode(vram_gb):
    """96GB 級は重みを GPU に置く。40GB 級はメモリ側に置く。"""
    return "in VRAM" if float(vram_gb) >= 80 else "in RAM"

def safe_id(value):
    text = str(value).strip()
    if not text or text in (".", "..") or any(c in text for c in "/\\\\"):
        raise ValueError(f"id が不正です: {value}")
    return text

def caption_text(voice, line):
    direction = str(voice).strip()
    return f"[{direction}] {str(line).strip()}" if direction else str(line).strip()

def load_voice_profile(path):
    import hashlib
    import tomllib
    from pathlib import Path

    path = Path(path)
    with path.open("rb") as source:
        profile = tomllib.load(source)
    if (profile["engine"], profile["checkpoint_repo"], profile["checkpoint_revision"]) != (
        "Drama-3-Japanese", MODEL_REPO, MODEL_REVISION,
    ):
        raise ValueError("声の設定とDrama-3-Japaneseのチェックポイントが一致しません")
    reference = path.parent / profile["reference_wav"]
    if hashlib.sha256(reference.read_bytes()).hexdigest() != profile["reference_sha256"]:
        raise ValueError(f"承認済みの参照WAVと一致しません: {reference}")
    if not profile["reference_text"].strip():
        raise ValueError("声の設定に参照WAVの文字起こしが必要です")
    return profile, reference

def design_graph(text, seed, experts, prefix):
    return {
        "1": {"class_type": "Drama3Loader", "inputs": {
            "model_name": MODEL_FILE, "experts": experts, "expert_cache_gb": 0,
            "second_gpu": "none", "split_layer": 0, "pin_experts": True,
        }},
        "2": {"class_type": "Drama3CodecLoader", "inputs": {"codec_name": CODEC_FILE}},
        "3": {"class_type": "Drama3Generate", "inputs": {
            "model": ["1", 0], "text": text, "seed": int(seed),
            "temperature": 1.0, "top_p": 0.9, "top_k": 0, "max_frames": 0,
            "split_long_text": True, "speakers": "one take per line", "voice_guidance": 0.0,
        }},
        "4": {"class_type": "Drama3Decode", "inputs": {
            "codec": ["2", 0], "codes": ["3", 0], "shorten_long_pauses": True,
        }},
        "5": {"class_type": "SaveAudio", "inputs": {"audio": ["4", 0], "filename_prefix": prefix}},
    }

def clone_graph(text, seed, experts, prefix, audio_name, transcript):
    graph = design_graph(text, seed, experts, prefix)
    graph["6"] = {"class_type": "Drama3LoadReferenceAudio", "inputs": {
        "audio": audio_name, "trim": True, "length": "20 s",
    }}
    graph["7"] = {"class_type": "Drama3EncodeVoice", "inputs": {
        "codec": ["2", 0], "audio": ["6", 0], "transcript": transcript,
    }}
    graph["3"]["inputs"]["voices.voice0"] = ["7", 0]
    return graph
'''

SPEECH_SETUP_EXTRA = '''
VOICE = "若い日本人男性の声。明るく、息が近く、客席に話しかける。"
REF_LINE = "今夜はこの会場のみんなと、最後まで一緒にいる。"
VOICE_PROFILE = ""          # 例: "/content/quiconda/voice.toml"
REDESIGN = True
SEED = 1234
LINES = [
    # {"id": "scene01", "text": "ここにナレーションを書きます。"},
]
'''

SPEECH_INSTALL = '''@guarded("ComfyUI と Drama 3 のインストール")
def _():
    def sh(cmd):
        print("$", cmd)
        subprocess.run(cmd, shell=True, check=True)
    os.chdir("/content")
    if not os.path.isdir("/content/ComfyUI"):
        sh("git clone -q --depth 1 https://github.com/Comfy-Org/ComfyUI.git /content/ComfyUI")
    node = "/content/ComfyUI/custom_nodes/ComfyUI-Drama3"
    if not os.path.isdir(node):
        sh(f"git clone -q --depth 1 https://github.com/PedroMarinhoDev/ComfyUI-Drama3.git {node}")
    sh(f"{sys.executable} -m pip install -q -r /content/ComfyUI/requirements.txt")
    print("ComfyUI:", subprocess.run("git -C /content/ComfyUI log -1 --format=%h_%cs", shell=True, capture_output=True, text=True).stdout.strip())
    print("Drama3:", subprocess.run(f"git -C {node} log -1 --format=%h_%cs", shell=True, capture_output=True, text=True).stdout.strip())
'''

SPEECH_MODELS = '''@guarded("保存先とモデルの準備")
def _():
    global OUTPUT_DIR, INPUT_DIR, WORKFLOW_DIR, EXPERTS, VRAM_GB
    sub = PROJECT_PATH.strip().strip("/")
    if USE_DRIVE:
        from google.colab import drive
        drive.mount("/content/drive")
        base = f"/content/drive/MyDrive/{DRIVE_DIR}"
        proj_root = f"{base}/projects/{sub}" if sub else f"{base}/test"
        root = f"{proj_root}/audio"
        WORKFLOW_DIR = f"{base}/workflows/voice"
    else:
        root = "/content/audio_out"
        WORKFLOW_DIR = f"{root}/workflows"
    OUTPUT_DIR = f"{root}/narration"
    INPUT_DIR = f"{root}/input"
    for path in (OUTPUT_DIR, INPUT_DIR, WORKFLOW_DIR):
        os.makedirs(path, exist_ok=True)
    gpu = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout.strip().splitlines()
    VRAM_GB = float(gpu[0]) / 1024 if gpu and gpu[0].strip().isdigit() else 0
    EXPERTS = experts_mode(VRAM_GB)
    print(f"VRAM: {VRAM_GB:.0f} GB / エキスパート: {EXPERTS}")
    print("出力:", OUTPUT_DIR)

    def fetch(repo, filename, dest_dir, revision=None):
        os.makedirs(dest_dir, exist_ok=True)
        target = os.path.join(dest_dir, filename)
        if os.path.isfile(target) and os.path.getsize(target) > 1_000_000:
            print("済:", filename)
            return
        from huggingface_hub import hf_hub_download
        hf_hub_download(repo_id=repo, filename=filename, local_dir=dest_dir, revision=revision)
        print("取得:", filename)

    models = "/content/ComfyUI/models"
    fetch(MODEL_REPO, MODEL_FILE, f"{models}/diffusion_models", MODEL_REVISION)
    fetch(MODEL_REPO, CODEC_FILE, f"{models}/vae", MODEL_REVISION)
    fetch("PedroMarinhoDev/Qwen3-ASR-ComfyUI", ASR_FILE, f"{models}/asr")

    import urllib.request
    for name in ("drama3_text_to_speech.json", "drama3_voice_clone.json"):
        url = "https://raw.githubusercontent.com/PedroMarinhoDev/ComfyUI-Drama3/main/example_workflows/" + name
        dest = os.path.join(WORKFLOW_DIR, name)
        urllib.request.urlretrieve(url, dest)
        with open(dest, encoding="utf-8") as fh:
            workflow = json.load(fh)
        for node in workflow.get("nodes") or []:
            values = node.get("widgets_values") or []
            if node.get("type") == "Drama3Loader" and values:
                values[0] = MODEL_FILE
                if len(values) > 1:
                    values[1] = EXPERTS
                node["widgets_values"] = values
        with open(dest, "w", encoding="utf-8") as fh:
            json.dump(workflow, fh, ensure_ascii=False)
    print("ワークフロー:", WORKFLOW_DIR)
'''

SPEECH_LAUNCH = '''@guarded("ComfyUI の起動")
def _():
    global server
    launcher = "/content/launch_comfy.py"
    with open(launcher, "w", encoding="utf-8") as fh:
        fh.write(
            "import os, runpy, sys\\n"
            "from aiohttp import web\\n"
            "os.chdir('/content/ComfyUI')\\n"
            "if os.getcwd() not in sys.path:\\n"
            "    sys.path.insert(0, os.getcwd())\\n"
            "_orig_register = web.RouteDef.register\\n"
            "def _register(self, router):\\n"
            "    res = _orig_register(self, router)\\n"
            "    path = getattr(self, 'path', '')\\n"
            "    if isinstance(path, str) and path.endswith('/userdata/{file}'):\\n"
            "        extra = path[:-len('/userdata/{file}')] + '/userdata/{file:.+}'\\n"
            "        kw = {k: v for k, v in self.kwargs.items() if k != 'name'}\\n"
            "        _orig_register(web.RouteDef(self.method, extra, self.handler, kw), router)\\n"
            "    return res\\n"
            "web.RouteDef.register = _register\\n"
            "sys.argv = ['main.py'] + sys.argv[1:]\\n"
            "runpy.run_path('main.py', run_name='__main__')\\n"
        )
    log_fh = open("/content/comfy.log", "w")
    server = subprocess.Popen(
        [sys.executable, launcher, "--listen", "127.0.0.1", "--port", "8188",
         "--input-directory", INPUT_DIR, "--output-directory", OUTPUT_DIR],
        stdout=log_fh, stderr=subprocess.STDOUT,
    )
    for _ in range(240):
        time.sleep(2)
        if server.poll() is not None:
            raise RuntimeError("ComfyUI が起動中に止まりました。/content/comfy.log を見てください。")
        try:
            with urllib.request.urlopen("http://127.0.0.1:8188/system_stats", timeout=10) as res:
                json.loads(res.read())
            break
        except Exception:
            continue
    else:
        raise RuntimeError("ComfyUI が 8 分以内に起動しませんでした")
    print("ComfyUI が起動しました。下のリンクから画面も開けます。")
    from google.colab import output
    output.serve_kernel_port_as_window(8188, anchor_text="▶ ComfyUI を開く")
'''

SPEECH_RUN = '''
def api(path, data=None):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request("http://127.0.0.1:8188" + path, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            return json.loads(res.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:2500]
        raise RuntimeError(detail) from exc

def saved_wavs(entry):
    found = []
    for node in (entry.get("outputs") or {}).values():
        for item in node.get("audio") or []:
            name = item.get("filename")
            if not name:
                continue
            found.append(os.path.join(OUTPUT_DIR, item.get("subfolder") or "", name))
    return [path for path in found if os.path.isfile(path)]

def queue_and_wait(graph):
    if (time.time() - STARTED) / 3600 >= MAX_HOURS:
        stop_runtime(f"起動から {MAX_HOURS} 時間を超えました")
        raise SystemExit("時間上限")
    queued = api("/prompt", {"prompt": graph})
    prompt_id = queued["prompt_id"]
    while True:
        time.sleep(5)
        if server.poll() is not None:
            raise RuntimeError("ComfyUI が止まりました")
        hist = api("/history/" + prompt_id)
        if prompt_id not in hist:
            continue
        entry = hist[prompt_id]
        status = (entry.get("status") or {}).get("status_str")
        if status == "error":
            raise RuntimeError(json.dumps(entry.get("status"), ensure_ascii=False)[:2000])
        return saved_wavs(entry)

def write_wav(src, dest):
    part = dest + ".part.wav"
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", src,
        "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "1", part,
    ], check=True)
    os.replace(part, dest)

def keep(src, name, seed, *, details=None):
    dest = os.path.join(OUTPUT_DIR, name)
    write_wav(src, dest)
    side = {
        "model": MODEL_REPO,
        "revision": MODEL_REVISION,
        "file": MODEL_FILE,
        "experts": EXPERTS,
        "seed": seed,
        **(details or {}),
    }
    with open(dest + ".json", "w", encoding="utf-8") as fh:
        json.dump(side, fh, ensure_ascii=False, indent=2)
    print("保存:", dest)
    return dest

def _run_lines():
    import hashlib
    import wave

    if not LINES:
        print("LINES が空です。声と文を書いて、このセルを再実行してください。画面から試すだけなら、このセルは飛ばせます。")
        return
    profile = {}
    seed = SEED
    transcript = str(REF_LINE).strip()
    ref_name = "voice_ref.wav"
    if VOICE_PROFILE:
        profile, source = load_voice_profile(VOICE_PROFILE)
        seed = profile.get("seed", SEED)
        transcript = profile["reference_text"].strip()
        ref_name = "voice_" + profile["reference_sha256"][:16] + ".wav"
        ref_path = os.path.join(INPUT_DIR, ref_name)
        if os.path.realpath(source) != os.path.realpath(ref_path):
            shutil.copyfile(source, ref_path)
        print("承認済みの参照:", profile["name"], ref_path)
    else:
        if not transcript or not str(VOICE).strip():
            raise RuntimeError("VOICE と REF_LINE を書いてください。")
        ref_path = os.path.join(INPUT_DIR, ref_name)
        if REDESIGN or not os.path.isfile(ref_path):
            made = queue_and_wait(design_graph(caption_text(VOICE, transcript), seed, EXPERTS, "narration/voice_ref"))
            if not made:
                raise RuntimeError("参照の wav が見つかりませんでした")
            saved = keep(made[-1], ref_name, seed, details={"voice": VOICE, "text": transcript})
            shutil.copyfile(saved, ref_path)
        else:
            print("既存の参照を使います:", ref_path)
    with open(ref_path, "rb") as source:
        reference_sha256 = hashlib.sha256(source.read()).hexdigest()
    for item in LINES:
        line_id = safe_id(item["id"])
        original_text = str(item["text"]).strip()
        text = str(item.get("reading_text", original_text)).strip()
        if not text:
            raise RuntimeError(f"{line_id} の text が空です")
        direction = " ".join(filter(None, (profile.get("voice", ""), str(item.get("direction", "")).strip())))
        prompt = caption_text(direction, text)
        made = queue_and_wait(clone_graph(prompt, seed, EXPERTS, f"narration/{line_id}", ref_name, transcript))
        if not made:
            raise RuntimeError(f"{line_id} の wav が見つかりませんでした")
        saved = keep(made[-1], f"{line_id}.wav", seed, details={
            "voice": profile.get("name", VOICE), "reference_sha256": reference_sha256,
            "text": original_text, "reading_text": text, "direction": direction,
        })
        if item.get("max_seconds") is not None:
            with wave.open(saved, "rb") as audio:
                seconds = audio.getnframes() / audio.getframerate()
            if seconds > item["max_seconds"]:
                print(f"{line_id}: {seconds:.2f} 秒。予定の {item['max_seconds']:.2f} 秒を超えています。")
    print("Live3D では narration_src = \\"audio/narration/<id>.wav\\" と書き、同じファイルをプロジェクトに置いてください。")

try:
    _run_lines()
except SystemExit:
    raise
except BaseException as exc:
    traceback.print_exc()
    stop_runtime(f"読み上げに失敗しました: {exc}")
    raise SystemExit("読み上げで停止")
'''

SPEECH_WATCH = '''# このセルは動き続ける。生成していない時間が続けばランタイムを止める。
reason = ""
last_active = time.time()
done = 0
api_errors = 0
try:
    while True:
        time.sleep(30)
        now = time.time()
        if server.poll() is not None:
            reason = "ComfyUI が止まりました"
            break
        busy = 0
        finished = done
        try:
            with urllib.request.urlopen("http://127.0.0.1:8188/queue", timeout=30) as res:
                queue = json.loads(res.read())
            with urllib.request.urlopen("http://127.0.0.1:8188/history", timeout=30) as res:
                history = json.loads(res.read())
            busy = len(queue.get("queue_running", [])) + len(queue.get("queue_pending", []))
            finished = len(history)
            api_errors = 0
        except Exception as exc:
            api_errors += 1
            print(f"  注意: 状態確認に失敗しました（{api_errors}/10: {exc}）")
            if api_errors >= 10:
                reason = "ComfyUI の応答が 10 回連続で途絶えました"
                break
        else:
            if busy or finished != done:
                last_active, done = now, finished
        idle = (now - last_active) / 60
        hours = (now - STARTED) / 3600
        if hours >= MAX_HOURS:
            reason = f"起動から {MAX_HOURS} 時間を超えました"
            break
        if idle >= IDLE_MINUTES:
            reason = f"{IDLE_MINUTES} 分間、何も生成していません"
            break
except KeyboardInterrupt:
    reason = "手で止めました"
wavs = sorted(glob.glob(f"{OUTPUT_DIR}/**/*.wav", recursive=True))
print(f"\\nwav: {len(wavs)} 本（{OUTPUT_DIR}）")
stop_runtime(reason)
'''

MUSIC_SETUP_EXTRA = '''
SONGS = [
    # {
    #     "id": "chorus",
    #     "seconds": 30,
    #     "seed": 7,
    #     "prompt": "Genre: Japanese acoustic rock. BPM: 120. Young male vocal, clear Japanese diction, live band, distant crowd.",
    #     "lyrics": "[verse]\\nここに歌詞\\n[chorus]\\nここにサビ",
    # },
]
MADE = []
'''

MUSIC_INSTALL = '''@guarded("ライブラリの準備")
def _():
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-q", "--upgrade-strategy", "only-if-needed",
         "diffusers", "transformers", "accelerate", "soundfile"],
        check=True,
    )
    import diffusers
    print("diffusers:", diffusers.__version__)
'''

MUSIC_RUN = '''
def require_song(item):
    missing = [key for key in ("id", "seconds", "seed", "prompt", "lyrics") if item.get(key) in (None, "")]
    if missing:
        raise ValueError(f"曲の項目が足りません: {missing}")
    seconds = float(item["seconds"])
    if not 5 <= seconds <= 300:
        raise ValueError("seconds は 5 から 300 のあいだにしてください")
    safe_id(item["id"])
    return item

MADE = []
try:
    if not SONGS:
        print("SONGS が空です。歌詞と説明を書いて、このセルを再実行してください。")
    else:
        import numpy as np
        import soundfile as sf
        import torch
        from diffusers import ModularPipeline
        sub = PROJECT_PATH.strip().strip("/")
        if USE_DRIVE:
            from google.colab import drive
            drive.mount("/content/drive")
            base = f"/content/drive/MyDrive/{DRIVE_DIR}"
            proj_root = f"{base}/projects/{sub}" if sub else f"{base}/test"
            out_dir = f"{proj_root}/audio/songs"
        else:
            out_dir = "/content/songs"
        os.makedirs(out_dir, exist_ok=True)
        pipe = ModularPipeline.from_pretrained("MiniMaxAI/MiniMax-Music3")
        pipe.load_components(dtype=torch.bfloat16)
        pipe.to("cuda")
        print("sampling rate:", pipe.sampling_rate)
        for raw in SONGS:
            item = require_song(raw)
            if (time.time() - STARTED) / 3600 >= MAX_HOURS:
                stop_runtime(f"起動から {MAX_HOURS} 時間を超えました")
                raise SystemExit("時間上限")
            print("生成:", item["id"], f"{item['seconds']} 秒")
            audio = pipe(
                prompt=item["prompt"],
                lyrics=item["lyrics"],
                audio_duration=float(item["seconds"]),
                generator=torch.Generator("cuda").manual_seed(int(item["seed"])),
                output="audios",
            )[0]
            if torch.is_tensor(audio):
                arr = audio.detach().float().cpu().numpy()
            else:
                arr = np.asarray(audio, dtype=np.float32)
            if arr.ndim == 2 and arr.shape[0] <= 2 and arr.shape[0] < arr.shape[1]:
                arr = arr.T
            tmp = f"/content/{safe_id(item['id'])}_raw.wav"
            sf.write(tmp, arr, int(pipe.sampling_rate))
            dest = os.path.join(out_dir, f"{safe_id(item['id'])}.wav")
            subprocess.run(
                ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", tmp, "-ac", "2", "-ar", "48000", dest],
                check=True,
            )
            side = {"model": "MiniMaxAI/MiniMax-Music3", "seed": int(item["seed"]), "seconds": float(item["seconds"]),
                    "prompt": item["prompt"], "lyrics": item["lyrics"]}
            with open(dest + ".json", "w", encoding="utf-8") as fh:
                json.dump(side, fh, ensure_ascii=False, indent=2)
            MADE.append(dest)
            print("保存:", dest)
        print("Live3D では [audio] bgm にこの wav を書き、ショットは keep_audio = false にしてください。")
except SystemExit:
    raise
except BaseException as exc:
    traceback.print_exc()
    stop_runtime(f"歌の生成に失敗しました: {exc}")
    raise SystemExit("歌の生成で停止")
'''

MUSIC_STOP = '''reason = "歌の書き出しが終わったので停止します" if MADE else "曲リストが空のままなので停止します"
print("右上の「リソース」で、始める前とのユニットの差を確かめてください。")
stop_runtime(reason)
'''


def _cells(chunks):
    def code(src: str) -> dict:
        return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": src.strip("\n")}

    def text(src: str) -> dict:
        return {"cell_type": "markdown", "metadata": {}, "source": src.strip("\n")}

    cells = []
    for kind, src in chunks:
        cells.append(text(src) if kind == "md" else code(src))
    return cells


def voice_notebook() -> dict:
    setup = GUARD.replace("__ALLOWED__", '("A100", "PRO 6000")').replace("__MIN_FREE__", "80")
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "A100"}, "kernelspec": {"display_name": "Python 3", "name": "python3"}},
        "cells": _cells([
            ("md", VOICE_HEADER),
            ("md", "## 0. 設定\n\n`VOICE` と `LINES` を書いてから実行する。G4 か A100 でないとき、ディスクが足りないときは、ここで止まる。"),
            ("code", setup + "\n" + SPEECH_SETUP_EXTRA + "\n" + SPEECH_LIB),
            ("md", "## 1. ComfyUI と Drama 3 を入れる"),
            ("code", SPEECH_INSTALL),
            ("md", "## 2. モデルを取る\n\n日本語版の重み（約 39GB）とコーデック、文字起こし用の ASR。ランタイムに置き、ドライブに残すのは wav だけ。"),
            ("code", SPEECH_MODELS),
            ("md", "## 3. ComfyUI を起動する"),
            ("code", SPEECH_LAUNCH),
            ("md", "## 4. 同じ声で読む\n\n`LINES` に台詞と `direction` を書く。承認済みの声は `VOICE_PROFILE` に設定ファイルを指定する。"),
            ("code", SPEECH_RUN),
            ("md", "## 5. 見張り（自動停止）\n\nできた wav を `projects/<名前>/audio/narration/<id>.wav` にコピーし、ショットの `narration_src` にそのパスを書く。出所は隣の `.json` を `assets.toml` に写す。"),
            ("code", SPEECH_WATCH),
        ]),
    }


def irodori_notebook() -> dict:
    return {
        "nbformat": 4,
        "nbformat_minor": 4,
        "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "A100"}, "kernelspec": {"display_name": "Python 3", "name": "python3"}},
        "cells": _cells(irodori_cells.CELLS),
    }


def yue2_notebook() -> dict:
    return {
        "nbformat": 4,
        "nbformat_minor": 4,
        "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "L4"}, "kernelspec": {"display_name": "Python 3", "name": "python3"}},
        "cells": _cells(yue2_cells.CELLS),
    }


def music_notebook() -> dict:
    setup = GUARD.replace("__ALLOWED__", '("A100", "PRO 6000")').replace("__MIN_FREE__", "40")
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "A100"}, "kernelspec": {"display_name": "Python 3", "name": "python3"}},
        "cells": _cells([
            ("md", MUSIC_HEADER),
            ("md", "## 0. 設定\n\nA100 か G4 でないときはここで止まる。`SONGS` が空のまま最後まで実行すると、生成せずにランタイムを止める。"),
            ("code", setup + "\n" + MUSIC_SETUP_EXTRA + "\n" + "def safe_id(value):\n    text = str(value).strip()\n    if not text or any(c in text for c in '/\\\\'):\n        raise ValueError(f'id が不正です: {value}')\n    return text\n"),
            ("md", "## 1. ライブラリ"),
            ("code", MUSIC_INSTALL),
            ("md", "## 2. 歌を作る\n\n歌詞の区切りは `[verse]` と `[chorus]`。できた 48 kHz の wav をプロジェクトの `audio/` に置き、`bgm` に書く。"),
            ("code", MUSIC_RUN),
            ("md", "## 3. 止める\n\n聞き終わったらこのセルを実行する。ユニットは、止めないかぎり減り続ける。"),
            ("code", MUSIC_STOP),
        ]),
    }


def check() -> None:
    voice = voice_notebook()
    music = music_notebook()
    for book in (voice, music, irodori_notebook(), yue2_notebook()):
        for cell in book["cells"]:
            if cell["cell_type"] == "code":
                ast.parse(cell["source"] if isinstance(cell["source"], str) else "".join(cell["source"]))
    ns: dict = {}
    exec(SPEECH_LIB, ns)
    assert ns["experts_mode"](96) == "in VRAM"
    assert ns["experts_mode"](40) == "in RAM"
    designed = ns["design_graph"](ns["caption_text"]("若い男性", "こんにちは"), 3, "in VRAM", "narration/voice_ref")
    assert designed["1"]["inputs"]["model_name"] == "drama3_ja_fp8experts_bf16.safetensors"
    assert designed["1"]["inputs"]["experts"] == "in VRAM"
    assert designed["3"]["inputs"]["text"].startswith("[若い男性]")
    assert "voices.voice0" not in designed["3"]["inputs"]
    assert ns["caption_text"]("", " 本文 ") == "本文"
    cloned = ns["clone_graph"]("本文", 3, "in RAM", "narration/scene01", "voice_ref.wav", "こんにちは")
    assert cloned["3"]["inputs"]["voices.voice0"] == ["7", 0]
    assert cloned["7"]["inputs"]["transcript"] == "こんにちは"
    try:
        ns["safe_id"]("a/b")
    except ValueError:
        pass
    else:
        raise AssertionError("スラッシュの id を拒否する")
    assert "runtime.unassign()" in voice["cells"][2]["source"]
    assert "runtime.unassign()" in music["cells"][2]["source"]
    assert "stop_runtime(reason)" in voice["cells"][-1]["source"]
    assert "MiniMaxAI/MiniMax-Music3" in music["cells"][6]["source"]
    assert "fetch(MODEL_REPO, MODEL_FILE" in voice["cells"][6]["source"]
    assert 'DRIVE_DIR = "Colab Notebooks/Live3D_work"' in voice["cells"][2]["source"]
    assert 'DRIVE_DIR = "Colab Notebooks/Live3D_work"' in music["cells"][2]["source"]
    assert "/projects/" in voice["cells"][6]["source"] and "/workflows/voice" in voice["cells"][6]["source"]
    assert "/projects/" in music["cells"][6]["source"] and "/audio/songs" in music["cells"][6]["source"]
    irodori_cells.check()
    yue2_cells.check()
    print("検査: すべて通過")


if __name__ == "__main__":
    check()
    if "--check" not in sys.argv:
        for dest, book in ((VOICE_OUT, voice_notebook()), (MUSIC_OUT, music_notebook()),
                           (IRODORI_OUT, irodori_notebook()), (YUE2_OUT, yue2_notebook())):
            rendered = json.dumps(book, ensure_ascii=False, indent=1)
            if not dest.exists() or dest.read_text(encoding="utf-8") != rendered:
                dest.write_text(rendered, encoding="utf-8")
                print("書き出し:", dest)
