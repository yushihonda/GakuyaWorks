---
name: comfyui-pipeline
description: Google Colab 上の ComfyUI + MiniMax-H3 のプリフライト確認、ユニット節約生成フロー（Turbo 下見→本生成）、トラブルシュート、および生成動画のローカル検品・結合（bin/studio inspect / build / qc / review）までを一気通貫で運用するスキル。
---

# Skill: ComfyUI 実行・検品・仕上げパイプライン

Colab 上の公式 ComfyUI（0.46.0+）＋ MiniMax-H3 と、ローカルの `bin/studio` を安全かつ再現性高くつなぐ運用手順。

## 1. 基本方針（安定性・画質・非課金）

- **公式 ComfyUI 本体＋公式テンプレート＋Comfy-Org 配布モデルのみ使う。**
  - サードパーティの高速化・キャッシュ・統合系カスタムノード（SageAttention / Spectrum / Easy 系等）、FILM / RIFE のコマ補間、MiniMax 有料 API ノードは入れない（MiniMax-H3 はネイティブ 24fps）。
  - 量子化は `int8_convrot` 本体 + `fp16` Video VAE + `nvfp4_awq` Qwen3-VL を標準とする（`fp8_scaled` はフォールバック用途のみ）。
  - 制御レベル別の取得フラグ: **レベル B・C は `DOWNLOAD_REF2V = True`**、**レベル D（Fun ControlNet Union）がある回だけ `DOWNLOAD_CONTROLNET = True`** にする。レベル D は Ref2VA も取得する。書き出し済みの深度・線画・ポーズは `H3_fun_controlnet_guide_高画質` に渡し、強度 1.0 で効果を比較する。
  - ComfyUI バージョン要件: マルチフレームは `0.34.0` 以降、ControlNet は `0.35.0` 以降（Union 2.0 は `0.38.0` 以降）。版が足りなければそのテンプレートは開かず報告する。
- **ノートブック修正は必ず `colab/make_notebook.py` から行う。**
  - 直接 `.ipynb` を編集せず、`python3 colab/make_notebook.py` で `--check` 通過後に書き出す。
- **無料 T4 との線引き**:
  - MiniMax-H3 はシステム RAM 32〜64GB 以上が必須のため、無料 T4（RAM 12.7GB 固定）では推論不可。本番生成は Google AI Pro 契約者本人の A100 / L4 で行う。

## 2. ユニット消費を最小化する生成ワークフロー

1. **起動前にローカルで準備を完了させる（ユニット消費 0 の段階）**:
   - `bin/studio new <ジャンル>/<名前>` でプロジェクト作成
   - `brief.md` に 5〜10 ショット分の公式 3 ブロックプロンプトを先に書き切る（`minimax-h3-prompting` スキル参照）
   - R2V / I2V の参照画像は正立化・クロップして `refs/` に用意し、ドライブ運用なら事前に `Colab Notebooks/Live3D_work/projects/<ジャンル>/<名前>/refs/` へ配置
   - 同じ人物の寄りが続く場合は、髪型・衣装・照明を揃えた正面と斜めの参照を用意し、継ぎ目の前後で顔と前髪が合う位置を決める。視線先を演出表に記し、まばたきは息継ぎや間の動きとして指定する。
2. **起動とプリフライト確認（`colab-operator` スキルと併用）**:
   - 開始前に必ず残ユニット（`colab usage` または Colab 右上「リソース」）と消費レートを控える
   - ComfyUI 起動後、以下を確認する：
     - `GET /system_stats` が 200 OK
     - Colab プロキシ対策セルフチェック（`/api/userdata/workflows/...` 200 OK）
     - API 経由で独自ワークフローを投げる場合は、必ず事前に `GET /object_info/<NodeClass>` で必須引数を確認する（ComfyUI 0.46.0 では `SaveVideo` の `COMFY_DYNAMICCOMBO_V3` の `format` 指定が必須。省略すると `TypeError` になる）
3. **ハイブリッド生成（構図下見 → 清書でユニット 1.5〜2 倍節約）**:
   - **下見**: 構図・顔一致・カメラ動きの当たりを探す最初の 1〜2 回だけ `turbo_mode = True`（8 ステップ）で素早く確認（A100 で約 1〜2 分）
   - **本生成**: 当たりのシード・プロンプトが決まったら `turbo_mode = False`（20〜25 ステップ、1344×768、`fp16` Video VAE）で清書する
   - 1 セッションで複数ショットまとめて生成し、終わったら即停止する（毎回のモデル取得 5〜8 分のロスを減らす）
4. **終了時の 3 点停止確認（絶対遵守）**:
   - ① ランタイムを接続解除して削除（CLI なら `colab stop -s <name>`）
   - ② 「ランタイム → セッションの管理」（CLI なら `colab sessions`）で **自分のセッションの終了** を確認
   - ③ 自動再接続を防ぐため Colab ノートブックタブを閉じる

## 3. ローカル持ち帰り → 検品 → 結合 → レビュー

