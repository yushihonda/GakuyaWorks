# 企画・演出設計: `mv/akane-tamagawa`（多摩川河川敷 MV 雰囲気再現・ローカル限定）

## 1. 企画概要
- **目的**: 参考動画（`マイムービー 2.mp4`、15.56 秒）の「多摩川の河川敷で爽やかに歌う温かなインディーズ MV」の雰囲気を再現し、主役を `refs/target_ref_face.jpg` の日本人女性へ置き換えた新規 MV 映像を制作する。
- **尺・解像度**: `15.54 秒`（`373 フレーム` / `1280×720` / `24fps`）
- **音声**: 元動画のオリジナル音声（`audio/source_full.wav`、48kHz ステレオ）を一切改変せずそのまま使用。生成時は Demucs 分離ボーカルを `MiniMaxH3AudioLatentLock` でロックし、全 4 ショットで ±20ms 精密リップシンクを実現する。
- **納品制限（厳守）**: **Google ドライブへは保存せず、ローカル最終書き出し（`-q final`）のみで完結**。

---

## 2. 固定層バイブル（全カット共通・言い換え禁止）

- **参照キャラクターシート**:
  - `<Picture 1>`: `tamagawa_ref_front.jpg`（多摩川護岸・正面腰上ミディアム・ダーク系カーディガン）
  - `<Picture 2>`: `tamagawa_ref_3q.jpg`（多摩川川辺・斜め 45 度歩き・同一女性＆同一衣装）
  - `<Picture 3>`: `target_face_tight.jpg`（高精細顔アップ・輪郭/目元/赤みブラウン髪色の厳密固定）
- **Character Bible（固定英語文）**:
  `the young Japanese woman from <Picture 1>, <Picture 2>, and <Picture 3>, preserving her exact facial features (soft warm eyes, gentle eyelids, rounded cheeks, delicate nose, warm smile, jawline) and long dark reddish-brown hair softly stirred by the riverside breeze, wearing the exact dark charcoal-black buttoned knit cardigan layered over a black mock-neck top with subtle pale gray inner cuffs peeking at her wrists`
- **Spatial & Lighting Bible（固定英語文）**:
  `filmed outdoors along the Tamagawa River embankment in Japan under soft overcast natural daylight, featuring angled pale concrete revetment blocks along the left bank, calm shallow river water, gravel and grassy sandbars across the riverbed, lush green opposite bank, low wooded hills and distant low-rise buildings under a soft pale gray overcast sky, balanced natural skin exposure with soft even diffused sky light across her face, subtle organic 35mm live-action indie music video color tone`

---

## 3. 可変層：カット演出カード（4 ショット構成・計 15.54s / 373f）

| Shot ID | 区間（尺 / f） | 歌詞フレーズ | 制御レベル | カメラ・構図・演出の狙い |
|---|---|---|---|---|
| `tama_01_walk` | `0.00〜4.25s` (4.25s / 102f, 生成 107f) | 「多摩川で恋してみたい」 | **B** (R2V + AudioLock) | 35mm 腰上ミディアム。護岸沿いをゆっくり歩きながら川面を少し眺めたあとカメラへ優しく向き直り、爽やかな笑顔で歌い始める（ゆったりしたハンドヘルド並走） |
| `tama_02_river` | `4.25〜8.67s` (4.42s / 106f, 生成 107f) | 「横浜と東京を繋いでる」 | **B** (R2V + AudioLock) | 50mm 胸上ミディアムクローズアップ。穏やかな川と砂利の中洲を背に、川向こうへ優しく指をさしたり両手を少し広げながら楽しそうに歌う（緩やかなハンドヘルド寄り） |
| `tama_03_feel` | `8.67〜12.17s` (3.50s / 84f, 生成 90f) | 「まるで君と僕の」 | **B** (R2V + AudioLock) | 35mm 腰上正面ショット。左にコンクリート護岸・右に広い川を望む開放的な構図で、肩を軽く揺らし両手を胸元付近に添えながら親密に歌い上げる（穏やかなドリーイン） |
| `tama_04_finale` | `12.17〜15.54s` (3.375s / 81f, 生成 90f) | 「関係みたいねー」 | **B** (R2V + AudioLock) | 50mm 胸上クローズアップ寄り。川風に髪が優しく揺れるなか、両手をふわっと外へ広げてカメラへ満面の温かな笑顔を向け、余韻を残して歌い切る |

## 4. 採用版と再生成

初回生成は正面護岸と斜め45度川辺の2枚を使う。採用版では Round 2 で `tama_02_river` と `tama_04_finale` を再生成し、寄りから始まるカットへ差し替えた。Round 2 の独立レビューは 8.4/10。最終書き出しで映像は373フレームだった。

Round 2 は [run_akane_tamagawa_r2_fix2.py](../../../colab/cli_scripts/run_akane_tamagawa_r2_fix2.py) で作る。[README の一時フォルダの手順](../../../README.md#codex-から専用セッションで生成する多摩川-mv-の-audiolock-例)で `audio/source_full.wav` と `refs/` の4枚を集める。アーカイブ名は `akane_tamagawa_r2_bundle.tar.gz`、中身はルートの `akane_tamagawa_source_full.wav` と `ComfyUI/input/` の画像4枚。動画用ランタイムの `/content/akane_tamagawa_r2_bundle.tar.gz` に転送する。

- `tama_02_river` は `tamagawa_ref_cu_river.jpg` と `tamagawa_ref_front.jpg`
- `tama_04_finale` は `tamagawa_ref_cu_front.jpg` と `tamagawa_ref_3q.jpg`

`/content/akane_tamagawa_r2_out/` から2本を持ち帰り、案件の `clips/` に置く。最終カットの設定尺は末尾のフレーム調整を含めて 3.55 秒。

ローカルのBlenderプレビュー検証では24fps・373コマに合わせて、川辺のカットを106コマ、最後のカットを81コマで扱った。再確認には `output/mv/akane-tamagawa/regeneration-Na1Pvb/` の `tamagawa_previs_review.blend`、`tamagawa_previs_review.mp4`、`tamagawa_walk_depth_refined.mp4`、`takes.json` を使う。
