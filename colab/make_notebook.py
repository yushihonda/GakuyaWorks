"""Colab で ComfyUI + MiniMax H3 を動かすノートブック（comfy_minimax_h3.ipynb）を書き出す。

  python3 colab/make_notebook.py           # ノートブックを書き出す
  python3 colab/make_notebook.py --check   # セルの構文と、ワークフローの書き換え処理を検査する

ノートブックを直接編集せず、このファイルのセルを直してから書き出す。

土台にしたもの（どれもオープンソースか公式の配布物）:
  - ComfyUI 本体（GPL-3.0）                https://github.com/Comfy-Org/ComfyUI
  - 公式のワークフローテンプレート        ComfyUI に同梱（video_minimax_h3_*.json）
  - ComfyUI 用のモデル配布（Comfy-Org）    https://huggingface.co/Comfy-Org/MiniMax-H3
  - 公式の手順                            https://docs.comfy.org/tutorials/video/minimax/minimax-h3
構成の参考（コードは写していない。どちらもライセンス表記がないため）:
  - https://github.com/kjranyone/colab-comfy-a100-template
  - https://github.com/dseditor/minimax-h3-colab
"""

import ast
import json
import sys
from pathlib import Path

OUT = Path(__file__).with_name("comfy_minimax_h3.ipynb")

HEADER = """# ComfyUI + MiniMax H3 on Google Colab（画質重視）

オープンウェイトの動画生成モデル MiniMax H3 を、Colab の GPU で動かす。ComfyUI の画面をブラウザで開き、公式のワークフローで動画を作る。

## 始める前に

1. 右上のアカウントが、使いたい Google アカウントになっているか確かめる。
2. 「ランタイム → ランタイムのタイプを変更」で **A100 GPU** または **G4（RTX PRO 6000・96GB）** を選ぶ（空きがなければ L4。T4 では動かない）。
3. 右上の「リソース」を開き、**ユニットの残数**と**1時間あたりの消費**を控える。
4. 「ランタイム → すべてのセルを実行」。途中で Google ドライブへの接続の許可を求められる。
5. 「4. ComfyUI を起動する」のセルに出る **「ComfyUI を開く」** を押す。

準備（インストールとモデルの取得）は数分かかる。

## 費用を増やさないために

- 使うのは、加入しているプランに付いてくるコンピューティング ユニットだけ。**ユニットの購入（Pay As You Go）や上位プランへの変更の画面が出ても、押さなければ追加の請求は発生しない。**
- A100 はユニットの減りが速い（第三者の記載では 1 時間に 5〜8 ユニット）。正確な数字は「リソース」の表示で確かめる。
- **最後のセルが見張り役になり、何も生成していない時間が続くと、ランタイムを接続解除して削除する。** 準備の途中で失敗したときも止める。
- 手で止めるときは「ランタイム → ランタイムを接続解除して削除」を実行する。「ランタイム → セッションの管理」でこの作業のセッションが消えたことを確認し、自動再接続を防ぐためこのタブを閉じる。

## 画質を優先する設定（公式の手順と、公開されている検証から）

| 項目 | 設定 | 理由 |
|---|---|---|
| 解像度 | 1344×768（横）／ 768×1344（縦） | 画質と生成時間を比較する標準の解像度 |
| 長さ | 5 秒前後。長い場面は短い動画 2 本に分ける | 長くするほど計算が急に重くなり、崩れやすい |
| ステップ数 | 20（動きを安定させたいときは 25） | 公式の既定と推奨 |
| サンプラー | res_multistep / simple | 公式テンプレートの設定。normal は避ける |
| Turbo（高速モード） | **オフ** | 公式に「動きと音がやや甘くなる」とある。構図の下見にだけ使う |
| キャッシュや高速化の追加ノード | 入れない | 絵が別物になる・文字が崩れるという報告がある |

このノートブックは、公式テンプレートの解像度を 0.4 メガピクセル（864×480）から 0.98（1344×768）に上げた **「高画質」版のワークフロー** を自動で用意する。

## ライセンス（MiniMax H3 Community License）

- 日本は対象地域に含まれる。EU・英国・韓国・米国は対象外で、作った動画をこれらの地域で使うことも認められていない。
- 公開するときは AI 生成であることを明示する。
- **商用利用の条件は資料によって説明が違う。** ライセンス本文の要約では「年間売上 2,000 万米ドル超は事前の許可が必要」、ComfyUI の公式手順では「手元で生成した動画の商用利用にはライセンスが必要」とある。仕事で使う前に、必ず原文を確かめる。
"""

