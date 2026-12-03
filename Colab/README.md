# 共通の Colab 操作

Windowsでは `GakuyaWorks` から `Colab\colab.cmd` を使います。コマンドに渡す相対ファイルパスは `GakuyaWorks` を基準にします。

```powershell
.\Colab\colab.cmd usage
.\Colab\colab.cmd sessions
```

- 映像は [ComfyUI + MiniMax-H3](../Live3D/colab/comfy_minimax_h3.ipynb) を開きます。
- クイコンダママの音声は [Drama-3-Japanese](../Live3D/colab/voice_drama3.ipynb) を開きます。[参照WAVと設定](../Voice/characters/quiconda/) は `Voice` に置きます。
- [Irodori-TTS](../Live3D/colab/voice_irodori.ipynb)、[YuE2](../Live3D/colab/music_yue2.ipynb)、[MiniMax Music 3](../Live3D/colab/music_minimax3.ipynb) も案件に応じて使えます。

ノートブックの生成元と実行スクリプトは [Live3D/colab](../Live3D/colab/) にあります。GPU実行前に残ユニットと利用するセッションを確認します。
