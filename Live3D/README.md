# Live3D

**Google Colab 上の ComfyUI + MiniMax-H3 で高画質動画を生成し、手元の Windows または Mac で 1 本の動画にまとめる**ための制作環境です。

GakuyaWorks で運用するときは、[Voice](../Voice/README.md) に声と動画ごとの台詞素材を、[Colab](../Colab/README.md) に共通の起動手順を置きます。映像の案件名は両側で `区分/動画名` にそろえます。

- **動画生成（Colab）**: [colab/comfy_minimax_h3.ipynb](colab/comfy_minimax_h3.ipynb) を使い、A100（または L4）GPU 上で公式 ComfyUI + MiniMax-H3 の高画質ワークフローを実行する。
- **編集・仕上げ・検査（ローカル）**: `projects/<名前>/project.toml` にショット構成を書き、`bin/studio`（Windows では `bin\studio.cmd`）で生成済み動画（`clip`）や静止画（`image`）を結合・音付け・自動品質検査（QC）・レビュー用パッケージ化する。

ローカルの編集に必要なのは **ffmpeg・ffprobe・Python 3.11 以上** です（話し声は Colab の Irodori-TTS または Drama 3、歌は Colab の YuE2 または手元の WAV を使用）。

## 1. 動画生成（ComfyUI + MiniMax-H3 on Google Colab）

- `colab/comfy_minimax_h3.ipynb` … Colab で開いて実行する動画用ノートブック。
- `colab/voice_irodori.ipynb` … 日本語のセリフ・ナレーション。声と演技を試聴し、採用テイクを 48 kHz WAV で持ち帰る。
- `colab/voice_drama3.ipynb` … 話し声（G4、Fish Audio Drama 3 日本語版）。出力 wav はショットの `narration_src` に書く。
- [`colab/music_yue2.ipynb`](colab/music_yue2.ipynb) … 日本語の歌（L4、A100 または G4）。試聴で選んだ WAV を `[audio] bgm` に指定する。
- [`colab/music_minimax3.ipynb`](colab/music_minimax3.ipynb) … MiniMax Music 3 の比較用ノート（A100 または G4）。
- `colab/make_notebook.py` … 動画ノートの元。直すときはこちらを編集し、`python3 colab/make_notebook.py` で検査・書き出しする（`--check` で検査のみ）。
- `colab/make_audio_notebooks.py` … 話し声と歌のノートの元。同じく `python3 colab/make_audio_notebooks.py`。
- **`colab` CLI（`google-colab-cli`）連携**: ローカルに `colab` CLI が入っている場合は、ブラウザのセッション切れやダウンロード制限を避けてターミナルから残ユニット確認（`colab usage`）・参照画像送信（`colab upload`）・生成動画の直接持ち帰り（`colab download`）・確実停止（`colab stop`）まで行えます（詳細は [.agents/skills/colab-operator/SKILL.md](.agents/skills/colab-operator/SKILL.md)）。

### 手順

1. Colab で右上のアカウントが利用したい Google アカウント（Google Pro 等のサブスク加入済み）であることを確認する。
2. 「ランタイム → ランタイムのタイプを変更」で **G4 または A100 GPU**（空きがなければ **L4**）を選ぶ（T4 では動かない）。
3. 右上の「リソース」で、**残りのコンピューティング ユニット**と消費レートを確認する。
4. セル0で保存先を選ぶ。ローカル限定案件は `USE_DRIVE = False` にする。セルを上から実行し、「4. ComfyUI を起動する」の **「▶ ComfyUI を開く」** を押す。
5. 左の「ワークフロー」から制御レベルに合う高画質版を開いて生成する：
   - **A（風景・群衆）**: `H3_t2v_高画質`
   - **B（人物・衣装・歌）**: `H3_r2v_高画質`（`DOWNLOAD_REF2V = True`）
   - **C（始点＋終点／途中コマ固定）**: `H3_i2v_高画質` / `H3_multiframe_reference_高画質`（`DOWNLOAD_REF2V = True`）
   - **D（深度・線画・ポーズ動画制御）**: `H3_fun_controlnet_guide_高画質`（`DOWNLOAD_CONTROLNET = True`）。実写から SDPose でポーズを抽出する場合は、公式手順の追加モデルを準備し `H3_fun_controlnet_union_高画質` を使う。
6. ドライブを使う案件は、生成クリップを `Colab Notebooks/Live3D_work/projects/<PROJECT_PATH>/clips` に保存する。完成動画（`-q final`）は **`本多ミュージアム / 本番動画 or 検証動画 / <案件・企画フォルダ> / YYYYMMDD_<動画名>.mp4`** へ保存する。ローカル限定案件は Colab の `/content/ComfyUI/output/` 配下からクリップを直接持ち帰り、手元の PC で書き出す。
7. 同じ案件で続けて生成する間はランタイムを維持し、予定分を保存してから「接続解除して削除」する。最後の監視セルは無操作20分・起動3時間・API応答不能時に自動停止する。