SETUP = '''# ==== 設定（ここだけ書き換える）====
USE_DRIVE = True            # できた動画と、保存したワークフローを Google ドライブに残す
DRIVE_DIR = "Colab Notebooks/Live3D_work"  # 作業用フォルダ（完成品専用の「本多ミュージアム」と分離）
PROJECT_PATH = ""           # ジャンル/プロジェクト名（例: "live/mori-yokohama-arena"）。空なら test/ に入る
ALLOWED_GPUS = ("A100", "L4", "PRO 6000")  # これ以外の GPU だったら止める（T4 では動かない。PRO 6000 は Colab Pro+ の G4）
HIGH_PRECISION_VAE = True   # 映像の復元に、圧縮の弱い（fp16）ほうを使う（+5.2GB）
OUTPUT_ASPECT = "16:9 (Widescreen)"  # 縦は "9:16 (Portrait Widescreen)"、公式既定は None
DOWNLOAD_REF2V = False      # 参照の画像・動画・音声から作るモデルも取得する（レベル B/C 向け・+21GB）
DOWNLOAD_CONTROLNET = False # レベル D がある回だけ True。必要な Ref2VA もまとめて取得する
IDLE_MINUTES = 20           # 何も生成していない時間がこれだけ続いたら、ランタイムを止める
MAX_HOURS = 3               # 生成中でも、起動からこの時間を超えたら止める
AUTO_STOP = True            # False にすると自動では止めない（ユニットを使い続けるので注意）
USE_CLOUDFLARE = False      # 「ComfyUI を開く」で画面が出ないときだけ True（下の注意を読む）

import glob, json, os, shutil, subprocess, sys, time, traceback, urllib.request

COMFY = "/content/ComfyUI"
LOG = "/content/comfy.log"
STARTED = time.time()

def stop_runtime(reason):
    """ランタイムを接続解除して削除する。セルの出力は画面に残る。"""
    print(f"\\n[停止] {reason}（起動から {(time.time() - STARTED) / 60:.0f} 分）")
    if not AUTO_STOP:
        print("AUTO_STOP = False のため、ランタイムは動いたままです。手で「ランタイムを接続解除して削除」を選んでください。")
        return
    if not USE_DRIVE:
        found = sorted(glob.glob(f"{COMFY}/output/**/*.*", recursive=True))
        if found:  # ドライブに残していないので、消える前に受け取る
            from google.colab import files
            shutil.make_archive("/content/comfy_output", "zip", f"{COMFY}/output")
            files.download("/content/comfy_output.zip")
            print("出力をまとめてダウンロードします。60 秒待ちます。")
            time.sleep(60)
    print("15 秒後にこのランタイムを削除します。「セッションの管理」でこの作業のセッションが消えたことを確認し、タブを閉じてください。")
    time.sleep(15)
    from google.colab import runtime
    runtime.unassign()

def guarded(step):
    """準備の途中で失敗しても、ランタイムを動かしたままにしないための包み。"""
    def run(fn):
        try:
            fn()
        except BaseException as exc:
            traceback.print_exc()
            if os.path.exists(LOG):
                print("\\n---- ComfyUI のログ（末尾 60 行）----")
                with open(LOG, errors="replace") as fh:
                    print("".join(fh.readlines()[-60:]))
            stop_runtime(f"「{step}」で失敗しました: {exc}")
            raise SystemExit(f"{step} で停止")
    return run

def api(path, data=None):
    req = urllib.request.Request("http://127.0.0.1:8188" + path, data=None if data is None else json.dumps(data).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as res:
        return json.loads(res.read())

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
        raise RuntimeError("GPU がありません。ランタイムのタイプで A100 GPU を選んでください。")
    if not any(name in gpu for name in ALLOWED_GPUS):
        raise RuntimeError(f"この GPU は対象外です（対象: {ALLOWED_GPUS}）。ランタイムのタイプを変えてください。")
    need = 55 + (25 if DOWNLOAD_REF2V or DOWNLOAD_CONTROLNET else 0) + (15 if DOWNLOAD_CONTROLNET else 0)
    if free < need:
        raise RuntimeError(f"ディスクの空きが {need}GB 未満です。モデルを置けません。")
    if ram < 24:
        print("注意: メモリが 24GB 未満です。モデルの読み込みで止まる場合は、ランタイムのタイプで「ハイメモリ」をオンにしてください。")
    print("OK")
'''

INSTALL = '''@guarded("ComfyUI のインストール")
def _():
    def sh(cmd):
        print("$", cmd)
        subprocess.run(cmd, shell=True, check=True)
    os.chdir("/content")
    if not os.path.isdir(COMFY):
        sh(f"git clone -q --depth 1 https://github.com/Comfy-Org/ComfyUI.git {COMFY}")
    sh(f"{sys.executable} -m pip install -q -r {COMFY}/requirements.txt")
    print("ComfyUI:", subprocess.run(f"git -C {COMFY} log -1 --format=%h_%cs", shell=True, capture_output=True, text=True).stdout.strip())
    import torch
    print("PyTorch:", torch.__version__, "/ CUDA:", torch.version.cuda)
'''

