# 企画書: 森さん「磁石(Magnet)」11秒 和室金屏風ダンス＆リップシンク MV 検証

## 目的・位置づけ
- **区分**: 検証動画（完成後は Google ドライブ `本多ミュージアム/検証動画` へ保存。私的検証用・非公開・外部公開不可）
- **狙い**: `磁石(Magnet) - 11秒.mp4`（10.98 秒）の **カット点・元音源・和室金屏風の美術・中央が前に出る群舞・黒とオリーブグリーンの衣装色** に寄せる。中央だけ森さん（本人の黒髪のまま）。衣装は胸と腰を布で覆ったまま、裾を腰のすぐ上まで上げてお腹の細い帯だけ出す。ヌード、下着、肌の大写し、体に液体を垂らすカットは作らない。
- **元動画との対応**:
  - 0.00〜1.84s / 8.14〜10.98s: 元は肌の寄りのカット。同じ尺で、金屏風前の着衣バストアップ歌唱にする。
  - 1.84〜4.57s: 元は畳が並ぶ広角の群舞から、腰を落とす動きへ寄る。着衣の全身群舞（中央が一歩出てシャープにしゃがむ）として残す。肌や下着の寄りは作らない。
  - 4.57〜8.14s: 元は松の金屏風前で肩越しに振り返るオリーブのカット。着衣のまま、その振り返りとカメラ距離だけ残す。
- **リップシンク**: 音声は元動画の 48kHz ステレオ音源（`audio/source_full.wav`）を通し使用し、Colab 側で **Demucs ボーカル分離** した音声を `MiniMaxH3AudioLatentLock` へ渡す。結合時は各ショット `keep_audio = false`、通し音源は `[audio] bgm`。

---

## 固定層（全カット共通・言い換え禁止）
- **人物（Character Bible）**:
  - Young Japanese male performer matching `<Picture 1>` and `<Picture 2>` (S1), preserving his exact face (eyes, eyebrows, nose, lips, jawline) and natural short textured dark black hair styled sleekly for a Japanese pop dance music video.
- **空間・照明（Spatial & Lighting Bible）**:
  - Live-action Japanese pop dance video inside a luxurious traditional tatami room: separate tatami mats in a row, ornate golden-leaf fusuma painted with Japanese pine trees and cranes, dark wooden beams and a transom, small red decorative tassels hanging from the lintel. Warm golden-amber room light and soft even diffused front fill on faces.
- **衣装（胸と腰は布で覆う。裾だけ腰のすぐ上で切り、お腹の細い帯だけ肌を出す）**:
  - **黒モード衣装（Cut 1 / Cut 2 / Cut 4）**: Cropped black lace-up jacket over a fitted black sleeveless mock-neck that covers the chest, hem ending just above the waist with a narrow band of midriff, plus high-waisted full-length black trousers (`<Picture 1>` = `mori_magnet_black.jpg`).
  - **オリーブグリーン衣装（Cut 3）**: Cropped olive-green overlay jacket with black strap accents over a black long-sleeve shirt, hem ending just above the waist with a narrow band of midriff, plus high-waisted full-length black trousers (`<Picture 1>` = `mori_magnet_olive.jpg`).
- **群舞の脇（Cut 2 のみ）**: 左右はダークティールのクロップドジャケット、胸はインナーで覆い、お腹は細い帯だけ、黒のハイウエストフルレングスズボン、赤いダンスシューズ。奥も同じ着方。

---

## ショット表（全 10.98 秒・元音源のカットビート厳密同期）

| # | Shot ID | 区間 | 尺 | 生成長 (17k+5) | 内容・カメラワーク | 制御レベル |
|---|---|---|---:|---:|---|---|
| 1 | `magnet_01_intro` | 0.00〜1.84s | 1.84s | 56f (2.33s) | 黒モード着衣。金屏風前の胸上。ビートで頭と肩を動かしながらリップシンク、緩いプッシュイン（50mm） | B + AudioLock |
| 2 | `magnet_02_group` | 1.84〜4.57s | 2.73s | 73f (3.04s) | 畳が横一列の和室。中央の森さんが前に出て、ビートで鋭くしゃがむ。左右はダークティール着衣＋赤シューズ、奥にも着衣ダンサー（35mm、わずかなプッシュイン） | B + AudioLock |
| 3 | `magnet_03_olive` | 4.57〜8.14s | 3.57s | 90f (3.75s) | 松の金屏風と赤房。着衣オリーブで斜め後ろから肩越しにカメラを見て、腰に手を置きビートで正面寄りへ開く（50mm、約20度の弧） | B + AudioLock |
| 4 | `magnet_04_climax` | 8.14〜10.98s | 2.84s | 73f (3.04s) | 黒モード着衣の胸上。金屏風ボケに暖色リム。ラストフレーズをリップシンクしながらゆっくり寄る（50mm ドリーイン） | B + AudioLock |
