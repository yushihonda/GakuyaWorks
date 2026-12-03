# Live3D 制作・運用ガイド（エージェント向け）

動画生成は **Google Colab 上の ComfyUI + MiniMax-H3** を中心に行い、生成した動画（`clip`）や静止画（`image`）をローカルの `bin/studio` で 1 本の動画にまとめる。Windows の PowerShell では `bin/studio` に相当する `./bin/studio.cmd` を使う。使い方とディレクトリ構成は [README.md](README.md) を参照する。

## 課金防止とランタイム停止（最優先）

- **追加課金は一切行わない。** 使うのは Google AI Pro 等の加入済みプランに付属するコンピューティング ユニットのみ。Pay As You Go（追加購入）や上位プラン変更の画面には一切触れない。
- **実行前に必ず残ユニットを確認する。** Colab の「ランタイム → リソースを表示」で残ユニットが 0、または G4・A100・L4 のいずれも利用できない場合はランタイムに接続せず停止して報告する。
- **続けて生成するカットは同じ専用ランタイムで処理する。** セットアップ、生成、短い確認、次の生成、保存・持ち帰りまでを一続きにし、予定分を保存したらローカルでの編集や独立レビューの前に終了する。
- **全件終了、作業中断、長い待機、復旧できないエラーのときは自分のランタイムを停止する。** 以下を確認する。
  1. 「ランタイム → ランタイムを接続解除して削除」（`colab` CLI の場合は `colab stop -s <name>`）
  2. 「ランタイム → セッションの管理」（CLI の場合は `colab sessions`）で **自分が作成したセッションが消えたこと** を確認。Antigravity などの併走セッションはそのまま運用する
  3. ブラウザの自動再接続を防ぐため、使い終わったノートブックタブを閉じる（またはノートブックから離脱する）
- **停止確認を聞かれたときは過去の記録で答えず、必ずリアルタイムで「セッションの管理」（または `colab sessions`）を確認する。**
- ノートブックを直すときは [colab/comfy_minimax_h3.ipynb](colab/comfy_minimax_h3.ipynb) を直接編集せず、[colab/make_notebook.py](colab/make_notebook.py) を修正して `--check` 通過後に書き出す。

## 制作の段階を飛ばさない

各段階の成果物を確認してから次へ進む。ユニット消費と手戻りを減らすため、企画とプロンプトを先に固めてから生成する。

| 段階 | 成果物 | 進んでよい条件 |
|---|---|---|
| 1. 企画・演出設計 | `projects/<名前>/brief.md`（＋必要に応じ 3D プリビズ） | 目的・視聴者・尺・雰囲気・見せ場に加え、固定層（キャラ定義・空間/光・参照キャラシート）と各カットのカメラワーク・大気演出が書かれ、利用者が了承している（`.agents/skills/cinematography-director/SKILL.md` 参照）。空間整合やカメラ軌道が複雑な案件は `.agents/skills/blockout-previs/SKILL.md`（`bin/blockout`）でローカル 0 ユニットの 3D 絵コンテを事前確認する |
| 2. ショット表 | `project.toml` | 1ショット1つの狙い。各ショットに制御レベル（A: T2V / B: R2V / C: I2V・マルチフレーム / D: Fun ControlNet）が付いている。尺の合計が企画どおり |
| 3. 素材生成 | Colab（ComfyUI + MiniMax-H3）の出力 `.mp4` | 1ショットずつ生成し、コマを抜いて破綻（崩れた手・溶けた文字・途中変形）がないことを確認している |
| 4. 結合・調整 | `bin/studio build <project>` | ショットのつなぎ・色味・明るさ・ナレーション／BGM のバランスがそろっている |
| 5. 検査 | `bin/studio qc <project>` | NG が 0 件。注意は理由を説明できるものだけ残す |
| 6. レビュー | `bin/studio review <project>` → 独立レビュー | 総合 8 点以上、QC の NG が 0 件、企画の必須条件を満たし、視聴を損なう破綻がない。修正を続ける条件は下記の採点手順を参照 |
| 7. 本番出力・納品 | `bin/studio build <project> -q final` | 本番解像度で `final.mp4` と `final_sheet.jpg` を目視確認し、案件で指定した納品先に保存済み |

