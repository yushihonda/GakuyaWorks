---
name: minimax-h3-prompting
description: MiniMax-H3（ComfyUI）で高画質・高一貫性の動画を生成するためのプロンプト設計・ショット割り・参照画像前処理スキル。企画（brief.md）の作成、T2V / I2V / FL2V / R2V / Continuation のプロンプト記述、顔一致・歌唱リップシンク・破綻防止を行うときに使う。
---

# Skill: MiniMax-H3 プロンプト設計＆ショット構成

MiniMax-H3 は短い単語の羅列だと画質・顔一致・音声同期が大きく落ちる。先に **`cinematography-director` スキル** で「キャラクターシート（多角度参照）」「固定層バイブル（人物・空間・光）」「カット演出カード（開始→終了構図・カメラワーク・レンズ・大気演出・音キュー）」を固めたうえで、**公式の 3 ブロック構造化フォーマット**へ翻訳する。

## 1. 4段階制御レベルとワークフロー選択マトリクス

`project.toml` を書く前（企画・ショット表段階）に、各ショットへ制御レベル（A〜D）を 1 つ割り当てる。生成は **A → B → C → D の順で必要なときだけ上げる**（全カットの Blender 化・モデル乗り換え・フレーム補間はしない）。

| レベル | いつ使うか | ComfyUI ワークフロー | 事前に用意するもの |
|---|---|---|---|
| **A** | 風景・群衆など、誰の顔でもよい | `H3_t2v_高画質` | プロンプトだけ |
| **B** | 人物・衣装・歌（ライブ検証の基本） | `H3_r2v_高画質`（必要なら始点 1 枚） | `refs/` のバストアップ（`DOWNLOAD_REF2V = True`） |
| **C** | 始まりと終わりの構図が決まっている／途中が滑る | 始点＋終点は `H3_i2v_高画質`、途中も固定するなら `H3_multiframe_reference_高画質` | 静止画（`DOWNLOAD_REF2V = True`）。24fps で秒×24 がフレーム番号（1.5 秒なら `36`）。5 秒なら指定は 124 フレーム以内 |
| **D** | カメラ軌道や体の動きそのものが本題で、C でも滑る | `H3_fun_controlnet_union_高画質` | 深度・線画・ポーズの制御動画（グレーのプレビズで十分、`DOWNLOAD_CONTROLNET = True`）。短ければ最終コマ保持 |

> **マルチフレーム（レベル C）の重要注意**: `H3_multiframe_reference_高画質` では、Add Guide 等でフレーム番号を指定する**ガイド用の絵を、プロンプト本文の `<Picture N>`（参照画像入力）にも必ず渡す**。Add Guide のフレーム番号は書き換えない。

> **生成の順番**: `brief.md` に制御レベル（C/D は固定したい秒）を書く → `refs/` に素材を置いて Colab 起動 → 各ショット最初の 1〜2 回だけ Turbo 下見で構図・当たりシードを探し、当たったシードだけ本生成 → `bin/studio inspect` で 1 本ずつ確認し、滑っていたら 1 段だけ上げて作り直す。1 回の生成に複数カットを詰め込まない。

## 2. 公式 3 ブロック構文（必須）

すべてのプロンプトは英語ベースで、以下の 3 ブロック構造に整える（セリフ・歌唱だけ日本語タグ可）：

```text
[任意: I2V / FL2V の場合のみ参照アライメント行を置き、1 行空ける]

integrated_multimodal_description: [Shot 1] （映像スタイル・<Picture 1> 等の人物/被写体・衣装・環境・光・具体的なカメラワーク・時系列の動き。話し声や歌は <d>[Japanese] セリフや歌詞</d>）

overall_soundscape: （環境音・効果音・歓声・楽器の生音などを英語 1〜3 文。完全無音のみ N/A）
non_diegetic_music: （映像外から流れる BGM の楽器・テンポ・雰囲気。ライブ演奏など現場音のみなら N/A）
```

### モード別の先頭アライメント行
- **I2V（1 枚始点）**:
  ```text
  For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.
  ```
- **FL2V（始点＋終点の 2 枚）**:
  ```text
  How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 1) aligns with the 5.00-second mark of the target video.
  ```
- **R2V（人物・物体の参照）**:
  - 正面 1 枚で終わらせず、横顔・後ろ姿・引きカットがある場合は `refs/` に **キャラクターシート（正面・斜め 45 度・側面・全身など）** を用意して `<Picture 1>`〜`<Picture N>` に渡す。
  - 固定層（Character Bible + Spatial & Lighting Bible）は全カットで言い換えずに共通コピーし、可変層（開始→終了構図・カメラワーク・レンズ・大気演出・動作）だけをカットごとに書き換える。
  - 例: `The young Japanese man from <Picture 1> (S1), wearing a black jacket over a white t-shirt...`
- **実音源に厳密リップシンクさせたい歌唱・セリフ（Native Audio Latent Lock）**:
  - テキストの `<d>[Japanese] ...</d>` だけでは別曲・別タイミングになりやすいため、カット尺（24fps 同期）に合わせた実音源スライスを H3 Audio VAE で encode し、AV latent の音声側を `noise_mask = 0` ロックして生成する（ローカル結合時は `keep_audio = false` ＋通し音源 `[audio] bgm` で繋ぐ）。

