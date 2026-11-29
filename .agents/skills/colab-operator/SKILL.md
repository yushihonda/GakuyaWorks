---
name: colab-operator
description: Google Colab の公式 CLI（`colab`）を使って、残ユニット確認・GPU セッション作成・ComfyUI 実行・参照素材のアップロード・生成動画のダウンロード・確実なランタイム停止を安全に行うための手順。
---

# Skill: Colab CLI 運用（Live3D 非課金・自動停止厳守）

Google 公式の `colab` CLI（`google-colab-cli`）を使って、ブラウザのセッション切れやアップロード／ダウンロード制限を回避しながら Colab ランタイムを操作する。

## 最優先の安全ルール（課金防止・停止徹底）

1. **実行前に必ず `colab usage` と `colab sessions` を確認する**
   - 残コンピューティング ユニット（CU）が 0 のアカウントでは `--gpu A100` / `--gpu L4` を指定しない。
   - 追加課金（`colab pay` 等）は一切実行しない。
2. **`--gpu` のスペルミス厳禁（重大な罠）**
   - `colab new` に認識されない `--gpu` 値を渡すと、サイレントに **A100 へフォールバック** する仕様がある。
   - 必ず正式名（`T4`, `L4`, `A100` のいずれか）を厳密に指定し、常に `-s <セッション名>` を付ける。
3. **同じ案件で続けて生成する間は専用セッションを維持し、予定分の保存後に `colab stop -s <セッション名>`**
   - 長い確認待ちや作業中断、復旧できないエラーの場合も、自分の専用セッションは停止する。
   - 停止後に `colab sessions` で自分のセッションが消えたことを確認する。
   - 単発スクリプト実行には、終了・エラー時に自動解放する `colab run --gpu <GPU> script.py` を優先する（`--keep` は付けない）。
4. **対話コマンドをエージェントから直接叩かない**
   - `colab repl`、引数なしの `colab ssh`、`colab auth`、`colab drivemount` は TTY 対話が必要なためエージェントからは実行しない。

## 認証（初回・アカウント切替時）

- `colab --auth=oauth2 sessions` または `colab --auth=oauth2 usage`: ブラウザ OAuth で認証（初回のみ人間がブラウザ許可）。
- `colab whoami`: 現在認証されている Google アカウント・スコープ・有効期限を即確認。
- **macOS で認証アカウントを切り替える場合**（OS キーチェーンの旧トークンを削除して再認証）:
  ```bash
  security delete-generic-password -s google-colab-cli -a oauth_token
  colab --auth=oauth2 usage
  ```
- 401 / 403 エラー時は `colab whoami` でアカウントとスコープを確認する（`colab auth` は VM 内 GCP 認証用なので別物）。

## Live3D での標準フロー

```bash
# 1. アカウント・残ユニット・既存セッション確認（課金ゼロ）
colab whoami
colab usage
colab sessions

# 2. セッション作成（無料検証は T4、本番 MiniMax-H3 は契約者本人の A100 または L4）
colab new -s live3d --gpu A100

# 3. 参照素材の直接アップロード（ブラウザ制限を回避）
colab upload -s live3d projects/live/mori-yokohama-arena/refs/mori_ref_face.jpg /content/ComfyUI/input/mori_ref_face.jpg

# 4. スクリプト実行（カーネル状態は同一セッション内で維持される）
colab exec -s live3d -f /path/to/script.py
# ComfyUI 画面をブラウザで開きたい場合（既存セッションへ接続、新規課金 VM は作らない）
colab url -s live3d

# 5. 生成動画の直接ダウンロード（ポップアップブロックや Drive 同期待ちなし）
colab ls -s live3d /content/ComfyUI/output
colab download -s live3d /content/ComfyUI/output/scene01.mp4 projects/live/mori-yokohama-arena/clips/scene01.mp4

# 6. 予定分の保存後に停止し、自分のセッションが消えたことを確認
colab stop -s live3d
colab sessions
```

## リカバリー・実機運用の注意点

- **`colab new` の無応答ハング対策**：`--gpu G4` 等が 60〜90 秒以上無応答のまま止まることがある。作成コマンドを中断し、`colab sessions` で今回のセッションが割り当てられていないことを確認してから `--gpu A100` / `--gpu L4` へ切り替える。
- **ファイル転送と `exec` の分離**：複数素材は 1 つの `.tar.gz` / `.tar` にまとめて単発 `upload` / `download` し、`upload` と `exec` は並列実行しない（WebSocket 切断防止）。
- **`colab exec` の引数**：インライン `-c` オプションはないため、常にスクリプトファイルを `-f /path/to/script.py` と `--timeout 300` 以上（推論時は `1200` 以上）を付けて実行する。
- 実行中にセッションが切れた（404 / Session not found）場合は `colab sessions` で掃除してから作り直す。
- カーネルだけ固まった場合は `colab restart-kernel -s live3d`、不要なら即 `colab stop -s live3d`。
- エラー調査は `colab log -s live3d -n 20` で構造化ログを確認する。
