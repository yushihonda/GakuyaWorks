# GakuyaWorks

- [Live3D](Live3D/README.md) に映像案件、素材、編集設定、出力を置きます。
- [Voice](Voice/README.md) にキャラクター共通の声と、動画ごとの録音・試聴素材を置きます。案件名は Live3D とそろえます。
- [Colab](Colab/README.md) から映像と音声のノートブック、共通の接続コマンドを使います。
- [Shared/check.py](Shared/check.py) で案件の対応、声の参照、音声の形式、ノートブックの検査をまとめて実行できます。

```powershell
python -X utf8 Shared/check.py --config-only
.\Colab\colab.cmd sessions
.\Live3D\bin\studio.cmd build short/onee-posture-01 -q draft
```

Gitには制作手順、コード、案件設定を含めます。生成した動画やWAV、試聴用アーカイブはローカルの案件フォルダで管理します。既存案件の素材を配置した環境では、`python -X utf8 Shared/check.py` で参照WAVと採用テイクも検査できます。

動画を追加するときは `Live3D/projects/<区分>/<動画名>/` を作ります。音声が必要になった時点で、同じ区分と動画名で `Voice/projects/<区分>/<動画名>/` を作ります。キャラクターを複数の動画に出すときは、`Voice/characters/<キャラクター>/` の声を共用します。

## クイコンダママ

[スナック ママゾネスの共通設定](Live3D/characters/quiconda/README.md) と [承認済みの声](Voice/characters/quiconda/README.md) を、恋愛・失恋相談で共用します。

[第1弾「失恋回」の生成・編集手順](Live3D/projects/short/onee-bar-shitsuren/README.md) から、今回の台詞・字幕・編集尺を使えます。