- **完成動画の保存先**。ローカル限定案件は `USE_DRIVE = False` で作業し、生成物を手元の PC に持ち帰って書き出す。ドライブ納品案件は本番書き出し（`-q final`）後に `AGY_ACCOUNT=thinkar.0.ai@gmail.com gdrive mutate upload` で Google ドライブの **`本多ミュージアム`**（親フォルダ ID: `1zu-cpXPuSIMj1UYkLoB8EbTerfaDoWdY`）へ保存する。
  - **階層ルール（本番・検証とも共通）**:
    - **本番動画**: `本番動画`（ID: `18taQJO3k_jzCRETmrauwUjzbh1-CyOF0`） → **`<案件・企画フォルダ>`** → `YYYYMMDD_<動画名>.mp4`
    - **検証動画**: `検証動画`（ID: `1E1e4rwt9Krni8J50WHITuciV5muaseNX`） → **`<案件・企画フォルダ>`** → `YYYYMMDD_<動画名>.mp4`
  - 同一案件・同一企画の比較バージョンや別尺動画は必ず同じ `<案件・企画フォルダ>` 内にまとめ、`本番動画` / `検証動画` 直下へ動画ファイルをバラ置きしない（該当フォルダが未作成なら `gdrive mutate mkdir "<案件名>" --parent <親ID>` で作成してからアップロードする）。
  - 中間生成素材や途中作業用ファイルは `本多ミュージアム` へ入れず、これまで通り `Colab Notebooks/Live3D_work/` 側で管理する。
- 分からない雰囲気・構成・優先順位は、生成を始める前に利用者へ質問する。
- 「できました」と報告する前に、必ず出力画像（または抜き出したコマ）を自分の目で開いて確かめる。コマンドやセルが成功しただけでは完了ではない。
- 自分で作ったものを自分で合格にしない。レビューは必ず別コンテキスト（サブエージェント等）に依頼する。

## ComfyUI + MiniMax-H3 の生成方針