```bash
# 1. 生成動画をプロジェクトの clips/ へ配置（CLI の場合）
colab download -s <セッション名> /content/ComfyUI/output/<file>.mp4 projects/<ジャンル>/<名前>/clips/<shot>.mp4

# 2. 単体検品（仕様表示＋6コマ確認シート生成）→ 必ず画像を自分の目で開いて破綻チェック
bin/studio inspect projects/<ジャンル>/<名前>/clips/<shot>.mp4 --count 6
# 顔や目元に違和感がある時刻の前後を連続コマで確認
bin/studio inspect projects/<ジャンル>/<名前>/clips/<shot>.mp4 --at 2.250

# 3. assets.toml に出所（モデル・ワークフロー・シード・生成日）を記録

# 4. 結合・音量正規化（-16 LUFS）・自動 QC
bin/studio build <ジャンル>/<名前>
bin/studio qc <ジャンル>/<名前>

# 5. 独立レビュー用パッケージ作成 → 別コンテキストで AGENTS.md 基準により 8 点以上を確認
bin/studio review <ジャンル>/<名前>

# 6. 合格後、本番解像度で書き出し＆ final_sheet.jpg を目視確認
bin/studio build <ジャンル>/<名前> -q final

# 7. 完成動画を Google ドライブ「本多ミュージアム」へ保存（本番: 18taQJO3k_jzCRETmrauwUjzbh1-CyOF0 / 検証: 1E1e4rwt9Krni8J50WHITuciV5muaseNX）
#    直下へバラ置きせず、必ず <案件・企画フォルダ> 配下へ配置する（ローカル限定案件は除く）
AGY_ACCOUNT=thinkar.0.ai@gmail.com gdrive mutate mkdir "<案件・企画フォルダ>" --parent <本番or検証フォルダID>
cp output/<ジャンル>/<名前>/final/final.mp4 /tmp/YYYYMMDD_<名前>.mp4
AGY_ACCOUNT=thinkar.0.ai@gmail.com gdrive mutate upload /tmp/YYYYMMDD_<名前>.mp4 --parent <案件フォルダID>
rm -f /tmp/YYYYMMDD_<名前>.mp4
```

## 3.5 既存 MV 人物差し替えのハイブリッド役割分担（実測ベストプラクティス）

| カット種別 | 推奨モデル・設定 | ポイント |
|---|---|---|
| **近距離〜ミディアム歌唱アップ** | `MiniMax-H3 Ref2VA` + `h3_character_swap_v1.5.safetensors`（strength `1.0〜1.15`）+ Demucs ボーカル `AudioLock`（20 steps） | 短尺は 39f 末尾パディングで H3 ネイティブグリッドに揃える。激しい首振り時は顔アップ＋衣装の 2 枚参照＋`strength=1.15` |
| **複数人引き画・高アングル・長尺連続ダンス** | `Wan 2.2 Animate Mix Mode` + `relight_lora` + `lightx2v` 8-step + SAM2 / YOLO-pose | マスク内は必ず純黒 `(0,0,0)`。同衣装の引きダンスは **頭部〜首元限定マスク＋正面顔キーポイント補完** で後ろ向き反転・頭肥大を根絶。81f 超えは先頭 5f 重複の `continue_motion` 2 ウィンドウ接続 |
| **高速パン（100px/f 超）** | `Wan 2.2 Animate Mix Mode`（推論時のみ各フレーム 4 倍展開 → 中央フレーム抽出） | 4f 時間圧縮 VAE の黒階段エッジ滲みを回避 |

## 4. 実機トラブルシュート早見表

| 症状 | 原因 | 対処 |
|---|---|---|
| 左サイドバー「ワークフロー」から開くと HTTP 404 | Colab プロキシが `%2F` を `/` にデコード + `aiohttp` の単一セグメントルート | ノートブック起動ラッパー（`/content/launch_comfy.py` の `web.RouteDef.register` フック）を確認。回避策は「テンプレート」から開くか `USE_CLOUDFLARE = True` |
| サンプリング開始直前に OOM | テキストエンコーダ（Qwen3-VL）解放前に拡散モデル読込が重なる | 解像度を 0.4 MP へ下げるか長さを 5 秒以下に抑える。L4 で頻発する場合は A100 に変更 |
| `SaveVideo.execute() missing ... 'format'` | ComfyUI 0.46.0 の `COMFY_DYNAMICCOMBO_V3` 引数不足 | UI 上の公式テンプレートを使う。API 自動実行時は `/object_info/SaveVideo` で確認するか `SaveImage` + `ffmpeg` へフォールバック |
| `keep_audio = true` なのに QC で音声なし注意 | 生成動画に音声トラックがない（軽量別モデル使用等） | MiniMax-H3 の Audio VAE 出力を確認するか、ローカル音源を使う場合は `keep_audio = false` にして `[audio] bgm` で指定 |
| 停止したはずの Colab が動いている | ノートブックタブ復帰による自動再接続 | 「セッションの管理」で自分のセッションの終了を確認して、そのタブを閉じる |
