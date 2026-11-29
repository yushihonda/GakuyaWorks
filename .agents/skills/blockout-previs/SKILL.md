---
name: blockout-previs
description: ローカル 0 ユニットで 3D プリビズ（shrimbly/blockout）を組み立て、カメラワーク・空間配置・カット境界・ビート同期を絵コンテ PNG とガイド動画 MP4 で事前検証してから MiniMax-H3 へ渡すスキル。複数カットの空間整合が重要な案件やカメラ軌道を作り込みたい案件の段階 1〜2 で使う。
---

# Skill: 3D プリビズ事前構成（Blockout → MiniMax-H3）

Colab の GPU ユニットを 1 CU も消費する前に、ローカル Mac のブラウザ（Three.js・`bin/blockout`）上で **3D セット・人物マネキン・カメラ軌道・カット割り・ビート同期** を組み立てて視覚確認し、そのまま MiniMax-H3 の設計図（絵コンテ・秒数ブリーフ・必要ならガイド MP4）へ落とす手順。

> [!IMPORTANT]
> **有料 API 禁止（非課金原則）**: `tools/blockout/skills/blockout-render/` に同梱されている `seedance-2.5-reference.json`（`ByteDance2ReferenceNodeV2`）や Comfy Cloud は **有料クレジット課金ノード** のため絶対に使わないこと。Blockout は **ローカル 3D プリビズ・絵コンテ・ガイド MP4・秒数ブリーフ生成のみ** に使い、本番動画生成は必ずうちの **Colab（ComfyUI + MiniMax-H3）** で行う。

## 1. いつ使うか（判断基準）

- **使うべき案件**:
  - ライブ会場・室内・街中など、**複数カット間で「誰がどちらを向いて背後に何があるか」の空間整合を絶対に崩したくない案件**（例：エンドステージの切り返しショット）
  - オービット・クレーン・ドリーズーム・急な切り返しなど、**テキストだけでは狙い通りになりにくいカメラワーク** を含む案件
  - 音楽ビートに合わせてカット割り・サイズ差（ジャンプカット防止）を事前に固めたい案件
- **スキップしてよい案件**:
  - 単発 1 カット 5 秒の単純なテスト生成

## 2. 起動と基本コマンド（すべてローカル・0 ユニット）

リポジトリ直下から `./bin/blockout`（中身は `tools/blockout/bin/canvas.mjs`）を実行する。

```bash
# サーバー起動（http://127.0.0.1:5317）※レンダリング系にはブラウザタブ接続が必要
./bin/blockout serve        # バックグラウンド起動時は isDaemon=true または別プロセス
./bin/blockout status       # サーバー・ブラウザ接続状態の確認
./bin/blockout ls           # 現在のオブジェクト・ショット・カメラキー一覧

# 1. 空間と人物を 1 つの 3D セットに配置（メートル単位、Y=上、地面 y=0、person は +z 向き）
./bin/blockout ops previs_set.json   # 複数オブジェクトは ops JSON で一括適用

# 2. 複数ショット（同じ 3D セットを共有・カメラだけ切替）
./bin/blockout meta --width 1344 --height 768
./bin/blockout timeline --duration 5.33 --fps 24
./bin/blockout shot-add --name "Cut 2 Reverse" --blank

# 3. プリセットカメラワーク（pan / tilt / orbit / push / truck / crane / dolly-zoom / dutch）
./bin/blockout cam push --by 1.2 --t 0 --over 5.33 --ease easeInOut
./bin/blockout cam orbit --angle 45 --around vocalist --t 0 --over 5.04 --ease easeInOut

# 4. 音楽ビート合わせ（任意）
./bin/blockout audio projects/<ジャンル>/<名前>/audio/chorus_1st.wav
./bin/blockout audio --beats

# 5. 確認と書き出し（必ず画像を開いて目視確認する！）
./bin/blockout storyboard --frames 6       # ショット確認シート PNG
./bin/blockout brief --timeline            # 秒単位のカメラ軌道・カット境界ブリーフ
./bin/blockout export                      # 全体または各ショットのガイド MP4
```

詳細な全コマンド仕様は [tools/blockout/skills/blockout/SKILL.md](../../../tools/blockout/skills/blockout/SKILL.md) および [tools/blockout/skills/blockout/references/api.md](../../../tools/blockout/skills/blockout/references/api.md) を参照する。

## 3. Live3D（MiniMax-H3）への繋ぎ方（3 パターン）

1. **設計図＋プロンプト精度向上（最小コスト・最も汎用的）**:
   - `storyboard` PNG を目視し、**空間整合（背景ワープなし）・サイズ差（ジャンプカットなし）・被写体の向き** を 0 ユニットで確定してから `brief --timeline` のカメラ軌道・レンズ mm を `brief.md` と MiniMax-H3 プロンプトへ転記する。
2. **レベル B（R2V `<Video 1>` 動き・カメラ参照）**:
   - 各 5 秒ショットの 3D ブロックアウト MP4 を `projects/<ジャンル>/<名前>/refs/previs_shot01.mp4` に置き、キャラシート（`<Picture 1>`, `<Picture 2>`）と合わせて `MiniMaxH3ReferenceToVideo` に渡す。
3. **レベル D（Fun ControlNet Union による構図・カメラの誘導）**:
   - Blender の深度動画、またはブロックアウトから抽出した深度・線画・ポーズ動画を `H3_fun_controlnet_guide_高画質`（`DOWNLOAD_CONTROLNET = True`）へ渡す。Blender からの書き出しは [README の手順](../../../README.md#blender-で動きを決めて-h3-に渡す) を参照。通常の色付きプリビズ MP4 は R2V の参照に使える。ガイドへの追従と出力の見栄えはそれぞれ比較する。

## 4. 事前構成レビューのチェックリスト（GPU 起動前に必ず確認）

- [ ] 全カットの `storyboard` PNG を自分の目で開いて確認したか
- [ ] エンドステージ等の空間配置が全カットで矛盾していないか（切り返しで人物の向きと背景が整合しているか）
- [ ] 連続するカット間で画面サイズ・アングルに十分な変化があるか（ジャンプカットにならないか）
- [ ] 解像度・FPS が本番と一致しているか（横 `1344×768` / 縦 `768×1344`・`24fps`）
- [ ] 確認が終わったら不要な `blockout` バックグラウンドサーバーを放置しないこと