### 音声・文字タグの厳格ルール
- **セリフ・歌唱（リップシンク同期）**: 必ず `<d>[Japanese] ...</d>`（英語なら `<d>[English] ...</d>`）で囲む。通常の引用符は使わない。
- **画面内の看板・文字**: 二重引用符 `"OPEN"` を使う（ただし文字は溶けやすいため、不要な文字・ロゴは入れない方が安全）。
- **`overall_soundscape` と `non_diegetic_music` を混ぜない**: ライブ演奏の生音や歓声は `overall_soundscape` に書き、`non_diegetic_music` は `N/A` にする。

## 3. 参照画像（R2V / I2V）の事前処理ルール

人物写真を使う前に、ローカルで以下を必ず確認・処理する：
1. **EXIF 回転を正立化**: スマホ写真は横向き／逆さまの EXIF タグが付きやすいため、`ffmpeg` 等で正立・長辺 1280px 程度に整え、画像を開いて目視確認する。
2. **余計な背景・小物をクロップ除去**: 居酒屋の背景や飲み物などが大きく写っていると別シーンへ混ざるため、R2V の主参照画像は「目が開いて正面を向いた鮮明な顔〜肩まわりの正方形／バストアップ」にクロップした版を用意する。
3. **保存先**: `projects/<ジャンル>/<名前>/refs/` に置き、`assets.toml` に出所を記録する（`.gitignore` 対象）。

## 4. 画質・破綻防止チェックリスト

- **長さ**: 1 ショット **5 秒前後** を厳守。10〜15 秒を一発生成せず、5 秒 × 複数ショットに分割して `bin/studio` でつなぐ（計算量 $O(n^2)$ の激増と後半崩れを防ぐ）。
- **解像度・ステップ**: 横 `1344×768` / 縦 `768×1344`（32 の倍数）、`20〜25 steps`、`CFG 1.0`、本生成時は `turbo_mode = False`。
- **顔溶け防止**: 顔が画面内で小さすぎると溶ける。人物主役ショットは **バストアップ〜ミディアムクローズアップ** を基本にし、冒頭で `Close-up portrait shot from the chest up` のように構図距離を明示する。
- **顔の連続性と視線**: 同じ人物を実際のシーンの髪型・衣装・照明で正面と斜めから確認し、各カットで本人の基準参照を使う。連続するカットでズレが大きい場合は、確認済みのコマを `MiniMaxH3AddGuide` で時刻に結びつけて比較する。両目の視線先と移すタイミングを指定し、必要な息継ぎや間には `both eyelids gently close and reopen together in a short natural blink` と書く。効果は `bin/studio inspect VIDEO --at SECONDS` で連続コマを確認する。
- **指崩れ防止**: 手元の極端なドアップや複雑な指の絡みは避ける。
- **ジャンル別のつなぎ方**:
  - ライブ・MV・テンポ重視: `transition = "cut"`（ハードカット割り）＋ `keep_audio = true`
  - 風景・回想・しっとり系: `transition = "fade"`（`transition_s = 0.4〜0.6`）
- **著作権・ライセンス**:
  - 既存楽曲の歌詞・音源は私的検証のみ（外部公開不可）。テキストプロンプトだけでは既存楽曲の正確なメロディ再現は不可。
  - MiniMax H3 Community License: 公開時は AI 生成明示、EU・英国・韓国・米国向け使用不可、商用利用前に原文確認。

## 7. 実音源ロック（AudioLock）と実機プロンプトの注意点

- **既存音源・歌唱に口元を ±20ms で合わせる（Native Audio Latent Lock）**:
  - 24fps のカット境界に合わせて実音源を各 5.875 秒（141f）の WAV スライスに切り出し、`colab/cli_scripts/setup_h3_audiolock.py` の `MiniMaxH3AudioLatentLock`（公式 `audio_vae.encode(wav[:1].movedim(1, -1))`＋`NestedTensor` `noise_mask` で音声側のみ 0.0 ロック）を通して R2V 生成する。
  - ローカル結合時は `[audio] bgm` に通し音源を置き、各ショットは `keep_audio = false` にする（実機検証で全カット `r=0.888〜0.973`・遅延半フレーム以内で同期）。
- **否定表現をプロンプトに入れない（ゴーストシャドウ・ロゴ誘発の防止）**:
  - `no shadow across his chin` / `no logo` のように禁止語をそのまま書くと、逆に濃いスタンド影（顎・白 T・ギター表面の縦影）や溶けたブランドロゴが誘発されやすい。
  - 必ず肯定表現（例: `soft even diffused front fill lighting`, `completely blank plain dark wood headstock`）に言い換える。
- **マイクと口元の干渉を防ぐ**:
  - リップシンク重視カットでは `microphone positioned slightly below chin level, mouth and lips fully visible to camera` を明記し、クローズアップ後半でマイクヘッドが口を塞がないようにする。