MODELS = '''@guarded("保存先とモデルの準備")
def _():
    global OUTPUT_DIR, WORKFLOW_DIR, INPUT_DIR, CONTROLNET_PATCH
    sub = PROJECT_PATH.strip().strip("/")
    if USE_DRIVE:
        from google.colab import drive
        drive.mount("/content/drive")
        base = f"/content/drive/MyDrive/{DRIVE_DIR}"
        proj_root = f"{base}/projects/{sub}" if sub else f"{base}/test"
        OUTPUT_DIR = f"{proj_root}/clips"
        INPUT_DIR = f"{proj_root}/refs"
        WORKFLOW_DIR = f"{base}/workflows/video"
    else:
        OUTPUT_DIR = f"{COMFY}/output/{sub}" if sub else f"{COMFY}/output"
        INPUT_DIR = f"{COMFY}/input/{sub}" if sub else f"{COMFY}/input"
        WORKFLOW_DIR = f"{COMFY}/user/default/workflows"
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(INPUT_DIR, exist_ok=True)
    os.makedirs(WORKFLOW_DIR, exist_ok=True)
    link = f"{COMFY}/user/default/workflows"
    if USE_DRIVE and not os.path.islink(link):  # 画面で保存したワークフローがドライブに残るようにする
        os.makedirs(os.path.dirname(link), exist_ok=True)
        if os.path.isdir(link):
            shutil.rmtree(link)
        os.symlink(WORKFLOW_DIR, link)
    print("動画の保存先:", OUTPUT_DIR)
    print("参照素材の置き場（R2V/I2V）:", INPUT_DIR)

    # モデルは毎回ランタイムのディスクに取得する（Colab からは速い。ドライブに置くと読み込みが遅くなる）
    # Hugging Face の Xet 高速転送を有効にして、モデル取得にかかる時間（＝ユニット消費）を減らす
    os.environ.setdefault("HF_XET_HIGH_PERFORMANCE", "1")
    os.environ.setdefault("HF_XET_NUM_CONCURRENT_RANGE_GETS", "24")
    from huggingface_hub import hf_hub_download
    repo = "Comfy-Org/MiniMax-H3"
    files = [
        "diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors",   # 本体（テキスト・最初と最後の画像から動画）
        "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",          # プロンプトを読む側
        "vae/minimax_h3_video_vae_int8_convrot.safetensors",                    # 映像の復元（公式テンプレートの既定）
        "vae/minimax_h3_audio_vae_fp32.safetensors",                            # 音の復元
        "loras/minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors",      # 高速モード用。テンプレートが参照するので置く（画質重視では使わない）
    ]
    if HIGH_PRECISION_VAE:
        files.append("vae/minimax_h3_video_vae_fp16.safetensors")
    if DOWNLOAD_REF2V or DOWNLOAD_CONTROLNET:
        files += [
            "diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors",
            "loras/minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors",
        ]
    CONTROLNET_PATCH = None
    if DOWNLOAD_CONTROLNET:
        from huggingface_hub import list_repo_files
        repo_files = list_repo_files(repo)
        cn_candidates = [
            f for f in repo_files
            if f.startswith("model_patches/") and "controlnet" in f.lower() and f.endswith(".safetensors")
        ]
        # Union 2.0 / int8_convrot を優先して 1 本取得（見つからなければ公式既定パスへフォールバック）
        cn_pick = (
            [f for f in cn_candidates if "2.0" in f and "int8_convrot" in f]
            or [f for f in cn_candidates if "int8_convrot" in f]
            or cn_candidates
            or ["model_patches/minimax_h3_fun_controlnet_union_pruned_int8_convrot.safetensors"]
        )
        files.append(cn_pick[0])
        CONTROLNET_PATCH = os.path.basename(cn_pick[0])
    started = time.time()
    for name in files:
        t = time.time()
        path = hf_hub_download(repo_id=repo, filename=name, local_dir=f"{COMFY}/models")
        print(f"{os.path.getsize(path) / 2**30:6.2f} GB  {time.time() - t:5.0f}s  {name}")
    print(f"取得にかかった時間: {(time.time() - started) / 60:.1f} 分")
'''

PATCH = '''def walk(value):
    """入れ子の JSON の中の辞書を、すべてたどる。"""
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from walk(item)

def make_quality(workflow, *, megapixels=0.98, fp16_vae=True, aspect=None, controlnet_patch=None):
    """公式テンプレートを画質重視に書き換える。書き換えた内容を文字列のリストで返す（何も変えられなければ空）。"""
    notes = []
    nodes = list(walk(workflow))
    is_r2v = any(n.get("type") == "MiniMaxH3ReferenceToVideo" for n in nodes)
    for node in nodes:
        values = node.get("widgets_values")
        if not isinstance(values, list):
            continue
        if node.get("type") == "ResolutionSelector":
            if aspect is not None and values and isinstance(values[0], str) and values[0] != aspect:
                values[0] = aspect
                notes.append(f"画面比: {aspect}")
            for i, value in enumerate(values):  # 解像度の広さ（メガピクセル）。既定は下見向けの 0.4
                if isinstance(value, float) and 0.05 < value < megapixels:
                    values[i] = megapixels
                    notes.append(f"解像度: {value} → {megapixels} メガピクセル")
        if controlnet_patch and node.get("type") == "ModelPatchLoader" and values:
            previous = values[0]
            if isinstance(previous, str) and "minimax_h3_fun_controlnet_union" in previous and previous != controlnet_patch:
                values[0] = controlnet_patch
                for model in node.get("properties", {}).get("models", []):
                    for key in ("name", "url"):
                        if isinstance(model.get(key), str):
                            model[key] = model[key].replace(previous, controlnet_patch)
                notes.append(f"ControlNet: {controlnet_patch}")
        if is_r2v and node.get("type") == "BasicScheduler":
            if values and values[0] == "simple":
                values[0] = "beta"
                notes.append("R2V スケジューラ: simple → beta（公式推奨）")
        if fp16_vae and node.get("type") == "VAELoader":
            for i, value in enumerate(values):
                if value == "minimax_h3_video_vae_int8_convrot.safetensors":
                    values[i] = "minimax_h3_video_vae_fp16.safetensors"
                    notes.append("映像の復元: int8 → fp16")
                    props = node.get("properties")
                    if isinstance(props, dict) and isinstance(props.get("models"), list):
                        for model in props["models"]:
                            if isinstance(model, dict):
                                for k in ("name", "url"):
                                    if isinstance(model.get(k), str) and "minimax_h3_video_vae_int8_convrot.safetensors" in model[k]:
                                        model[k] = model[k].replace("minimax_h3_video_vae_int8_convrot.safetensors", "minimax_h3_video_vae_fp16.safetensors")
    return notes


def connect_preprocessed_guide(workflow):
    """公式ポーズ版を複製したグラフから抽出器を外し、書き出し済みの動きガイドを直結する。"""
    nodes, links = workflow.get("nodes", []), workflow.get("links", [])
    if not links or not all(isinstance(item, list) and len(item) == 6 for item in links):
        return False
    by_type = {node["type"]: node for node in nodes}
    source = by_type.get("GetVideoComponents")
    control = by_type.get("MiniMaxH3FunControlNetApply")
    image_size = by_type.get("GetImageSize")
    reference = by_type.get("MiniMaxH3ReferenceToVideo")
    if not (source and control and image_size and reference):
        return False

    def input_link(node, name):
        port = next((port for port in node.get("inputs", []) if port["name"] == name), {})
        return next((item for item in links if item[0] == port.get("link")), None)

    guide_link = input_link(control, "control_video")
    length_link = input_link(reference, "length")
    size_link = input_link(image_size, "image")
    source_slot = next((i for i, port in enumerate(source["outputs"]) if port["type"] == "IMAGE"), None)
    length_slot = next((i for i, port in enumerate(image_size["outputs"]) if port["name"] == "batch_size"), None)
    definitions = workflow.get("definitions", {})
    pose_types = {g["id"] for g in definitions.get("subgraphs", []) if any(n["type"] == "SDPoseKeypointExtractor" for n in g["nodes"])}
    if not (guide_link and length_link and size_link and pose_types) or source_slot is None or length_slot is None:
        return False
    if size_link[1:3] != [source["id"], source_slot]:
        return False
    removed = {n["id"] for n in nodes if n["type"] in pose_types}
    upstream = next((node for node in nodes if node["id"] == guide_link[1]), {})
    if upstream.get("type") == "PreviewImage":
        preview_link = input_link(upstream, "images")
        if preview_link and preview_link[1] in removed:
            removed.add(upstream["id"])
    if guide_link[1] not in removed:
        return False
    source["mode"] = image_size["mode"] = 0
    guide_link[1:3] = [source["id"], source_slot]
    length_link[1:3] = [image_size["id"], length_slot]
    links[:] = [item for item in links if item[1] not in removed and item[3] not in removed]
    nodes[:] = [node for node in nodes if node["id"] not in removed]
    outputs = {}
    kept_links = {item[0] for item in links}
    for link_id, origin, slot, *_ in links:
        outputs.setdefault((origin, slot), []).append(link_id)
    for node in nodes:
        for port in node.get("inputs", []):
            if port.get("link") not in kept_links:
                port["link"] = None
        for slot, port in enumerate(node.get("outputs", [])):
            port["links"] = outputs.get((node["id"], slot), [])
    definitions["subgraphs"] = [g for g in definitions["subgraphs"] if g["id"] not in pose_types]
    load_video = by_type.get("LoadVideo")
    if load_video and load_video.get("widgets_values"):
        load_video["widgets_values"][0] = ""
        load_video["title"] = "書き出し済みの 24 fps ガイドを選択"
    for node in nodes:
        if node["type"] == "MarkdownNote" and any("SDPose" in str(value) for value in node.get("widgets_values", [])):
            node["widgets_values"] = ["書き出し済みの深度・線画・ポーズ動画を読み込みます。24 fps・17n+5 フレーム（124、141 など）に揃えてください。ガイドのフレーム数が生成尺になります。"]
    return True
'''

