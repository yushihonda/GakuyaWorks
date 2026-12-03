# クイコンダママの会話リップシンク検証

[本編の制作ブリーフ](../../short/onee-posture-01/brief.md) と同じ人物・衣装・照明で、先に作成した Irodori-TTS 音声「やだ、何それ。🤭そういうとこ好きよ。」を使う。原本は `audio/onee-final.wav`、4.200秒、48kHz mono。初回はローカル検証用の1カット。

## 参照と撮影

- Picture 1は利用者の添付原本 [上品な占いママ](../../short/onee-posture-01/refs/quiconda_source.png)。
- Picture 2は [胸上](../../short/onee-posture-01/refs/quiconda_chest.png)、Picture 3は [左斜め](../../short/onee-posture-01/refs/quiconda_left_3q.png)。両方とも原本から派生。
- 50mm相当の目線高で胸上へ緩く寄る。視線はレンズ。最初の「やだ」で小さく眉を上げ、「何それ」のあとに短く笑い、「好きよ」で目元と表情を柔らかくする。
- 添付原本の顔立ち、左目元の金の星、左耳の三日月、黒いロングウェーブ、濃いバーガンディのベルベットドレスを保つ。

## 実行と検品

`onee_01_reaction` はレベルBのMiniMax-H3 R2V＋AudioLock、768×1344、24fps、107フレーム、20 steps、CFG 1.0、Turbo OFF、`int8_convrot` 本体と `fp16` Video VAE を使う。4.200秒のWAVを末尾の無音で107フレームの尺に合わせる。使用尺は24fpsで4.2秒に最も近い101フレーム。

本編の `prepare.py` が、共通固定層と検証用3ブロックプロンプトを組み合わせ、画像3枚と採用WAVをアーカイブに入れる。実機では発話・小さな笑いと口の開閉、自然なまばたき、顔立ち、メイク、耳飾りの安定を該当時刻のコマで確認する。編集には採用WAVを使用する。