- **画質を優先する**: 1344×768（縦なら 768×1344）、長さ 5 秒前後、20〜25 ステップ、CFG 1.0、Turbo はオフ（構図の下見にのみ使用可）、`int8_convrot` 本体 + `fp16` Video VAE を使用、キャッシュやサードパーティ高速化ノードは入れない。長い場面は 5 秒前後の短いショットに分ける。
- **カメラの軌道が重要なカット**は Blender または `bin/blockout` で動き出し、速度、停止位置、被写体と背景の関係を先に決める。Blender の深度動画は H3 のガイド版へ渡す。振付や手足の位置を優先するカットではポーズ動画も選択肢にする。ブレの比較は背景全体の揺れと、輪郭・顔・手だけが変形する破綻を区別して確認する。
- **顔が見える複数カット**では、実際の髪型・衣装・照明で顔を確認した正面と斜めの参照を先に揃える。同一場面の分割では前後の顔・前髪・光を確認する。視線の対象と移す時刻、息継ぎ等のまばたきを演出表に書き、[人物の連続性と目元](README.md#人物の連続性と目元)に沿って確認する。
- **プロンプトは MiniMax-H3 公式の 3 ブロック形式で書く**:
  - `integrated_multimodal_description: [Shot 1] ...`（場面全体・`<Picture 1>` 等の参照指定・具体的なカメラと動き・セリフや歌唱は `<d>[Japanese] ...</d>`）
  - `overall_soundscape: ...`（環境音・効果音・ライブ演奏の生音）
  - `non_diegetic_music: ...`（映像外 BGM。現場音のみなら `N/A`）
  - 顔が画面内で小さすぎると溶けやすいため、人物主役のカットはミディアムクローズアップ〜バストアップ中心にする。
- **受け取った動画の扱い**:
  - `projects/<ジャンル>/<名前>/clips/` 等に置き、`backend = "clip"` で取り込む（MiniMax-H3 の生成音声を活かす場合は `keep_audio = true`）。
  - 出所（使用モデル・ワークフロー・生成日など）を `projects/<名前>/assets.toml` に書く。
  - 必ずコマを抜いて目視確認し、崩れた手・溶けた文字・途中で形が変わる物・不自然なちらつきがあればプロンプトやシードを調整して作り直す。
  - 前後のショットと明るさ・色温度がそろっているかを確認する。
- **ライセンス**: 公開する動画には AI 生成映像を含むことを明示する。EU・英国・韓国・米国向けには使えない。商用利用の前に、ライセンス原文を利用者に確認してもらう。

## 音・素材

- X の公開投稿を制作調査に使うときは、`bin/studio x-post <投稿URL>` で X 公式の埋め込みを読み、出典には元の投稿 URL を残す。[README の手順](README.md#x-の公開投稿を制作調査に使う)

- ナレーションは 1 ショットに 1 つ、ショットの尺に収める（`fit_narration = true`）。Colab で作った wav は `narration_src` に書く（macOS `say` は使わない）。歌は `[audio] bgm` に置き、そのショットは `keep_audio = false` にする。
- 日本語の話し声は [colab/voice_irodori.ipynb](colab/voice_irodori.ipynb)。声と台詞の候補を試聴し、採用した 48 kHz WAV を `narration_src` に使う。[colab/voice_drama3.ipynb](colab/voice_drama3.ipynb)（G4、Drama 3 日本語版）は演技の比較にも使える。音声ノートは [colab/make_audio_notebooks.py](colab/make_audio_notebooks.py) で書き出す。
- 日本語の歌は [colab/music_yue2.ipynb](colab/music_yue2.ipynb)（L4、A100 または G4）。ひらがなと語の区切りを使い、候補の歌い回し、歌詞、曲の終わり方を試聴してから採用テイクを決める。歌の比較には [colab/music_minimax3.ipynb](colab/music_minimax3.ipynb) も使える。
- 音声専用 Colab セッションの利用は Google AI プラン付属のユニット内で行う。外部音声生成 API、ユニットの追加購入、従量課金は使わない。併走の指定があるときは音声用セッションだけを停止し、その終了を確認する。
- 音量の正規化（-16 LUFS）とナレーション中の BGM ダッキングは自動で入る。
- 外部素材（生成動画・静止画・音）は `projects/<名前>/assets.toml` または `assets/manifest.toml` に出所とライセンスを書いてから使う。
- 追加のダウンロードやインストールは、必ず利用者の許可を得てから行う。

## 独立レビューの採点手順・姿勢

`bin/studio review <project>` が生成した `request.md` を使って、制作とは別のコンテキストで厳しく採点する。

1. `request.md` を読み、完成動画を音付きで確認し、記載されたシート画像（全体・各ショット）をすべて開く。確認できた範囲を明記する。
2. `brief.md` と `qc.json` を確認し、必要なら `ffmpeg -y -ss <秒> -i <final.mp4> -frames:v 1 -update 1 <出力.jpg>` で該当時刻のコマを抜き出して確認する。
3. 以下の観点で、企画に必要な品質に届いているかを採点する。視聴を損なう破綻が残っていれば不合格とする。
   - **生成破綻**: 崩れた手や顔、溶けた文字、途中で形が変わる物、不自然なモーフィングやちらつき
   - **光と色**: 白飛び、黒つぶれ、ショット間での明るさ・色温度の急な飛び
   - **構図とカメラ**: 狙いの明確さ、動き出し・緩急・止まり方、ぶれや端での切れ
   - **つながり**: 前後ショットの雰囲気・時間帯・つなぎ方の自然さ
   - **人物と目元**: 継ぎ目の連続シートで輪郭・前髪・光を比較する。顔の寄りは通常再生と `bin/studio inspect VIDEO --at SECONDS` で両目の視線、閉じて開くまばたき、口元を確認する。顔が小さいなどで見えない箇所は確認不能と記録する。
   - **音と文字**: セリフ・歌・動作音や、企画で指定した拍と画のタイミング、文字の可読性
4. 修正前の動画がある場合は `--previous` で指定し、修正対象とその前後を、同じ見せ場や音の位置で再生して比較する。修正の効果と、顔・向き・動作・同期など維持したい点の悪化を個別に記録する。前の動画がなければ、前回の記録を手がかりに指摘を確認し、実物で見比べていない差は比較不能とする。
5. 今回変えた要因、比較の結論、直すべき点を効果の大きい順に最大 5 つ（場所・問題・直し方）記録し、指定の `round_N.md` に保存する。次の修正は最優先の問題を一つ選び、変える要因と維持する条件を生成前に決める。レビュー担当は設定ファイルや素材を書き換えない。
6. 合格条件を満たしたら、軽微な好みの差で修正を続けない。同じ方針で 2 回連続して目に見える改善が得られなければ、参照素材、動作制御、編集などの方針を見直す。3 回目でも合格に届かなければ、残る問題と別の検証方法を示して利用者に相談する。

## これまでの学び

検証や失敗から分かったことを 1 行ずつ記録する（何が起きたか → どう防ぐか）。

- `colab new` は割り当ての `503` を内部で再試行するため、外側の制限時間に先に達するとサーバーの応答が見えないことがある → 切り分け時は `COLAB_CLI_ASSIGN_RETRIES=0` を指定し、試行ごとに応答と経過時間を記録する。`colab sessions` で新規割り当てがないことを確認し、時間を空けて次の候補を試す。
- WSL のユーザーサービスが終了すると Ubuntu のキーチェーンが再ロックされ、Colab CLI のコマンドごとに解除画面が出ることがあった → Windows では `bin/colab-wsl.cmd --login` で ADC を一度設定する。キーチェーンがロックされた状態でも `usage` と `sessions` が通ることを確認済み。
- Windows の FFmpeg で 124 コマ・24 fps の動画を結合すると、音量調整と再サンプリング後の音声が約 33 ms 短くなり `-shortest` で末尾 1 コマが欠けた → ミックスの最後でサンプル数を予定尺にそろえ、`ffprobe` で最終ファイルの映像コマ数と両ストリームの尺を確認する。

- Diffusers 0.43.0 の MiniMax Music 3 は生成音を NumPy 配列で返すことがあり、`detach()` 前提だと推論後の WAV 保存で止まる → Tensor と NumPy 配列の両方を受け付け、48 kHz WAV に書き出す。
- Colab の監視セル（`WATCH`）で ComfyUI API が例外を出し続けると `continue` により時間上限・無操作判定が飛ばされて自動停止しない恐れがあった → 例外時でも経過時間判定を必ず回し、API 連続エラー 10 回でも自動停止するよう修正し、`make_notebook.py --check` にシミュレーション検証を組み込んだ。
- macOS の非対話シェルでは `/opt/homebrew/bin` が `PATH` に入らず `bin/studio` や `ffmpeg` が見つからないことがあった → `bin/studio` と `studio/tools.py` で `/opt/homebrew/bin`・`/usr/local/bin` をフォールバック探索するようにした。
- Colab の「アップロード」画面での自動ファイル選択は内蔵ブラウザの保護対象でブロックされることがある → ノートブックの選択のみ利用者がブラウザ画面で行い、以降の検証へ進む。
- Google AI Pro に加入していても、無料トライアル中・ファミリー共有メンバー・別アカウント契約・特典未反映などの場合は Colab 側の残ユニットが 0 のままになる → セル実行前に必ず「ランタイム → リソースを表示」で残ユニットと A100/L4 の有効状態を確認する。
- Colab 内蔵プロキシ（`*.prod.r.colab.dev`）が URL の `%2F` を `/` にデコードするため、ComfyUI の左サイドバー「ワークフロー」から保存済み JSON を開くと HTTP 404 になった（また `aiohttp==3.14.5` の `add_routes` は `UrlDispatcher.add_route` を経由せず `web.RouteDef.register` を呼ぶ）→ 起動ラッパー（`/content/launch_comfy.py`）で `web.RouteDef.register` をフックして `/userdata/{file:.+}` を追加登録することで実機 200 OK を確認済み。
- ComfyUI 公式テンプレートの `VAELoader` を `fp16` に書き換える際、`widgets_values` だけでなく `properties.models` のメタデータも置換しておくと UI のモデル不足表示も一致する。
- ComfyUI 0.46.0 の `SaveVideo` ノードは `COMFY_DYNAMICCOMBO_V3` の `format` 指定が必須（API 経由で省くと `TypeError`）→ API 実行時はフラットに `"format": "auto", "codec": "auto"` を渡すと HTTP 200 で通る（映像 h264 + ステレオ音声 aac 32kHz 出力を G4 実機で確認済み）。
- ComfyUI 0.47.0 の `Drama3Generate` は API に入れ子の `voices` を渡すと参照音声なしで進む → `"voices.voice0": ["7", 0]` と平坦な入力名で `Drama3EncodeVoice` の出力を接続する。A100で参照エンコードと同じ声での生成を確認済み。
- Google AI Pro の Colab コンピューティング ユニット（月 200 CU）は契約管理者本人のみ対象でファミリー共有メンバーには付与されない。また MiniMax-H3 はモデル精度を下げてもシステム RAM 32〜64GB 以上が必要なため、無料 T4（RAM 12.7GB 固定）では推論不可（本番生成は契約者アカウントの A100 / L4 / Pro+ の G4 で行う）。
- ブラウザ経由の Colab 操作はセッション再認証やファイルダウンロード・アップロード制限に引っかかりやすい → `colab` CLI（`google-colab-cli`）の `usage` / `upload` / `download` / `stop` / `run` を使うと安全かつ確実に完結する（手順は [.agents/skills/colab-operator/SKILL.md](.agents/skills/colab-operator/SKILL.md) を参照。なお `colab new` は未認識 `--gpu` 名をサイレントに A100 へフォールバックする罠があるため必ず正式名を指定する）。
- Colab で「ランタイムを接続解除して削除」した後も、ノートブックタブに戻ると再接続されることがあった → 「セッションの管理」で自分のセッションの終了を確認して、そのタブも閉じる。
- Colab Pro+ で A100 / L4 が混雑により `colab new` が `503 Service Unavailable` になる時間帯でも、`--gpu G4`（NVIDIA RTX PRO 6000 Blackwell・VRAM 96GB / RAM 177GB・実測 11.20 CU/hr）は確保できることがある。実機比較（MiniMax-H3 R2V 1344×768・124f/5.17s・20 steps・Turbo OFF・`fp16` Video VAE・`beta` scheduler・`ref_image_size="max"`・ピーク VRAM 42.2〜45.2GB）では、**G4 が 8.40s/it（190.5 秒・11.20 CU/hr）** に対し **A100-80GB が 15.08s/it（326〜341 秒・10.99 CU/hr）** となり、時間単価はほぼ同じまま G4 の方が約 1.8 倍高速で 1 本あたりのユニット消費が少ない。また `colab exec` は無出力 30 秒でタイムアウトするため、起動待機を伴う実行時は `--timeout 180` 以上を付ける。
- 日本時間 16:00〜20:00 頃に G4 / A100 / H100 が連続 `503` になる場合でも、`--gpu L4`（VRAM 24GB / RAM 53GB・`2.33 CU/hr`）は確保しやすく、`ref_image_size="match"` 自動切替により 1344×768・141f・20 steps・`fp16` Video VAE・2 アングル参照＋AudioLock を OOM ゼロ（ピーク 22.3GB）で完走できた（実測 `69.4s/it`・約 24.5 分/本、4 本合計約 7 CU）。L4 実行時は 1 本あたりのスクリプト側タイムアウトを `2400s` 以上に設定する。
- ComfyUI `0.46.0` の `MiniMaxH3` は `audio_denoise_mask` / `scale_latent_inpaint` をネイティブ実装しているため、`audio_vae.encode(wav[:1].movedim(1, -1))`（32kHz）＋完全同形状の `NestedTensor` `noise_mask`（video=1.0, audio=0.0）を渡すカスタムノード（[colab/cli_scripts/setup_h3_audiolock.py](colab/cli_scripts/setup_h3_audiolock.py) の `MiniMaxH3AudioLatentLock`）で実音源ロック精密リップシンクが成立した（4 カット全編で本編連続音声との相互相関 `r=0.888〜0.973`・遅延 `±20ms`＝半フレーム以内を達成）。
- 同一 Colab セッションに対して `colab upload` を並列実行しながら同時に `colab exec` を投げると Jupyter WebSocket が切断（`RuntimeError: Connection was lost.`）することがあった → アップロード完了後に `colab exec` を単独実行する。
- プロンプトに否定表現（`no shadow across his chin`・`no text or logo` 等）を書くと逆にその語（影・ロゴ）が活性化し、全カットで顎・白 T・ギター表面に実在しない垂直マイクスタンドの濃いゴーストシャドウが出た → 必ず肯定表現（`soft even diffused concert front fill lighting`・`unbranded plain dark wooden headstock`）で書き、エンドステージの切り返し（客席側カット）は正面顔ではなく肩越し・後方 3/4 アングルで視線の先に客席を配置する。
- `colab new --gpu G4` は混雑時に無応答になることがある → 60〜90 秒で応答がなければ中断し、今回のセッションが割り当てられていないことを `colab sessions` で確認して `--gpu A100` または `--gpu L4` に切り替える。複数ファイルは `.tar.gz` にまとめて転送し、`exec -f <file>` と転送は個別に実行する。
- ComfyUI `0.46.0` の `/history/<pid>` の `outputs` には `SaveVideo` だけでなく `LoadVideo` の入力プレビューも混在するため、先頭要素を拾うと `output/` 配下コピーが失敗する（また `/queue` や `/interrupt` は空ボディを返す） → 必ず `SaveVideo` のノード ID を明示参照し、POST 応答は空文字を許容してパースする。
- 既存 MV の人物差し替えは汎用動画生成（MiniMax-H3 V2V）で全カット再生成すると構図ドリフト・他メンバー変化・誤字・高コスト（19 秒で `13.11 CU`）を招く → 差し替え専用モデルを役割分担して使うと半額以下（`7.81 CU`）かつ高忠実に仕上がる：**近距離〜中距離の本人転写**は `Wan-Animate-2`（`WanAnimate2ToVideo` + `lightx2v` 8-step CFG 1.0 + `WanAnimate2Cache(cpu, int8)` + `TrimVideoLatent`、A100-40GB `1280×720` で 46〜128 秒/本）、**複数人引き画・高速パン・小道具保持**は `Wan 2.2 Animate Mix Mode`（`WanAnimateToVideo` + `wan2.2_animate_14B_relight_lora_bf16` + `lightx2v` 8-step + `shift=8.0` + SAM2 対象マスク、36〜66 秒/本）。
- `Wan 2.2 Animate Mix Mode` の実機必須規約 3 点：① `background_video` のマスク領域内は必ず純黒 `(0, 0, 0)` にする（背景色で埋めると人物ごと消去される）、② 高速パン（100px/f 超）は 4 フレーム時間圧縮 VAE で黒階段エッジが滲むため推論時のみ各フレームを 4 倍展開（`7f→29f`）して独立時間ラテントへ整列させてから中央フレーム（`oi*4+2`）を抽出する、③ 引き画で人物が後ろ向きになるのを防ぐため頭部〜上肩マスク＋正面キーポイント明示＋前面マント除外を行う。
- 歌唱・会話カットの人物差し替えでは無音モデル（Wan-Animate-2）だと口元と音声のズレ・表情の硬さが出る → **`MiniMax-H3 Ref2VA` ＋ `akatz-ai/MiniMax-H3-Character-Swap-LoRA`（`h3_character_swap_v1.5.safetensors`, 155MB, strength 1.0）＋ 実ボーカル `AudioLock`（20 steps 非蒸留）** を使うと、L4（`2.33 CU/hr`・ピーク VRAM 21.1GB・8 カット合計 `2.66 CU`）で実写級の歌唱リップシンク・生きた表情・1 パス複数人グループ差し替え（Cut 04 / 06 / 09 / 10）が成立する。なお元動画の文字テロップまで忠実に保持するため、テロップ差し替え対象カットは事前に文字消去した動画ガイドを入力する。
- `MiniMax-H3` の出力フレーム数は離散グリッド（`39f` / `56f` / `73f` ＝ 17f 刻み＋5）になるため、39f 未満の短尺カットをそのまま入力すると余剰フレームへ勝手な別カット（参照画像アップ等）や末尾 1 コマの参照フラッシュが混入する → 短尺カットは入力ガイド動画を末尾フレームで **厳密 39f パディング** して `length=39` で生成し、さらに引き画（顔が画面内で数十 px の複数人ダンス）には H3 単体を使わず（顔参照による 1.5 倍頭肥大・浮きが起きるため）`Wan 2.2 Animate Mix Mode` へ役割分担する。
- 激しい K-POP ダンス等の複数人引き画・長尺連続カット（137f）を `Wan 2.2 Animate Mix Mode` で差し替える際、全身マスクだと 180 度後ろ向き反転が起きやすく、`continue_motion` 連結で `video_frame_offset` を単純加算すると数フレームずつ時間ズレが蓄積する → 衣装が同一のダンス引き画は **「頭部〜首元のみの限定マスク（白道着等の身体・手足・他メンバーは 100% 元ピクセル保持）＋正面顔キーポイント補完＋先頭 5f 重複の 2 ウィンドウ（77f + 65f → `fr2[-60:]` で厳密 0 フレームズレ整列）」** を使うと後ろ向き 0%・頭肥大 0%・分割ワープ 0% で安定する。近距離の激しい首振りアップ（Cut 04 / 10）は `H3 Character Swap LoRA V1.5 (strength 1.15)` ＋ 2 枚参照（顔アップ＋衣装全身）＋ `AudioLock` と組み合わせるハイブリッド構成が最も高品質（ILLIT 17.5s で Round 3 `8.6/10` PASS）。
