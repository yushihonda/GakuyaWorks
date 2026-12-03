# スナック ママゾネス 第1弾「失恋回」

[制作メモ](brief.md) と [クイコンダママの共通設定](../../../characters/quiconda/README.md) に沿った、全7カット・29.13秒の縦動画です。[台詞・演技指示](../../../../Voice/projects/short/onee-bar-shitsuren/README.md) は Voice 側で管理します。

[look.toml](look.toml) と `refs/` がこの回の衣装・メイク・撮影空間とカメラ別の参照です。

## 既存素材で編集する

共通の参照WAV・この回専用の参照画像と、案件ごとの採用WAV・生成クリップは、SHA-256 付きの採用設定と対応したローカル素材です。承認済みWAVは Voice 側の `narration/`、MiniMax-H3 の元クリップはこのフォルダの `clips/cut02.mp4`〜`cut07.mp4` に置きます。`cut01` は黒画面と金文字をローカルで描画します。

GakuyaWorks のルートで実行します。編集には Windows の日本語フォント、FFmpeg、Pillow、NumPy、OpenCV を使用します。

```powershell
$episode = 'Live3D/projects/short/onee-bar-shitsuren'
python -X utf8 "$episode/prepare.py" video
python -X utf8 "$episode/render_edit.py"
.\Live3D\bin\studio.cmd build short/onee-bar-shitsuren -q final
.\Live3D\bin\studio.cmd qc short/onee-bar-shitsuren -q final
```

字幕付きの中間素材は `Live3D/output/short/onee-bar-shitsuren/work/edited/` に置きます。完成した MP4 は `Live3D/output/short/onee-bar-shitsuren/final/スナック ママゾネス 第1弾 失恋回.mp4`、完成尺の音声は `Voice/projects/short/onee-bar-shitsuren/narration/失恋回_完成尺.wav` に保存します。

## 映像を生成する

[Colab の共通運用](../../../../Colab/README.md) と [AudioLock の準備手順](../../../README.md#codex-から専用セッションで生成する多摩川-mv-の-audiolock-例) に従い、MiniMax-H3 の ComfyUI と AudioLock ノードが使える GPU セッションを用意します。`$session` にはそのセッション名を指定します。

```powershell
$work = 'Live3D/output/short/onee-bar-shitsuren/work'
.\Colab\colab.cmd upload -s $session "$work/onee_bar_shitsuren_inputs.tar.gz" /content/onee_bar_shitsuren_inputs.tar.gz
.\Colab\colab.cmd exec -s $session -f "$work/run_video_pilot.py" --timeout 1800
```

パイロットの `cut02` を確認したら、同じセッションで `run_video_rest.py` を実行します。既存クリップがあるときはそのカットを再利用します。生成物は `/content/onee_bar_shitsuren/clips/` からローカル案件の `clips/` へダウンロードします。`check_locked_audio.py cut02 cut03 cut04 cut05 cut06 cut07` で採用WAVとの波形のずれを測れます。
