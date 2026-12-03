# クイコンダママ 失恋回の音声

[dialogue.json](dialogue.json) に採用した7つの台詞と演技指示、[voice.toml](voice.toml) に承認済みWAVのハッシュを記録しています。[共通の声](../../../characters/quiconda/README.md) と Drama-3-Japanese の同じチェックポイントを使います。字幕と口の動きに合わせるときは `narration/cut01.wav`〜`cut07.wav`、通し試聴には `narration/失恋回_完成尺.wav` を使います。

## 採用した声で再生成する

[Drama-3-Japanese ノートブック](../../../../Live3D/colab/voice_drama3.ipynb) に沿って、同じノードとチェックポイントを GPU セッションに準備します。ローカルのプロファイルとその参照WAVをそろえ、GakuyaWorks のルートで実行します。`$session` は準備した GPU セッション名です。

```powershell
$work = 'Live3D/output/short/onee-bar-shitsuren/work'
python -X utf8 Live3D/projects/short/onee-bar-shitsuren/prepare.py voice
.\Colab\colab.cmd upload -s $session "$work/onee_bar_shitsuren_voice_inputs.tar.gz" /content/onee_bar_shitsuren_voice_inputs.tar.gz
.\Colab\colab.cmd exec -s $session -f Voice/projects/short/onee-bar-shitsuren/run_voice.py --timeout 1800
```

Colab の `/content/live3d_drama3/onee_bar_shitsuren.tar` に生成結果とテイク設定がまとまります。再生成テイクは試聴して、採用する場合は別テイクとして保管し、台詞・尺・字幕・AudioLock を確認してから採用WAVとハッシュを更新します。[映像と編集の手順](../../../../Live3D/projects/short/onee-bar-shitsuren/README.md) から、既存の採用WAVで組み直せます。