WORKFLOWS = '''@guarded("ワークフローの準備")
def _():
    import copy
    import re, site
    def _comfy_version():
        for p in (f"{COMFY}/comfyui_version.py", f"{COMFY}/pyproject.toml"):
            if os.path.exists(p):
                txt = open(p, encoding="utf-8", errors="replace").read()
                m = re.search(r'version\\s*=\\s*["\\']([0-9]+\\.[0-9]+\\.[0-9]+)', txt)
                if m:
                    return tuple(int(x) for x in m.group(1).split("."))
        return None

    ver = _comfy_version()
    roots = list(dict.fromkeys(site.getsitepackages() + [site.getusersitepackages()]))
    found = {}
    for root in roots:  # 公式テンプレートは ComfyUI と一緒に入るパッケージの中にある
        for path in glob.glob(f"{root}/comfyui_workflow_templates*/**/video_minimax_h3_*.json", recursive=True):
            found.setdefault(os.path.basename(path), path)
    # 予備取得（パッケージに無い場合のみ公式リポジトリから補完）
    fallback_templates = (
        "video_minimax_h3_t2v.json",
        "video_minimax_h3_i2v.json",
        "video_minimax_h3_r2v.json",
        "video_minimax_h3_multiframe_reference.json",
        "video_minimax_h3_fun_controlnet_union.json",
    )
    for name in fallback_templates:
        if name in found:
            continue
        try:
            url = f"https://raw.githubusercontent.com/Comfy-Org/workflow_templates/main/templates/{name}"
            urllib.request.urlretrieve(url, f"/content/{name}")
            found[name] = f"/content/{name}"
        except Exception as exc:
            print(f"  予備取得スキップ: {name}（{exc}）")
    if not found:
        print("公式テンプレートを用意できませんでした。画面の「テンプレート」から MiniMax H3 を選び、解像度を 1344×768 に変えてください。")
        return
    for name, path in sorted(found.items()):
        with open(path, encoding="utf-8") as fh:
            workflow = json.load(fh)
        # ComfyUI バージョン要件（マルチフレーム 0.34.0+ / ControlNet 0.35.0+ / Union 2.0 は 0.38.0+）
        min_ver = None
        if "multiframe" in name:
            min_ver = (0, 34, 0)
        elif "controlnet" in name:
            selected_patch = CONTROLNET_PATCH or json.dumps(workflow, ensure_ascii=False)
            min_ver = (0, 38, 0) if "union_2.0" in selected_patch else (0, 35, 0)
        if min_ver and ver is not None and ver < min_ver:
            print(f"警告: {name} は ComfyUI {'.'.join(map(str, min_ver))} 以降が必要です（現在 {'.'.join(map(str, ver))}）。このテンプレートは開かずスキップします。")
            continue
        title = name.replace("video_minimax_h3_", "H3_").replace(".json", "")
        shutil.copyfile(path, f"{WORKFLOW_DIR}/{title}_公式そのまま.json")
        notes = make_quality(workflow, fp16_vae=HIGH_PRECISION_VAE, aspect=OUTPUT_ASPECT, controlnet_patch=CONTROLNET_PATCH)
        if notes:
            with open(f"{WORKFLOW_DIR}/{title}_高画質.json", "w", encoding="utf-8") as fh:
                json.dump(workflow, fh, ensure_ascii=False)
            print(f"{title}_高画質: " + " / ".join(dict.fromkeys(notes)))
        else:
            print(f"{title}: 自動で書き換えられませんでした。画面で解像度を 1344×768 に変えてください。")
        if "controlnet" in name and DOWNLOAD_CONTROLNET:
            guide_workflow = copy.deepcopy(workflow)
            if connect_preprocessed_guide(guide_workflow):
                with open(f"{WORKFLOW_DIR}/H3_fun_controlnet_guide_高画質.json", "w", encoding="utf-8") as fh:
                    json.dump(guide_workflow, fh, ensure_ascii=False)
                print("H3_fun_controlnet_guide_高画質: 書き出し済みの深度・ポーズ・線画動画を直結")
            else:
                print("ガイド版の自動配線に未対応のテンプレートです。Get Video Components の images → control_video を接続してください。")
    print("画面の左の「ワークフロー」から開けます。")
'''

