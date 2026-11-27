# 企画・演出設計: `mv/mori-sukisugitemetsu-h3swap`（MiniMax-H3 Character Swap LoRA V1.5 ＋ AudioLock 最強融合版）

## 目的・方針
- Wan-Animate-2（無音モデル）で課題だった「歌唱口元と実音声のズレ」「表情の硬さ」を根本解決するため、**音声＋映像同時生成モデル MiniMax-H3 に人物差し替え専用 LoRA（`akatz-ai/MiniMax-H3-Character-Swap-LoRA` V1.5, 155MB）と実ボーカル `AudioLock` を統合**。
- 各モデルの得意領域を最大限活かす最強役割分担：
  - **主役ソロ歌唱（Cut 09 / Cut 10）・タイトル 5 人急ズーム（Cut 06）・客席 5 人（Cut 04）**：**MiniMax-H3 ＋ Character Swap LoRA V1.5 ＋ AudioLock**（1 パス純差し替え。実ボーカル精密リップシンク・生きた表情・元ロゴ放射ブラー完全維持）
  - **超引き 5 人（Cut 02 / 05）・超短尺高速パン（Cut 15）・エンディング 5 人マント翻し（Cut 16/17）**：**Wan 差し替え版（R2 検証済み）**
  - **他 4 メンバー専用カット（8 カット）**：元 MV を 100% 保持（誤字・構図ドリフトゼロ）