### 方針・安全策（課金防止・画質優先）

- **追加課金しない**: プランに付属するコンピューティング ユニットの範囲内だけを使う。Pay As You Go（追加購入）や上位プラン変更には進まない。使わないときは必ずランタイムを接続解除して削除する。
- **自動停止ガード**: 準備の途中失敗時（`@guarded`）、無操作 20 分、起動から 3 時間経過、または ComfyUI API が 10 回連続（約 5 分）応答不能になった場合、`runtime.unassign()` でランタイムを自動停止する。
- **画質優先設定**: 標準解像度は横 1344×768、縦 768×1344。セル0の `OUTPUT_ASPECT` を揃える。長さ5秒前後、20〜25ステップ、Turboオフ、fp16 Video VAE（`HIGH_PRECISION_VAE = True`）で、キャッシュ／高速化追加ノードは使用しない。
- **構成**: 公式 ComfyUI 本体 + Comfy-Org 配布モデル + 公式テンプレートのみ使用。モデルは毎回ランタイム側に取得し、ドライブには出力動画とワークフローだけを残す。
- **アクセス保護**: 既定では Colab 内蔵プロキシ（`serve_kernel_port_as_window`）で開くため、自分の Google アカウントでログインしたブラウザからのみアクセス可能。
- **ライセンス（MiniMax H3 Community License）**: 日本は対象地域（EU・英国・韓国・米国では使用不可）。公開時は AI 生成であることを明示する。商用利用の条件は利用前に原文を確認する。