LAUNCH = '''@guarded("ComfyUI の起動")
def _():
    global server
    from google.colab import output
    from google.colab.output import eval_js
    # 既定は Colab の内蔵の仕組みで開く。自分の Google アカウントでログインしたブラウザからしか開けない
    proxy = eval_js("google.colab.kernel.proxyPort(8188)")
    origin = "/".join(proxy.split("/")[:3])
    allow = "*" if USE_CLOUDFLARE else origin  # ComfyUI は、許可していない場所からの操作を 403 で断る
    # Colab のプロキシは URL 中の %2F を / に展開するため、/api/userdata/workflows%2F... が 404 になる。
    # ComfyUI 本体は書き換えず、起動時だけ複数階層のパスも受け取れるようにする。
    launcher = "/content/launch_comfy.py"
    with open(launcher, "w", encoding="utf-8") as fh:
        fh.write(
            "import os, runpy, sys\\n"
            "from aiohttp import web\\n"
            "if os.getcwd() not in sys.path:\\n"
            "    sys.path.insert(0, os.getcwd())\\n"
            "_orig_register = web.RouteDef.register\\n"
            "def _register(self, router):\\n"
            "    res = _orig_register(self, router)\\n"
            "    path = getattr(self, 'path', '')\\n"
            "    if isinstance(path, str):\\n"
            "        extra = None\\n"
            "        if path.endswith('/userdata/{file}/move/{dest}'):\\n"
            "            extra = path[:-len('/userdata/{file}/move/{dest}')] + '/userdata/{file:.+}/move/{dest:.+}'\\n"
            "        elif path.endswith('/userdata/{file}'):\\n"
            "            pat = '{file:(?!.*/move/).+}' if str(self.method).upper() == 'POST' else '{file:.+}'\\n"
            "            extra = path[:-len('/userdata/{file}')] + '/userdata/' + pat\\n"
            "        if extra:\\n"
            "            kw = {k: v for k, v in self.kwargs.items() if k != 'name'}\\n"
            "            _orig_register(web.RouteDef(self.method, extra, self.handler, kw), router)\\n"
            "    return res\\n"
            "web.RouteDef.register = _register\\n"
            "sys.argv = ['main.py'] + sys.argv[1:]\\n"
            "runpy.run_path('main.py', run_name='__main__')\\n"
        )
    os.chdir(COMFY)
    input_dir = globals().get("INPUT_DIR", f"{COMFY}/input")
    os.makedirs(input_dir, exist_ok=True)
    log_fh = open(LOG, "w")
    server = subprocess.Popen(
        [sys.executable, launcher, "--listen", "127.0.0.1", "--port", "8188", "--input-directory", input_dir, "--output-directory", OUTPUT_DIR, "--enable-cors-header", allow],
        stdout=log_fh, stderr=subprocess.STDOUT,
    )
    for _ in range(240):
        time.sleep(2)
        if server.poll() is not None:
            raise RuntimeError("ComfyUI が起動中に止まりました")
        try:
            stats = api("/system_stats")
            break
        except Exception:
            continue
    else:
        raise RuntimeError("ComfyUI が 8 分以内に起動しませんでした")
    # Colab プロキシ向けの /api/userdata/workflows/... 複数階層ルートが生きているか自己確認
    import urllib.parse
    sample_wf = sorted(glob.glob(f"{WORKFLOW_DIR}/*_高画質.json"))
    if sample_wf:
        wf_name = urllib.parse.quote(os.path.basename(sample_wf[0]))
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:8188/api/userdata/workflows/{wf_name}", timeout=10) as res:
                if res.status == 200:
                    print("ワークフロー読み込み対策（Colab プロキシ /userdata）: OK")
        except Exception as exc:
            print(f"注意: ワークフロー読み込み対策の確認でエラー（{exc}）。左の「ワークフロー」から開けない場合は「テンプレート」から開いてください。")
    print("ComfyUI", stats["system"].get("comfyui_version", "?"), "が起動しました。下のリンクを押してください。")
    output.serve_kernel_port_as_window(8188, anchor_text="▶ ComfyUI を開く")
    if USE_CLOUDFLARE:
        # 予備の開き方。URL を知っている人は誰でも操作でき、ドライブの中身にも届きうる。URL を人に渡さないこと
        import re
        subprocess.run("wget -q -nc https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O /content/cloudflared && chmod +x /content/cloudflared", shell=True, check=True)
        tunnel = subprocess.Popen(["/content/cloudflared", "tunnel", "--url", "http://127.0.0.1:8188", "--no-autoupdate"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in tunnel.stdout:
            match = re.search(r"https://[a-zA-Z0-9-]+\\.trycloudflare\\.com", line)
            if match:
                print("予備の URL（人に渡さない）:", match.group(0))
                break
'''

