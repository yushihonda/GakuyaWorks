# 企画・演出設計: `mv/illit-its-me-swap`（ILLIT 'It's Me' 17.5秒 人物差し替え版・ローカル限定）

## 目的・方針
- 元動画: `ILLIT (아일릿) 'It’s Me’ (17秒).mp4`（17.56 秒 / 421 フレーム / 1280×720 / 23.976fps）
- 差し替え対象人物: `refs/target_ref_face.jpg`（EXIF 縦向き補正済み）＋ 白道着参照 `refs/target_dojo_ref.jpg` ＋ 白ヘアバンド参照 `refs/target_dojo_headband_ref.jpg`
- **演出方針（利用者合意済み）**:
  - 各カットの「中央・一番手前の主役」を写真の女性へ統一（アップ場面すべてで自然に主役化）
  - 激しい K-POP ダンス MV の特性に合わせ、以下のハイブリッド役割分担で全 10 カット（421 フレーム）を差し替え（第 3 回独立レビュー **8.6 / 10 PASS**）：
    - **主役アップ 3 カット（Cut 02 / 04 / 10）**: `MiniMax-H3 Ref2VA` ＋ `h3_character_swap_v1.5.safetensors` ＋ Demucs 実ボーカル `AudioLock`（39f グリッド整列・20 steps 非蒸留）で歌唱表情・口元・本人再現度を最優先
    - **引き・高アングル 6 カット（Cut 01 / 03 / 05 頭部限定マスク 137f 2 ウィンドウ接続 / 06 / 08 / 09）＋ 白ヘアバンド近接（Cut 07）**: `Wan 2.2 Animate Mix Mode` ＋ `Relight LoRA` ＋ `lightx2v` 8-step ＋ SAM2 / YOLO-pose で頭サイズ・他 4 人の振付・元カメラ軌道を厳密維持
  - 音声は元動画のオリジナル音源（48kHz ステレオ）を一切変えずそのまま同期
- **納品制限（厳守）**: **Google ドライブへはアップロードせず、ローカル書き出し（`-q final`）のみで完結**。