構成の参考: [kjranyone/colab-comfy-a100-template](https://github.com/kjranyone/colab-comfy-a100-template)、[dseditor/minimax-h3-colab](https://github.com/dseditor/minimax-h3-colab)、[ComfyUI 公式手順](https://docs.comfy.org/tutorials/video/minimax/minimax-h3)（前の 2 つはライセンス表記がないためコードは写していません）。

### Blender で動きを決めて H3 に渡す

寄り・回り込み・切り返しなど、カメラの軌道と背景の動きが重要なカットは Blender か `bin/blockout` で先に確認します。Blender では動き出し、緩急、停止位置までキーフレームで決めます。24 fps、出力と同じ縦横比で、1カットを124フレーム（約5.17秒）から試します。振付や手足の位置が優先ならポーズ動画を使い、顔や衣装は参照画像で指定します。

カメラを設定した `.blend` から、下のコマンドで前方を白、遠方を黒に固定した深度動画を書き出せます。`--near` と `--far` はシーン内の距離に合わせ、全フレームで同じ値にします。元の `.blend` は保存せず、深度動画は無音で出力します。Blender 4.5 LTS と FFmpeg を使います。

```bash
"/Applications/Blender.app/Contents/MacOS/Blender" --background shot.blend \
  --python-exit-code 1 --python tools/blender_h3_depth.py -- \
  --near 3 --far 13 --frames 124 --out shot_depth.mp4
```

#### Colab で深度動画を書き出す

カメラやキーフレームは Blender の GUI で調整し、書き出しを Colab に任せられます。シーンを 24 fps・Cycles の CPU レンダーに設定し、テクスチャなどの外部素材をパックした `.blend` を用意します。深度ガイドだけを作る場合は、短い範囲で CPU ランタイムから試せます。GPU を使う場合は、追加購入せず、接続前に残ユニットと利用可能な GPU を確認します。

Colab に `.blend` と [深度書き出しスクリプト](tools/blender_h3_depth.py) をアップロードします。次のセルは `.blend` の名前を `shot.blend` とした例です。`--near`、`--far` とフレーム数はシーンに合わせます。

```bash
%%bash
set -euo pipefail
cd /content
test -f shot.blend
test -f blender_h3_depth.py
blender_version=4.5.17
blender_dir="blender-${blender_version}-linux-x64"
if [ ! -x "$blender_dir/blender" ]; then
  curl -fsSL --retry 3 "https://download.blender.org/release/Blender4.5/$blender_dir.tar.xz" -o "$blender_dir.tar.xz"
  tar -xf "$blender_dir.tar.xz"
fi
if ! command -v ffmpeg >/dev/null; then
  apt-get -qq update
  apt-get -qq install -y ffmpeg
fi
"./$blender_dir/blender" --background shot.blend \
  --python-exit-code 1 --python blender_h3_depth.py -- \
  --near 3 --far 13 --frames 124 --out shot_depth.mp4
```

左のファイル一覧から `shot_depth.mp4` をダウンロードします。同じランタイムで ComfyUI を使う場合は、深度ガイドを `/content/ComfyUI/input/` に置けます。作業分を保存したらランタイムを接続解除して削除します。

Colab セル0で `DOWNLOAD_CONTROLNET = True` を選び、`H3_fun_controlnet_guide_高画質` に深度動画を読み込みます。生成尺はガイドのフレーム数に連動します。ガイドは24 fps・17n+5フレームに揃え、強度1.0から始めます。ガイドなし版と比べる場合は、シード・参照画像・プロンプト・出力設定を揃え、動きの始まりと止まり、背景の視差、被写体の形や質感を見比べます。[ComfyUI 公式 ControlNet の手順](https://docs.comfy.org/tutorials/video/minimax/minimax-h3-fun-controlnet) · [3DプリビズをH3へのガイドに使うX投稿](https://x.com/cocktailpeanut/status/2112931544390123985)

2026年11月29日に、Colab G4・ComfyUI 0.46.0・H3 Ref2VA・1344×768・124フレーム・20ステップ・Turboオフで、静物に回り込むショットを比較しました。ガイドなしは190秒、深度ガイドありは220秒でした。ガイドありは冒頭と末尾の静止に近づき、移動中の柱の位置もBlenderの計画に近づきました。台座の材質には差が出ました。顔・振付・口パクへの効果は個別に検証します。

### Windows で Colab CLI を使う

Windows では WSL の Ubuntu に入れた `google-colab-cli` を、PowerShell から `bin\colab-wsl.cmd` で呼び出します。認証には Google Cloud CLI の Application Default Credentials（ADC）を使います。`Live3D/` で実行します。[Google Colab CLI の公式手順](https://github.com/googlecolab/google-colab-cli#global-options)

```powershell
.\bin\colab-wsl.cmd version
.\bin\colab-wsl.cmd --login
.\bin\colab-wsl.cmd usage
.\bin\colab-wsl.cmd sessions
```

`--login` は初回セットアップやアカウントの切り替え時に実行し、ブラウザで Colab に使うアカウントを選びます。Ubuntu のユーザー領域に Google Cloud CLI を展開した状態（`~/.local/share/google-cloud-sdk/`）が必要です。認証情報は WSL 内の `~/.config/live3d/gcloud/` に保存され、以降のコマンドはキーチェーンの解除なしで実行できます。

#### Windows の標準手順

`usage` と `sessions` で残ユニットと稼働状況を確認します。同じ Google アカウントでブラウザ版 Colab を開き、検証・生成専用のノートブックで G4・A100・L4 のいずれかに接続します。Colab が実際に割り当てた GPU を確認し、PowerShell でその GPU を指定して引き継ぎます。以下は G4 の例です。

```powershell
.\bin\colab-wsl.cmd sessions
.\bin\colab-wsl.cmd attach -s live3d --gpu G4
.\bin\colab-wsl.cmd status -s live3d
```

`attach` は、ブラウザで自分が確保したランタイムを Windows 用ラッパーに登録します。Colab に複数のランタイムがある場合は、`sessions` に表示される対象の識別子を `--endpoint` で指定します。転送・実行・持ち帰りでは `upload`、`exec`、`download` に同じ `-s live3d` を付けます。ファイルはリポジトリからの相対パス（`projects/…`）か WSL の絶対パス（`/mnt/c/…`）で指定します。

```powershell
.\bin\colab-wsl.cmd stop -s live3d
.\bin\colab-wsl.cmd sessions
```

生成物を持ち帰ったら、`stop` で自分のランタイムを終了し、`sessions` で消えたことを確認してから、ブラウザの検証用タブを閉じます。

#### CLI の新規割り当てで確認した事象

2026年11月30日に、Ubuntu のキーチェーンをロックした状態で `usage` と `sessions` が通ることを確認しました。L4・A100・G4 の割り当て要求はそれぞれ約30秒で HTTP `503` を返しました。Windows から直接 HTTPS で送った L4 の割り当て要求でも同じ応答を確認しました。応答から割り当て失敗の理由は特定できませんでした。

同日の比較では、両端末で Colab CLI 0.8.0 と標準メモリの L4 を指定しました。Windows は `503`、Mac はスクリプトの実行とセッション停止まで完了しました。両方の検証開始時点で残りは 2,518.24 CU、稼働中のセッションは 0 件でした。ログ上の開始時刻には約7秒の差がありました。後の確認では Windows の時計が Google NTP より約62秒進んでいたため、両試行の実際の時刻差は未確定です。

Windows 内で標準 OAuth と ADC を同じ Google アカウントで比較したところ、両方とも L4 の割り当てが約31秒で `503` になりました。どちらの試行後も稼働中のセッションは 0 件でした。

Windows と WSL のシステム時刻を同期した後の再試行でも、Windows から直接送った L4 の割り当て要求と Ubuntu 上の公式 CLI の両方で `503` が再現しました。どちらの試行後も稼働中のセッションは 0 件でした。

同日にブラウザで確保した G4 の専用ランタイムを Windows の WSL2 上の Colab CLI 0.8.0 に引き継ぎました。Blender の深度ガイドをアップロードし、ComfyUI 0.46.0 と MiniMax-H3 で生成し、MP4 と設定・ログをダウンロードしました。持ち帰った深度ガイドは元ファイルと一致し、最後に CLI でランタイムの停止を確認しました。

### Codex から専用セッションで生成する（多摩川 MV の AudioLock 例）

Live3D のルートで `bin/studio check` を実行する。必要な入力だけを案件フォルダから一時フォルダにまとめる。Colab 側の生成スクリプトがアーカイブを `/content` に展開する。

```bash
bin/studio check
project_dir="$PWD/projects/mv/akane-tamagawa"
run_dir="$(mktemp -d -t live3d-tamagawa)"
mkdir -p "$run_dir/ComfyUI/input"
cp "$project_dir/refs/tamagawa_ref_front.jpg" "$project_dir/refs/tamagawa_ref_3q.jpg" "$run_dir/ComfyUI/input/"
cp "$project_dir/audio/source_full.wav" "$run_dir/akane_tamagawa_source_full.wav"
COPYFILE_DISABLE=1 tar -czf "$run_dir/akane_tamagawa_bundle.tar.gz" -C "$run_dir" ComfyUI/input akane_tamagawa_source_full.wav
```

生成の指示を受けたら、Codex 専用のセッション名と CLI 状態ファイルを使う。同じアカウントを併用する場合は残ユニットと既存セッションを確認し、新規割り当ての枠を確保できない場合はその時点で待つ。追加購入は行わない。

```bash
session="live3d-codex-$(basename "$run_dir")"
codex_colab() { colab --config "$run_dir/colab-sessions.json" "$@"; }
codex_colab usage
codex_colab sessions
```

残ユニットと GPU 枠を確認したら専用セッションを新規作成する。作成直後に `sessions` で名前とエンドポイントを控え、以降のアップロード・セットアップ・生成・ダウンロードは必ずこのセッションを指定する。セットアップは Colab 内への依存関係のインストールとモデルの取得を含む。

```bash
codex_colab new -s "$session" --gpu A100 --high-mem
codex_colab sessions
```

```bash
codex_colab exec -s "$session" --timeout 1200 -f colab/cli_scripts/setup_h3_audiolock.py &&
  codex_colab upload -s "$session" "$run_dir/akane_tamagawa_bundle.tar.gz" /content/akane_tamagawa_bundle.tar.gz
```

セットアップから全カットの転送まで同じ専用セッションを使う。次の例は4カットを1回の `exec` で処理する。短い先行確認が必要な場合は `--env ONLY_SHOTS=tama_01_walk` を付け、同じセッションで残りのカットを指定して続ける。

```bash
codex_colab exec -s "$session" --timeout 1200 \
  -f colab/cli_scripts/run_akane_tamagawa_h3_audiolock.py
mkdir -p "$run_dir/clips"
for shot in tama_01_walk tama_02_river tama_03_feel tama_04_finale; do
  clip="$run_dir/clips/$shot.mp4"
  codex_colab download -s "$session" "/content/akane_tamagawa_out/$shot.mp4" "$clip" || break
done
```

予定したファイルが揃い、開けることを確認できたら `codex_colab stop -s "$session"` で停止する。長いレビュー待ち、中断、復旧できないエラーのときも自分のセッションを停止する。`codex_colab sessions` で対象セッションだけが消えたことを確認し、転送済みのファイルをローカルで検品する。セッションを使い回すことで、カットごとにモデルを取り直す時間とユニットを節約できる。[Google Colab のランタイム仕様](https://research.google.com/colaboratory/faq.html?hl=ja)

4 カットを検品し、採用したクリップを `$project_dir/clips/` に反映して `bin/studio build mv/akane-tamagawa -q final` で仕上げる。完成動画と品質検査結果は `output/mv/akane-tamagawa/final/` に保存する。この案件の納品はローカルで完結する。

採用版の `tama_02_river` と `tama_04_finale` は [Round 2 スクリプト](colab/cli_scripts/run_akane_tamagawa_r2_fix2.py)で差し替えた。参照画像と対象カットは[案件の企画書](projects/mv/akane-tamagawa/brief.md)に記録している。

### 日本語のセリフ・ナレーション（Google AI Ultra）

[Irodori-TTS ノートブック](colab/voice_irodori.ipynb)を音声用の Colab ランタイムで開く。**Google AI Ultra に付属する Colab ユニットの範囲で運用する。** 実行前に「リソース」で残ユニット、消費レート、GPU の空きを確認し、プラン内に収まる場合に進む。追加購入、従量課金、外部の音声生成 API は使用しない。モデルと依存関係の取得、合成は専用ランタイム内で行う。[Google の Colab プラン案内](https://developers.googleblog.com/colab-is-now-part-of-your-google-ai-plan/)

| 候補 | 日本語の制作での使いどころ | モデルの利用条件・試聴 |
|---|---|---|
| Irodori-TTS v4-Large | 既定の `large`。声色や話し方を文章で指定する。作者の評価では従来の v4-Small より記述への追従度が高かった | [モデルカード・Gemma 利用条件](https://huggingface.co/Aratako/Irodori-TTS-v4-Large)、[作者の試聴デモ](https://huggingface.co/spaces/Aratako/Irodori-TTS-v4-Large-Demo) |
| Irodori-TTS v4.1-Small | `small` で切り替える。共通の常用漢字ベンチマークでは読み正解率が 93.42%（Large は 92.80%）。固有名詞や数字を含む原稿の比較にも使う | [モデルカード・MIT](https://huggingface.co/Aratako/Irodori-TTS-v4.1-Small)、[比較表](https://huggingface.co/Aratako/Irodori-TTS-v4-Large#japanese-reading) |
| Drama-3-Japanese | 日本語の演技タグを試す比較候補。既存の [Drama 3 ノート](colab/voice_drama3.ipynb)を使う | [モデルカード・Fish Audio Community License・試聴例](https://huggingface.co/Aratako/Drama-3-Japanese) |
| Qwen3-TTS 1.7B | 多言語案件の参考候補。日本語対応で、VoiceDesign から Base の参照読み上げへつなげられる | [公式実装と試聴](https://github.com/QwenLM/Qwen3-TTS)、[モデルカード・Apache 2.0](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base) |

X の実演投稿も参照した。Colab L4 での Large の公開実測は 1 テイクずつの条件。複数テイクをまとめて作る場合は G4 または A100 を推奨する。L4 の場合は `small`、または `large` の `TAKES = 1` から始める。[X の発声作例](https://x.com/rotejin/status/2104931840234782988)、[Colab での実行報告](https://github.com/shinshin86/irodori-voice-audition#generate-with-several-models---models)

1. `RUN_ID`、声の説明 `VOICE`、試聴用の文章 `VOICE_TEXT`、ショットごとの `LINES` を設定する。設定例から短い原稿で始め、同じ原稿を両モデルで比較する。
2. 非量子化モデルを FP32・40 ステップで実行し、既定で 3 テイクを生成する。気に入った声を `VOICE_TAKE` で固定し、台詞ごとに `direction` を指定して読む。手元の参照 WAV を使う場合は `REFERENCE_WAVS` を設定する。
3. 読み、アクセント、息づかい、間、声の一貫性を聴き比べる。尺が決まっているショットには `max_seconds` を指定し、超過したテイクは採用できない。台詞の末尾まで聞き、固有名詞や数字が崩れたら、読みをかなにして再試行する。
4. `PICKS` で採用テイクを選び、ZIP を持ち帰る。同梱の `audio/narration/<id>.wav` を案件フォルダに置いて `narration_src` に指定し、隣の JSON を元に `assets.toml` に出所を記録する。合成した参照は ZIP の `voice_refs/` から再利用できる。
5. ダウンロード後に停止セルを実行する。中断時も音声用ランタイムだけを停止し、セッション管理で終了を確認する。

### 日本語の歌・MVの音源（YuE2）

歌い回しや余韻を重視する日本語曲は [YuE2 ノートブック](colab/music_yue2.ipynb)から始める。非量子化 YuE2 3B で楽譜、歌声、伴奏を作る。Google AI Ultra の残ユニットを確認し、音声専用の L4、A100 または G4 で実行する。

1. `SONG_ID`、`STYLE`、`LYRICS` を設定する。歌詞はひらがなにし、語ごとの空白と `[Verse]`・`[Chorus]` などの区切りを入れる。曲調にはサビでの変化と最後の余韻を書く。[日本語曲の公開作例](https://x.com/zasuko_michiksa/status/2125504688158326966)
2. 同じ歌詞で既定の3テイクを試聴する。比較用 WAV はゲインを調整し、目標を −17 LUFS、上限を −1 dBTP とする。音節や語尾、息継ぎ、サビ、曲の終わり方を確認して採用する。尺と BPM はモデルへの指定値と実際の出力がずれることがあるため、MV には採用した音源の実尺と拍を使う。
3. `PICK` で選んだ ZIP の `audio/songs/` を案件フォルダに展開する。WAV を `[audio]` の `bgm` に指定し、映像に焼き付いた生成音を消すショットは `keep_audio = false` にする。JSON と楽譜も保存し、生成元を `assets.toml` に記録する。
4. 転送完了後に音声用ランタイムを停止する。会社として商用利用する場合は、事前に権利者へ利用条件を確認する。[YuE2 モデル利用条件](https://github.com/multimodal-art-projection/YuE/blob/main/MODEL_LICENSE)

#### 実機で確認した歌の範囲

- 同じ日本語歌詞で、Colab L4 の YuE2 は約58秒、MiniMax Music 3 は55秒指定で約36秒を出力した。いずれも1テイクの結果で、尺と日本語の読みは採用前に各テイクで確認する。
- YuE2の高音域検証では、最高音E7を含む譜面を入力した。分離した歌声で安定して測れた最高音は全編がC6、終盤テイクがD6。譜面を渡した場合も、採用するテイクの音高は実音で確認する。
- 生成音源・参照素材・検証録音はローカルの案件フォルダまたは `output/voice-validation/` に保管する。Gitではノートブックと制作手順を管理する。

### X の公開投稿を制作調査に使う

URL が分かっている公開投稿は、X 公式の埋め込み用インターフェースから取得できます。ログインや API キーは不要です。本文、投稿者、日付表示、投稿内リンクが JSON で返ります。[X の埋め込み案内](https://help.x.com/ja/using-x/how-to-embed-a-post)

```bash
bin/studio x-post 'https://x.com/rotejin/status/2104931840234782988'
```

キーワードで探すときは Yahoo!リアルタイム検索やウェブ検索で投稿を見つけ、元の投稿 URL をこのコマンドに渡します。検索結果があっても埋め込みを取得できない場合は、元の投稿を確認できたかどうかを記録します。長文は埋め込みで省略される場合があり、添付の画像や動画はリンクから確認します。[Yahoo!リアルタイム検索](https://search.yahoo.co.jp/realtime)

## 2. 動画の組み立て・仕上げ（ローカル `bin/studio`）

Colab から持ち帰った動画（`clip`）や静止画（`image`）を `projects/<名前>/` に置き、`project.toml` で 1 本の動画にまとめます。

Windows で `ffmpeg` と `ffprobe` が見つからない場合は、PowerShell で `winget install --id Gyan.FFmpeg.Essentials --exact --source winget --scope user` を実行し、ターミナルを開き直します。`python --version` で Python 3.11 以上を確認し、Live3D のルートから次のように実行します。

```powershell
.\bin\studio.cmd check
.\bin\studio.cmd list
.\bin\studio.cmd build live/my-video
.\bin\studio.cmd build live/my-video -q final
```

Windows ではナレーションを WAV で用意し、ショットの `narration_src` に指定します。既存案件の `refs/`、`clips/`、`audio/` といった素材は Git 管理外なので、元の作業環境から `project.toml` に記載されたパスに戻します。

| 方式（backend） | 内容 | 向くもの |
|---|---|---|
| `clip` | 既存の動画ファイルを取り込む（クロップ・尺合わせ） | Colab（MiniMax-H3）で生成した動画、実写 |
| `image` | 静止画を動画にする（`zoom` でゆっくり寄り／引き） | タイトル画像、静止画カット |

### Windows での実機検証（2026年11月30日）

静物1カットで、Blender 4.5.17 の深度書き出し、ブラウザ版 Colab の L4 上での ComfyUI 0.46.0 と MiniMax-H3 Fun ControlNet Union による生成、Windows での最終書き出しまで確認しました。深度ガイドは Colab と Windows 上の Ubuntu（WSL）で書き出しました。最終 MP4 は 1344×768・24 fps・124コマ（約5.17秒）、48 kHz のステレオ音声付きで、自動 QC の指摘は0件でした。独立レビューは映像の目視と音声計測で 8.6/10 でした。音色の試聴は未確認です。

CLI に引き継いだ G4 で生成した素材も Windows で組み立て、ドラフトの独立レビューで 8.6/10 を確認してから本番を書き出しました。本番も 1344×768・24 fps・124コマ、48 kHz ステレオで、自動 QC の指摘は0件でした。このPCでは完成動画を `output/colab-e2e/windows-stage/output/test/colab-depth-e2e-cli-g4-20261130183522/final/final.mp4` に保存しています。

検証したPCでは、完成動画・QC・レビュー記録を `output/colab-e2e/windows-stage/output/test/colab-depth-e2e/final/` に、生成直後の動画・深度ガイド・ComfyUI の設定とログを `output/colab-e2e/colab-result/` に保存しています。同じ素材で Windows の書き出しをやり直すには、Live3D のルートから次を実行します。

```powershell
Push-Location .\output\colab-e2e\windows-stage
try {
    .\bin\studio.cmd build test/colab-depth-e2e -q final
    if ($LASTEXITCODE -eq 0) {
        .\bin\studio.cmd qc test/colab-depth-e2e -q final
    }
} finally {
    Pop-Location
}
```

フレーム数を照合するときは、`ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=width,height,r_frame_rate,nb_read_frames,duration` の末尾に、生成素材と `final.mp4` のパスを1本ずつ付けて実行します。この検証では、音量調整後の音声が短くなると末尾の1コマが欠けることを確認し、ミックスの音声サンプル数を予定尺にそろえて解消しました。

### コマンド

プロジェクトは **`projects/<ジャンル>/<名前>/`** のようにジャンル別フォルダで管理できます（例: `live/mori-yokohama-arena`、`mv/...`、`cinematic/...`）。

```bash
bin/studio check                               # 必要なツール（ffmpeg / ffprobe / say）の確認
bin/studio list                                # ジャンルごとのプロジェクトとショット一覧
bin/studio new live/my-video                   # テンプレートから新規プロジェクト作成（ジャンル分け）
bin/studio inspect path/to/clip.mp4            # 生成動画1本の仕様確認と6コマ確認シート作成
bin/studio inspect path/to/clip.mp4 --at 21.583 # 指定時刻前後を連続9コマで確認
bin/studio shot live/my-video scene01          # 1ショットだけ取り込み・変換
bin/studio build live/my-video                 # 下書き（半分の解像度）で最後まで結合＋自動QC
bin/studio build live/my-video -q final        # 本番解像度で結合＋仕上げ＋自動QC
bin/studio qc live/my-video                    # 自動の品質検査だけ再実行
bin/studio review live/my-video                # レビュー用の画像シートと依頼文を生成
```

`PROJECT_PATH` のあるノートでは、`PROJECT_PATH = "live/my-video"` を指定すると、Google ドライブの作業用 `Colab Notebooks/Live3D_work/projects/live/my-video/` に素材を整理できます。YuE2 と Irodori の成果物は、ダウンロードした ZIP を案件フォルダに展開します。完成動画の保存先は本番書き出しの手順に従います。

完成動画は `output/<プロジェクト>/<品質>/` に保存します。

- `<作品名>.mp4` … 本番動画。ドラフトのファイル名には `_確認用` が付きます。
- `final_sheet.jpg` … 全体から12コマ抜いた確認用シート
- `mix.wav` … 音声ミックス。本番で `[audio].mix_output` を指定した案件は `Voice/projects/` 内の指定先に保存します。
- `qc.json` と `review/` … 自動検査結果とレビュー資料

`projects/` には元クリップ・参照・編集設定を保管します。字幕入りの中間素材を作る案件は `output/<プロジェクト>/work/` にまとめます。通常の `build` のショット変換は一時ファイルを使い、`studio shot` で個別に出力した場合は `shots/<id>/shot.mp4` に保存します。QCとレビューは完成動画から確認します。

### 品質・音の仕組み

- **自動の品質検査（`qc`）**: 白飛び・黒つぶれ・真っ黒なコマ・静止区間・ナレーションはみ出し・音量（LUFS/ピーク）・素材台帳（`assets.toml` / `assets/manifest.toml`）への記録漏れを検査。
- **仕上げ（`[finish]`）**: ショット間のカット／フェード、共通のコントラスト・彩度・粒状感、冒頭／末尾フェード。
- **音（`[audio]`）**: 音量を -16 LUFS に正規化し、ナレーション中は BGM を自動でダッキング。`narration_src` がなければ macOS の日本語音声で読む。あるときはその WAV を 48 kHz に揃えて使う。歌は `bgm` に採用した WAV を置き、映像に焼き付いた音を消すショットは `keep_audio = false`。
- **レビュー（`review`）**: 画像シートと依頼文を生成し、[AGENTS.md](AGENTS.md) の採点基準に沿って別コンテキストで独立採点。

### 人物の連続性と目元

1. 使う髪型・メイク・衣装・照明を合わせた正面と斜めの参照を用意します。元の本人写真と並べて、目元、頬、顎を先に確認します。同じ服を着た全身参照も、必要な引き画に使います。
2. 同じ場面を分割するときは、継ぎ目で顔の向き・前髪・光・小道具が合うフレームを決めます。ズレが大きい場合は、確認済みの前カットの同時刻のコマを次カットの開始ガイドに使い、本人の参照も毎回入れます。継ぎ目から約1秒先まで再生し、前髪や小道具が途中で切り替わるように見えないか確認します。ガイドを増やす場合は、各画像で顔・光・小道具を揃え、短い同一範囲で効果を比較します。
3. 視線を向ける相手や位置と、その視線を移す時刻を演出表に書きます。顔が見える長い場面では、息継ぎや間に両目が閉じて開く短いまばたきを指定します。連続コマで閉じ始めから開ききるまでを見て、セリフや歌の口元とは別の項目として確認します。
4. `review` は各継ぎ目に `boundary_<id>.jpg` を作ります。フェードは開始・中間・終了を確認できます。通常再生で視線やまばたきに気づいたら `inspect --at` で指定時刻の前後を確認します。目元の確認は目視で行い、修正前と同じ時刻で口元や手振りへの影響も比較します。

青い珊瑚礁の検証では、舞台用の参照と照明を揃えると本人らしさが上がりました。顔の輪郭ガイドだけを弱めた短尺比較では、顔の改善は小さく、口の開閉の一致が下がりました。ボーカル分離後の AudioLock は一部の口元を改善したものの、全区間の指標は同程度でした。開始と閉眼を別々のガイド画像で指定した試作では、継ぎ目はなじみ、直後に前髪とマイクの急変が出ました。閉じ始めから開ききるまで約0.55秒かかりました。Blender の深度は舞台・カメラ・大きな動作に使い、顔と目元は寄りのカットで確認します。連続する歌唱の継ぎ目をディゾルブする場合は、腕や顔の二重像が出ていないかも見ます。[ComfyUI のマルチフレーム参照](https://docs.comfy.org/tutorials/video/minimax/minimax-h3-multiframe)

開始ガイド1枚と演技指示で再生成した版では、顔・前髪・マイクが自然につながり、短い目の開閉も確認できました。まばたきの時刻は演出指定からずれたので、正確なタイミングが必要な場面は実際に出た時刻をコマで確認します。

### 修正の比較と止めどき

修正前や企画の参考として手元にある動画を、レビュー依頼に添えられます。X の投稿を参考にする場合は、企画書に投稿 URL と時刻、目標にする具体的な特徴を書きます。視聴できる手元の動画があれば `--reference` に指定できます。

「動き出しや止まり方が場面に合うか」「企画で定めた音と画のタイミングが合うか」は共通の確認項目です。カメラのイージング、MV の音ハメ、3D 絵コンテなどの手法は、必要なカットだけ企画書に指定します。[えどさんの紹介投稿](https://x.com/edosan_ai/status/2126586948047573000) · [LottieFiles のモーション設計資料](https://github.com/LottieFiles/motion-design-skill)

```bash
bin/studio review live/my-video --previous path/to/previous.mp4 --reference path/to/reference.mp4
```

修正対象と前後のカットを、同じ場面や音の位置に合わせて見比べます。直した点と、維持したい人物の向き・表情・口パクなどを個別に記録します。総合点が上がっても、新たに視聴を損なう破綻が出た場合は不合格です。修正を続ける場合は、最重要の問題を一つ選び、変える要因と成功条件を先に決めます。

総合 8 点以上、QC の NG が 0 件、企画の必須条件を満たし、重大な破綻がなければ完了です。参考動画の方が良く感じられるときは、企画に必要な差が具体的に残っているかを見ます。同じ方針で 2 回続けて改善が見えなければ、参照素材や動作制御、編集方法を見直します。3 回目でも基準に届かない場合は、残る差と次に試す手段をレビューに残します。

### ローカルの作業ファイルを整理する

完成動画、比較に使う前版・試聴サンプル、採用素材、編集できる `.blend`、出所・ライセンス、再生成に必要な設定と検証記録を保管します。作業完了後、書き出し済みのプレビュー連番、展開済みファイルと中身が一致する転送アーカイブ、現行手順と重複する作業コピーを整理できます。たとえば `output/rig-validation/` の人型リグ検証では、`.blend`、プレビューMP4、ガイド動画、ライセンス、元の配布ZIPから再確認できます。

## ディレクトリ構成

```
colab/
  make_notebook.py           動画ノートの生成元と自動検査（--check）
  comfy_minimax_h3.ipynb     Google Colab で実行する ComfyUI + MiniMax-H3
  make_audio_notebooks.py    話し声・歌ノートの生成元と自動検査（--check）
  irodori_cells.py           Irodori-TTS ノートのセル定義
  voice_irodori.ipynb        Irodori-TTS の日本語音声を試聴・選択・書き出し
  voice_drama3.ipynb         G4 で Drama 3 日本語版の話し声を作る
  music_yue2.ipynb           YuE2 で歌を生成・試聴し、採用 WAV を書き出す
  music_minimax3.ipynb       A100 または G4 で MiniMax Music 3 の歌を作る
  cli_scripts/               Colab CLI 用の自動実行スクリプト（AudioLock R2V / H3 Swap LoRA / Wan 2.2 Animate Mix）
.agents/skills/              ワークスペース用エージェントスキル
  blockout-previs/           ローカル 0 ユニット 3D プリビズ（bin/blockout → 絵コンテ・ガイド MP4）
  cinematography-director/   7STEP制作フロー・キャラシート・固定/可変分離・カメラ/光/煙の演出設計
  colab-operator/            Colab CLI による安全な起動・送受信・停止
  minimax-h3-prompting/      MiniMax-H3 公式 3 ブロック構文・4段階制御・参照画像・破綻防止
  comfyui-pipeline/          ComfyUI プリフライト・Turbo 下見→清書・検品＆結合
bin/blockout                 3D プリビズ CLI 起動スクリプト（tools/blockout ラッパー）
bin/studio                   ローカル編集・検査 CLI 起動スクリプト
tools/blockout/              ブラウザ 3D ブロックアウトツール（shrimbly/blockout・MIT）
tools/blender_h3_depth.py    Blender から H3 用の深度ガイド MP4 を書き出す
studio/                      結合・音付け・QC・レビューの共通処理
  backends/                  clip / image の取り込み処理
projects/
  _template/                 新規プロジェクト用テンプレート（brief.md, project.toml）
  <ジャンル>/<名前>/          ジャンル別の動画定義・参照素材（refs/）・生成動画（clips/）
assets/manifest.toml         共通素材の台帳（入手元・ライセンス）
AGENTS.md                    制作・検証・非課金運用・レビュー基準（エージェント向け）
output/                      生成物（git 管理外）
```