WATCH = '''# このセルは動き続ける。生成していない時間が IDLE_MINUTES 分続くか、MAX_HOURS 時間を超えたら、ランタイムを止める。
# 手で止めたいときは、このセルの停止ボタンを押す（その場合もランタイムを止める）。
reason = ""
last_active = time.time()
last_report = 0.0
done = 0
api_errors = 0
MAX_API_ERRORS = 10  # 連続して応答がない場合（約 5 分）も安全のため止める
try:
    while True:
        time.sleep(30)
        now = time.time()
        if server.poll() is not None:
            reason = "ComfyUI が止まりました（メモリ不足の可能性があります）"
            if os.path.exists(LOG):
                with open(LOG, errors="replace") as fh:
                    print("".join(fh.readlines()[-40:]))
            break
        busy = 0
        finished = done
        try:
            queue = api("/queue")
            busy = len(queue.get("queue_running", [])) + len(queue.get("queue_pending", []))
            finished = len(api("/history"))
            api_errors = 0
        except Exception as exc:
            api_errors += 1
            print(f"  注意: ComfyUI の状態確認に失敗しました（{api_errors}/{MAX_API_ERRORS}: {exc}）")
            if api_errors >= MAX_API_ERRORS:
                reason = f"ComfyUI の応答が {MAX_API_ERRORS} 回連続で途絶えました"
                break
        else:
            if busy or finished != done:
                last_active, done = now, finished
        idle = (now - last_active) / 60
        hours = (now - STARTED) / 3600
        if now - last_report >= 300:
            last_report = now
            state = f"生成中（待ち {busy} 件）" if busy else f"待機中（あと {max(0, IDLE_MINUTES - idle):.0f} 分で停止）"
            print(f"  起動から {hours * 60:4.0f} 分 / 完了 {finished} 本 / {state}")
        if hours >= MAX_HOURS:
            reason = f"起動から {MAX_HOURS} 時間を超えました"
            break
        if idle >= IDLE_MINUTES:
            reason = f"{IDLE_MINUTES} 分間、何も生成していません"
            break
except KeyboardInterrupt:
    reason = "手で止めました"

videos = sorted(glob.glob(f"{OUTPUT_DIR}/**/*.mp4", recursive=True), key=os.path.getmtime)
print(f"\\nできた動画: {len(videos)} 本" + (f"（{OUTPUT_DIR}）" if videos else ""))
for path in videos[-10:]:
    print("  ", os.path.relpath(path, OUTPUT_DIR), f"{os.path.getsize(path) / 2**20:.1f} MB", f"-> {path}")
if videos and not USE_DRIVE:
    print("ローカルへ直接持ち帰る例（Colab CLI）: colab download -s <セッション名> " + videos[-1] + " ./")
print("右上の「リソース」でユニットの残数を確かめてください（始める前との差が、今回の消費）。")
stop_runtime(reason)
'''

USAGE = """## 使い方（ComfyUI の画面）

1. 左の「ワークフロー」から制御レベル（A〜D）に合う高画質版を開く：
   - **レベル A（風景・群衆など）**: **`H3_t2v_高画質`**（プロンプトのみ）
   - **レベル B（人物・衣装・歌）**: **`H3_r2v_高画質`**（セル 0 で `DOWNLOAD_REF2V = True`、`refs/` のバストアップを使用）
   - **レベル C（始点＋終点／途中コマ固定）**: 始点＋終点は **`H3_i2v_高画質`**、途中も固定するなら **`H3_multiframe_reference_高画質`**（`DOWNLOAD_REF2V = True`。24fps で秒×24 がフレーム番号、5 秒なら 124 フレーム以内。ガイド画像は `<Picture N>` にも渡す）
   - **レベル D（カメラ軌道・体の動きを画で制御）**: セル 0 で `DOWNLOAD_CONTROLNET = True`。Blender などで書き出した深度・線画・ポーズは **`H3_fun_controlnet_guide_高画質`** の `Load Video` で選ぶ。SDPose で実写からポーズを抽出する場合は **`H3_fun_controlnet_union_高画質`** を使い、公式手順にある SDPose 本体と人物検出器の2モデルを別途用意する。
   - ガイド版は動画のフレーム数を生成尺に使う。ガイドを 24 fps・17n+5 フレーム（124、141 など）、出力と同じ縦横比にし、`strength = 1.0` から比較する。動きがずれるときだけ強度や制御方法を見直す。
2. プロンプトは **MiniMax H3 公式の 3 ブロック形式**で書くと、画質・顔の一致・音の同期が大きく安定する（短い 1 文だけだと崩れやすい）：
   ```text
   integrated_multimodal_description: [Shot 1] （場面全体・<Picture 1> の人物や動き・カメラの動き。セリフや歌は <d>[Japanese] せりふ</d> で囲む）

   overall_soundscape: （環境音・歓声・楽器の生音などを英語で 1〜3 文。無音なら N/A）
   non_diegetic_music: （映像の外から流れる BGM。ライブ演奏など現場音だけなら N/A）
   ```
   - 画面に文字を出したいときだけ `"文字"` と二重引用符で囲み、話し声・歌は `<d>[Japanese] ... </d>` を使う。
   - 顔が画面内で小さすぎると溶けやすいため、主役ショットはバストアップ〜ミディアムショット中心にする。
   - 同じ人物のカットには、現場の髪型・衣装・照明を揃えた正面と斜めの参照を入れる。両目の視線先と、息継ぎなどで両目が短く閉じて開く時刻を演出に書く。
   - 同じ場面の継ぎ目を合わせる必要がある場合は、レベル C の `MiniMaxH3AddGuide` で、前カットの確認済みのコマを次の開始（フレーム 0）に使う。本人の参照も保持し、持ち帰り後に `bin/studio review` と `bin/studio inspect VIDEO --at SECONDS` で継ぎ目と目元を確認する。
3. 長さ（duration）は 5 秒前後、ステップ数は 20〜25、**turbo_mode はオフのまま**にする（構図の下見だけ Turbo を使う手はある）。
4. 右上の「実行」を押す。`USE_DRIVE = True` の場合はドライブの作業フォルダ `Colab Notebooks/Live3D_work/projects/<PROJECT_PATH>/clips`（`PROJECT_PATH` が空なら `test/clips`）に保存する。ローカル限定案件はセル0で `USE_DRIVE = False` にし、`/content/ComfyUI/output/` 配下から Mac に持ち帰る。
5. 次のカットを続けて生成する間は同じランタイムを使う。予定分の保存や持ち帰りを確認したら、すぐ下の「5. 見張り」セルの停止ボタンを押すか、「ランタイム → ランタイムを接続解除して削除」で止める。

うまくいかないとき:

- **画面が開かない・403 が出る**: ブラウザのアカウントが Colab と同じか確かめる。だめなら設定の `USE_CLOUDFLARE = True` で予備の URL を使う。
- **モデルが見つからないと出る**: ワークフローのローダーで、ファイル名を選び直す（R2V を使うときは `DOWNLOAD_REF2V = True` を確認）。
- **メモリ不足で止まる**: 解像度を 0.4 メガピクセルに下げるか、長さを短くする。
"""


