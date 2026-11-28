# Live3D

**Google Colab 上の ComfyUI + MiniMax-H3 で高画質動画を生成し、手元の Mac で 1 本の動画にまとめる**ための制作環境です。

- **動画生成（Colab）**: [colab/comfy_minimax_h3.ipynb](colab/comfy_minimax_h3.ipynb) を使い、A100（または L4）GPU 上で公式 ComfyUI + MiniMax-H3 の高画質ワークフローを実行する。
- **編集・仕上げ・検査（ローカル Mac）**: `projects/<名前>/project.toml` にショット構成を書き、`bin/studio` で生成済み動画（`clip`）や静止画（`image`）を結合・音付け・自動品質検査（QC）・レビュー用パッケージ化する。

この Mac に重い AI モデルや追加 Python パッケージは入れません。ローカルに必要なのは **ffmpeg・ffprobe・Python 3.11 以上** だけです（話し声は Colab の Irodori-TTS または Drama 3、歌は Colab の YuE2 または手元の WAV を使用）。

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
2. 「ランタイム → ランタイムのタイプを変更」で **A100 GPU**（空きがなければ **L4**）を選ぶ（T4 では動かない）。
3. 右上の「リソース」で、**残りのコンピューティング ユニット**と消費レートを確認する。
4. セルを上から実行し（Google ドライブ接続を許可）、「4. ComfyUI を起動する」の **「▶ ComfyUI を開く」** を押す。
5. 左の「ワークフロー」から制御レベルに合う高画質版を開いて生成する：
   - **A（風景・群衆）**: `H3_t2v_高画質`
   - **B（人物・衣装・歌）**: `H3_r2v_高画質`（`DOWNLOAD_REF2V = True`）
   - **C（始点＋終点／途中コマ固定）**: `H3_i2v_高画質` / `H3_multiframe_reference_高画質`（`DOWNLOAD_REF2V = True`）
   - **D（深度・線画・ポーズ動画制御）**: `H3_fun_controlnet_union_高画質`（`DOWNLOAD_CONTROLNET = True`、`guidance_scale = 1.0`）
6. できた途中素材（生成クリップ）は Google ドライブの作業用 `Colab Notebooks/Live3D_work/projects/<PROJECT_PATH>/clips` に保存し、ローカルで完成動画（`-q final`）を書き出したら **必ず Google ドライブの `本多ミュージアム / 本番動画 or 検証動画 / <案件・企画フォルダ> / YYYYMMDD_<動画名>.mp4`** へ保存する（ローカル限定案件を除く）。
7. **使い終わったら必ずランタイムを「接続解除して削除」する**（最後の監視セルでも無操作 20 分／最大 3 時間／API 応答不能時に自動停止する）。

### 方針・安全策（課金防止・画質優先）

- **追加課金しない**: プランに付属するコンピューティング ユニットの範囲内だけを使う。Pay As You Go（追加購入）や上位プラン変更には進まない。使わないときは必ずランタイムを接続解除して削除する。
- **自動停止ガード**: 準備の途中失敗時（`@guarded`）、無操作 20 分、起動から 3 時間経過、または ComfyUI API が 10 回連続（約 5 分）応答不能になった場合、`runtime.unassign()` でランタイムを自動停止する。
- **画質優先設定**: 解像度 1344×768（0.98 メガピクセル）、長さ 5 秒前後、20〜25 ステップ、Turbo オフ、fp16 Video VAE（`HIGH_PRECISION_VAE = True`）、キャッシュ／高速化追加ノード不使用。公式テンプレート（864×480）を自動で高画質版へ書き換える。
- **構成**: 公式 ComfyUI 本体 + Comfy-Org 配布モデル + 公式テンプレートのみ使用。モデルは毎回ランタイム側に取得し、ドライブには出力動画とワークフローだけを残す。
- **アクセス保護**: 既定では Colab 内蔵プロキシ（`serve_kernel_port_as_window`）で開くため、自分の Google アカウントでログインしたブラウザからのみアクセス可能。
- **ライセンス（MiniMax H3 Community License）**: 日本は対象地域（EU・英国・韓国・米国では使用不可）。公開時は AI 生成であることを明示する。商用利用の条件は利用前に原文を確認する。

