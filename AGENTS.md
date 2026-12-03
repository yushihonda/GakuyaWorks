# GakuyaWorks の運用

- 映像と Colab の操作には [Live3D の制作・運用ガイド](Live3D/AGENTS.md) を適用します。共通の Colab コマンドは `Colab\colab.cmd` から使います。
- 動画の編集素材は `Live3D/projects/<区分>/<動画名>/`、音声の制作素材は `Voice/projects/<区分>/<動画名>/` に置きます。キャラクターの正式な参照音声は `Voice/characters/` から使います。
- 既存の動画を再編集するときは、そのカットに同期済みの台詞WAVを使います。声を録り直す場合は口元との同期も確認します。
- Windows で使用中のフォルダを移動できない場合は、移行先で全ファイルと Git の作業状態を照合してから作業を切り替えます。
- クイコンダママの恋愛・失恋相談を作るときは、[共通キャラクター設定](Live3D/characters/quiconda/README.md) と [承認済みの声](Voice/characters/quiconda/README.md) を使います。衣装・メイク・照明と参照画像は各回の look.toml と refs/ に置きます。台詞、演技指示、同期済み音声は案件ごとの Live3D と Voice に記録します。