def notebook() -> dict:
    def code(src: str) -> dict:
        return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": src.strip("\n")}

    def text(src: str) -> dict:
        return {"cell_type": "markdown", "metadata": {}, "source": src.strip("\n")}

    cells = [
        text(HEADER),
        text("## 0. 設定と環境の確認\n\nG4・A100・L4 のいずれでもないときや、ディスクが足りないときは、ここで止まる。"),
        code(SETUP),
        text("## 1. ComfyUI を入れる\n\n公式の ComfyUI だけを入れる。追加ノードは入れない（MiniMax H3 は本体が対応している）。"),
        code(INSTALL),
        text("## 2. 保存先とモデルを用意する\n\nGoogle ドライブに接続し（許可を求められる）、モデル（約 46GB）をランタイムに取得する。ドライブに置くのは、動画とワークフローだけ。"),
        code(MODELS),
        text("## 3. 高画質のワークフローを用意する\n\n公式テンプレートを写し、解像度を 1344×768 相当に上げた版を作る。"),
        code(PATCH),
        code(WORKFLOWS),
        text("## 4. ComfyUI を起動する\n\n「▶ ComfyUI を開く」を押すと、新しいタブで画面が開く。"),
        code(LAUNCH),
        text(USAGE),
        text("## 5. 見張り（自動停止）"),
        code(WATCH),
    ]
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "A100"}, "kernelspec": {"display_name": "Python 3", "name": "python3"}},
        "cells": cells,
    }