構成の参考: [kjranyone/colab-comfy-a100-template](https://github.com/kjranyone/colab-comfy-a100-template)、[dseditor/minimax-h3-colab](https://github.com/dseditor/minimax-h3-colab)、[ComfyUI 公式手順](https://docs.comfy.org/tutorials/video/minimax/minimax-h3)（前の 2 つはライセンス表記がないためコードは写していません）。

### Codex から専用セッションで生成する（多摩川 MV の AudioLock 例）

`output/codex-live3d/akane-tamagawa-*/` に、Colab 用セットアップ・生成スクリプトと、Mac 用の `bin/studio`・案件設定をまとめる。`akane_tamagawa_bundle.tar.gz` では `tamagawa_ref_front.jpg` と `tamagawa_ref_3q.jpg` を `ComfyUI/input/` に、`audio/source_full.wav` を `akane_tamagawa_source_full.wav` として格納する。Colab 側の生成スクリプトがアーカイブを `/content` に展開する。

実行前に、用意した作業フォルダの実際のパスを `run_dir` に設定し、ローカルを確認する。

```bash
run_dir="$PWD/output/codex-live3d/akane-tamagawa-XXXXXXXX"
(cd "$run_dir" && shasum -a 256 -c SHA256SUMS && PYTHONDONTWRITEBYTECODE=1 bin/studio check)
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
codex_colab exec -s "$session" --timeout 1200 -f "$run_dir/colab/cli_scripts/setup_h3_audiolock.py" &&
  codex_colab upload -s "$session" "$run_dir/akane_tamagawa_bundle.tar.gz" /content/akane_tamagawa_bundle.tar.gz
```

最初は `tama_01_walk` を生成して持ち帰り、画と口パクを確認する。同様に `tama_02_river`、`tama_03_feel`、`tama_04_finale` を 1 カットずつ処理する。

```bash
shot=tama_01_walk
clip="$run_dir/projects/mv/akane-tamagawa/clips/$shot.mp4"
codex_colab exec -s "$session" --timeout 1200 --env "ONLY_SHOTS=$shot" \
  -f "$run_dir/colab/cli_scripts/run_akane_tamagawa_h3_audiolock.py" &&
  codex_colab download -s "$session" "/content/akane_tamagawa_out/$shot.mp4" "$clip" &&
  "$run_dir/bin/studio" inspect "$clip"
```

作業終了・中断・エラー時は、自分で作成したセッションを `codex_colab stop -s "$session"` で停止する。`codex_colab sessions` で控えたエンドポイントが消えたことを確認する。Antigravity などが併走している場合は、そのセッションを維持する。

4 カットが揃ったら `"$run_dir/bin/studio" build mv/akane-tamagawa -q final` で仕上げる。完成動画と品質検査結果の保存先は `$run_dir/output/mv/akane-tamagawa/final/`。この案件の納品はローカルで完結する。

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

| 方式（backend） | 内容 | 向くもの |
|---|---|---|
| `clip` | 既存の動画ファイルを取り込む（クロップ・尺合わせ） | Colab（MiniMax-H3）で生成した動画、実写 |
| `image` | 静止画を動画にする（`zoom` でゆっくり寄り／引き） | タイトル画像、静止画カット |

### コマンド

プロジェクトは **`projects/<ジャンル>/<名前>/`** のようにジャンル別フォルダで管理できます（例: `live/mori-yokohama-arena`、`mv/...`、`cinematic/...`）。

```bash
bin/studio check                               # 必要なツール（ffmpeg / ffprobe / say）の確認
bin/studio list                                # ジャンルごとのプロジェクトとショット一覧
bin/studio new live/my-video                   # テンプレートから新規プロジェクト作成（ジャンル分け）
bin/studio inspect path/to/clip.mp4            # 生成動画1本の仕様確認と6コマ確認シート作成
bin/studio shot live/my-video scene01          # 1ショットだけ取り込み・変換
bin/studio build live/my-video                 # 下書き（半分の解像度）で最後まで結合＋自動QC
bin/studio build live/my-video -q final        # 本番解像度で結合＋仕上げ＋自動QC
bin/studio qc live/my-video                    # 自動の品質検査だけ再実行
bin/studio review live/my-video                # レビュー用の画像シートと依頼文を生成
```

`PROJECT_PATH` のあるノートでは、`PROJECT_PATH = "live/my-video"` を指定すると、Google ドライブの作業用 `Colab Notebooks/Live3D_work/projects/live/my-video/` に素材を整理できます。YuE2 と Irodori の成果物は、ダウンロードした ZIP を案件フォルダに展開します。完成動画の保存先は本番書き出しの手順に従います。

出力は `output/<プロジェクト>/<品質>/` に入ります：
- `final.mp4` … 完成動画
- `final_sheet.jpg` … 全体から 12 コマ抜いた確認用シート
- `shots/<id>/shot.mp4` … ショット単体
- `qc.json` … 自動の品質検査結果
- `review/` … レビュー用シート・依頼文・採点結果

### 品質・音の仕組み

- **自動の品質検査（`qc`）**: 白飛び・黒つぶれ・真っ黒なコマ・静止区間・ナレーションはみ出し・音量（LUFS/ピーク）・素材台帳（`assets.toml` / `assets/manifest.toml`）への記録漏れを検査。
- **仕上げ（`[finish]`）**: ショット間のカット／フェード、共通のコントラスト・彩度・粒状感、冒頭／末尾フェード。
- **音（`[audio]`）**: 音量を -16 LUFS に正規化し、ナレーション中は BGM を自動でダッキング。`narration_src` がなければ macOS の日本語音声で読む。あるときはその WAV を 48 kHz に揃えて使う。歌は `bgm` に採用した WAV を置き、映像に焼き付いた音を消すショットは `keep_audio = false`。
- **レビュー（`review`）**: 画像シートと依頼文を生成し、[AGENTS.md](AGENTS.md) の採点基準に沿って別コンテキストで独立採点。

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
studio/                      結合・音付け・QC・レビューの共通処理
  backends/                  clip / image の取り込み処理
projects/
  _template/                 新規プロジェクト用テンプレート（brief.md, project.toml）
  <ジャンル>/<名前>/          ジャンル別の動画定義・参照素材（refs/）・生成動画（clips/）
assets/manifest.toml         共通素材の台帳（入手元・ライセンス）
AGENTS.md                    制作・検証・非課金運用・レビュー基準（エージェント向け）
output/                      生成物（git 管理外）
```