def check() -> None:
    for name in ("SETUP", "INSTALL", "MODELS", "PATCH", "WORKFLOWS", "LAUNCH", "WATCH"):
        ast.parse(globals()[name])
    ns: dict = {}
    exec(PATCH, ns)
    # 公式テンプレートに似せた形（上位のノードと、サブグラフの中のノード）
    workflow = {
        "nodes": [
            {"id": 115, "type": "ResolutionSelector", "widgets_values": ["16:9 (Widescreen)", 0.4, 32]},
            {"id": 140, "type": "79dd8a95", "widgets_values": ["プロンプト", 1344, 768, 5, False, 8]},
        ],
        "definitions": {
            "subgraphs": [
                {
                    "nodes": [
                        {"id": 1, "type": "VAELoader", "widgets_values": ["minimax_h3_video_vae_int8_convrot.safetensors"], "properties": {"models": [{"name": "minimax_h3_video_vae_int8_convrot.safetensors", "url": "https://example.com/minimax_h3_video_vae_int8_convrot.safetensors"}]}},
                        {"id": 2, "type": "VAELoader", "widgets_values": ["minimax_h3_audio_vae_fp32.safetensors"]},
                        {"id": 3, "type": "UNETLoader", "widgets_values": ["minimax_h3_fl2va_pruned_int8_convrot.safetensors", "default"]},
                    ]
                }
            ]
        },
    }
    notes = ns["make_quality"](workflow)
    assert workflow["nodes"][0]["widgets_values"] == ["16:9 (Widescreen)", 0.98, 32], workflow["nodes"][0]
    assert workflow["nodes"][1]["widgets_values"][1:3] == [1344, 768], "他のノードの数値は触らない"
    sub = workflow["definitions"]["subgraphs"][0]["nodes"]
    assert sub[0]["widgets_values"] == ["minimax_h3_video_vae_fp16.safetensors"]
    assert sub[0]["properties"]["models"][0]["name"] == "minimax_h3_video_vae_fp16.safetensors"
    assert sub[0]["properties"]["models"][0]["url"].endswith("minimax_h3_video_vae_fp16.safetensors")
    assert sub[1]["widgets_values"] == ["minimax_h3_audio_vae_fp32.safetensors"], "音の復元は変えない"
    assert sub[2]["widgets_values"][0] == "minimax_h3_fl2va_pruned_int8_convrot.safetensors"
    assert len(notes) == 2, notes
    assert ns["make_quality"](workflow) == [], "2回目は何も変えない"
    plain = {"nodes": [{"type": "ResolutionSelector", "widgets_values": ["16:9", 0.4, 32]}, {"type": "VAELoader", "widgets_values": ["minimax_h3_video_vae_int8_convrot.safetensors"]}]}
    assert len(ns["make_quality"](plain, fp16_vae=False)) == 1 and plain["nodes"][1]["widgets_values"][0].endswith("int8_convrot.safetensors")
    assert ns["make_quality"]({"nodes": [{"type": "KSampler", "widgets_values": [0.4]}]}) == [], "形が違うときは変えずに空を返す"
    book = notebook()
    assert sum(cell["cell_type"] == "code" for cell in book["cells"]) == 7
    assert "runtime.unassign()" in SETUP and "stop_runtime(reason)" in WATCH, "最後に必ずランタイムを止める"
    assert "web.RouteDef.register" in LAUNCH and "/userdata/{file:.+}" in LAUNCH, "Colab プロキシの %2F 展開による 404 対策を含む"
    assert "--input-directory" in LAUNCH and "INPUT_DIR" in MODELS, "参照素材フォルダをドライブ連携する"
    assert 'DRIVE_DIR = "Colab Notebooks/Live3D_work"' in SETUP and "/projects/" in MODELS and "/workflows/video" in MODELS, "作業用フォルダ（Colab Notebooks/Live3D_work）へ分離されている"
    assert "DOWNLOAD_CONTROLNET = False" in SETUP and "DOWNLOAD_CONTROLNET" in MODELS, "レベル D 用の ControlNet 取得フラグを含む"
    assert "video_minimax_h3_multiframe_reference.json" in WORKFLOWS and "video_minimax_h3_fun_controlnet_union.json" in WORKFLOWS, "レベル C/D の予備テンプレートを含む"
    # Add Guide 系のフレーム番号を make_quality が書き換えないことを確認
    guide_wf = {"nodes": [{"type": "ResolutionSelector", "widgets_values": ["16:9", 0.4, 32]}, {"type": "MiniMaxH3AddGuide", "widgets_values": [36, 1.0]}]}
    ns["make_quality"](guide_wf)
    assert guide_wf["nodes"][1]["widgets_values"] == [36, 1.0], "Add Guide のフレーム番号は触らない"

    guide_template = {
        "nodes": [
            {"id": 1, "type": "GetVideoComponents", "mode": 4, "outputs": [{"type": "IMAGE", "links": [10]}]},
            {"id": 2, "type": "GetImageSize", "mode": 4, "inputs": [{"name": "image", "link": 10}], "outputs": [{"name": "batch_size", "links": []}]},
            {"id": 3, "type": "pose-subgraph", "outputs": [{"type": "IMAGE", "links": [11]}]},
            {"id": 4, "type": "PreviewImage", "inputs": [{"name": "images", "link": 11}], "outputs": [{"type": "IMAGE", "links": [12]}]},
            {"id": 5, "type": "MiniMaxH3FunControlNetApply", "inputs": [{"name": "control_video", "link": 12}]},
            {"id": 6, "type": "ComfyMathExpression", "outputs": [{"type": "INT", "links": [13]}]},
            {"id": 7, "type": "MiniMaxH3ReferenceToVideo", "inputs": [{"name": "length", "link": 13}]},
        ],
        "links": [[10, 1, 0, 2, 0, "IMAGE"], [11, 3, 0, 4, 0, "IMAGE"], [12, 4, 0, 5, 0, "IMAGE"], [13, 6, 0, 7, 0, "INT"]],
        "definitions": {"subgraphs": [{"id": "pose-subgraph", "nodes": [{"type": "SDPoseKeypointExtractor"}]}]},
    }
    assert ns["connect_preprocessed_guide"](guide_template)
    assert guide_template["links"] == [[10, 1, 0, 2, 0, "IMAGE"], [12, 1, 0, 5, 0, "IMAGE"], [13, 2, 0, 7, 0, "INT"]]
    assert all(node["mode"] == 0 for node in guide_template["nodes"] if node["id"] in (1, 2))
    assert not guide_template["definitions"]["subgraphs"]

    # WATCH セルの安全停止シミュレーション（API 連続エラー時・アイドル超過時・最大時間超過時）
    class _FakeServer:
        def poll(self):
            return None

    class _FakeTime:
        def __init__(self, step=30.0):
            self.now = 1000.0
            self.step = step

        def time(self):
            return self.now

        def sleep(self, sec):
            self.now += self.step

    def two_jobs(path):
        tick = (ft.now - start) // 30
        if path == "/queue":
            return {"queue_running": [1] if tick in (1, 2, 5, 6) else []}
        return {n: {} for n in range(int(tick >= 3) + int(tick >= 7))}

    for label, api_fn, step, expect in (
        ("api_error", lambda _p: (_ for _ in ()).throw(RuntimeError("timeout")), 30.0, "連続"),
        ("idle", lambda p: {"queue_running": [], "queue_pending": []} if p == "/queue" else {}, 600.0, "何も生成していません"),
        ("max_hours", lambda p: {"queue_running": [1], "queue_pending": []} if p == "/queue" else {}, 3600.0, "超えました"),
        ("same_session", two_jobs, 30.0, "何も生成していません"),
    ):
        stopped: list[str] = []
        ft = _FakeTime(step=step)
        start = ft.now
        env = {
            "time": ft,
            "os": __import__("os"),
            "glob": __import__("glob"),
            "server": _FakeServer(),
            "api": api_fn,
            "STARTED": start,
            "IDLE_MINUTES": 20,
            "MAX_HOURS": 3,
            "OUTPUT_DIR": "/nonexistent_live3d_test",
            "LOG": "/nonexistent_live3d_log",
            "stop_runtime": lambda r: stopped.append(r),
            "print": lambda *a, **k: None,
        }
        exec(WATCH, env)
        assert len(stopped) == 1 and expect in stopped[0], f"{label}: {stopped}"
        if label == "same_session":
            assert ft.now == start + 7 * 30 + 20 * 60, "2 本目の完了から無操作時間を数える"

    print("検査: すべて通過")


if __name__ == "__main__":
    check()
    if "--check" not in sys.argv:
        OUT.write_text(json.dumps(notebook(), ensure_ascii=False, indent=1), encoding="utf-8")
        print("書き出し:", OUT)
