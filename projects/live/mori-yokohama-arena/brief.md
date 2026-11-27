# 企画: 森 横浜アリーナ ライブ検証（ジャンル: live）

## 目的

参照人物写真（`refs/mori_ref_face.jpg`）と ComfyUI + MiniMax-H3（`H3_r2v_高画質`）を使い、横浜アリーナ級の巨大ステージで格好良くライブ演奏・歌唱する映像を技術検証する。

## 視聴者と公開先

- 誰が見るか: 制作者本人・関係者内での確認のみ（**非公開・私的検証用**）
- 著作権・肖像権メモ:
  - 参照人物写真は手元確認用（`.gitignore` 対象）
  - 楽曲イメージ（スピッツ『チェリー』）は著作物のため、**手元検証のみとし外部公開しない**。MiniMax-H3 のテキストプロンプトでは既存曲の正確なメロディ・歌詞は再現されないため、90 年代日本の爽やかなアコースティック＆ギターロック風の歌唱表現で生成する（手元の検証用音源をローカルで重ねる場合は `project.toml` の `keep_audio = false` にして `[audio] bgm` で指定）。

## 仕様

- 尺: 約 21.2 秒（利用者提供音源の 1 番サビ `01:02.75〜01:23.95` を途切れなく 1 本で繋げ、フレーズ境界に合わせた 4 カット構成：`5.35s` / `5.05s` / `5.15s` / `5.65s`）
- 音声: `keep_audio = false`、`[audio] bgm = "audio/chorus_1st.wav"` で 21.20 秒途切れなく連続再生（私的検証のみ・外部公開不可）
- 解像度・FPS: 横 1344×768、24fps（MiniMax-H3 高画質設定、Turbo オフ、20 ステップ、CFG 1.0、`beta` scheduler、fp16 Video VAE、`ref_image_size="max"`）
- Colab 出力先設定: `PROJECT_PATH = "live/mori-yokohama-arena"`、`DOWNLOAD_REF2V = True`
- 使用ワークフロー: `H3_r2v_高画質`（制御レベル **B**: 人物・衣装・歌。`<Picture 1>`: `refs/mori_ref_face.jpg` + Native Audio Latent Lock で実音源とフレーム単位リップシンク同期。もし途中構図が滑る新規カットを作る場合のみ 1 段上げてレベル **C** の `H3_multiframe_reference_高画質` で始点・1.5 秒(36f)・終点を固定する）
- 空間・小道具統一: 全 4 カットでエンドステージ型横浜アリーナ配置（本人前方に客席・背後にアンバー＆コバルトブルー照明とステージ）、黒ジャケット＋白 T シャツ＋茶色レザーストラップのアコースティックギター、口元を遮らない単軸ストレート黒マイクスタンドで統一。カット 3・4 では銀の紙吹雪と爽やかな笑顔・客席ライトボケを演出。

## 雰囲気

- 一言でいうと: 満員の横浜アリーナでスポットライトを浴びて熱唱する爽やかで熱い 90 年代風 J-Rock ライブ
- 光と色: 深い夜空ブルー〜アンバーのスポットライト、客席一面のペンライトとスマホライト、わずかなステージスモークと逆光のレンズフレア
- 衣装・小道具: 黒のスマートなジャケットに白 T シャツ、スタンドマイク＋アコースティックギター
- 顔崩れ防止: MiniMax-H3 は遠景で顔が小さいと溶けやすいため、主役が映るカットはバストアップ〜ミディアムショット中心にする

## ショット構成と MiniMax-H3 公式構造化プロンプト案

> ComfyUI のプロンプト欄へそのまま貼り付けて使える **MiniMax-H3 公式の 3 ブロック形式**（`integrated_multimodal_description:` / `overall_soundscape:` / `non_diegetic_music:`）。
> セリフや歌唱フレーズを口の動きと同期させたい場合は `<d>[Japanese] 歌詞やせりふ</d>` を入れる（下の例は著作権に配慮したオリジナル風の爽やかな日本語フレーズ。手元の私的検証で差し替えることも可能）。

### Shot 1 (`opening_wide` / 5s): ステージ中央・熱唱のミディアムクローズアップ（最初の検証ショット）

```text
integrated_multimodal_description: [Shot 1] Live-action 35mm concert film. The young Japanese man from <Picture 1> (S1), wearing a sleek dark black jacket over a clean white t-shirt, stands at center stage of a packed, massive Yokohama Arena concert hall with an acoustic guitar strapped across his shoulder, leaning toward a stand microphone with charismatic energy. Warm golden-amber and deep cobalt-blue concert spotlights cut through light stage haze, sharply illuminating his face and hair while tens of thousands of cheering fans hold glowing lights across the huge dark tiered arena behind him. The camera begins at a slightly low heroic medium close-up and smoothly orbits slightly right while pushing in slowly with shallow depth of field and subtle natural lens flare. Strumming the acoustic guitar rhythmically, (S1) smiles brightly and sings passionately into the microphone, <d>[Japanese] 春の風に吹かれて、君と描いた未来へ走り出すよ</d>

overall_soundscape: Crisp live acoustic guitar strumming, driving live band drums and bass reverberating inside a massive indoor arena, clear bright Japanese male rock singing through a live stage microphone with natural hall reverb, and warm waves of cheering from tens of thousands of concertgoers.
non_diegetic_music: N/A
```

### Shot 2 (`crowd_back` / 5s): ステージ後方からの逆光ワイド〜横顔ショット

```text
integrated_multimodal_description: [Shot 1] Live-action cinematic concert film. Framed from slightly behind and to the side of the young Japanese male singer from <Picture 1> (S1) on the vast center stage of a packed Yokohama Arena, wearing a black jacket over a white t-shirt and playing an acoustic guitar. Ahead of him stretches an enormous darkened stadium filled with tens of thousands of fans waving tiny glowing lights like a sea of stars beneath towering lighting trusses and sweeping amber and blue beams cutting through gentle concert haze. The cinema camera glides smoothly around his shoulder into a crisp three-quarter profile of his face as he nods to the beat and turns toward the glowing crowd with a joyful, confident expression while strumming energetically.

overall_soundscape: Full-band live Japanese pop-rock arena performance with bright strumming acoustic guitar, warm electric bass, punchy live snare and cymbals, reverberating arena acoustics, and ecstatic crowd applause and cheers.
non_diegetic_music: N/A
```

### Shot 3 (`chorus_closeup` / 5s): サビの盛り上がり・エモーショナルなキメカット

```text
integrated_multimodal_description: [Shot 1] Live-action 35mm concert film. Heroic medium close-up of the young Japanese male vocalist from <Picture 1> (S1) singing the uplifting climax on the Yokohama Arena stage under radiant golden backlighting and shimmering bokeh of thousands of arena lights behind him. Wearing his sleek black jacket and white t-shirt with a glowing rim light across his shoulders and hair, light perspiration catches the spotlight as floating silver confetti drifts slowly through the air. A smooth handheld cinema camera gently pushes in toward his expressive face as (S1) looks out over the arena, lifts his chin slightly, and sings with soaring emotion into the microphone, <d>[Japanese] 忘れないよ、この夜に響くメロディをずっと</d>

overall_soundscape: Soaring bright Japanese male rock vocals through a live concert PA system, crisp acoustic and shimmering electric guitars, crashing cymbals and full live band crescendo, and roaring celebratory cheers echoing across the huge Yokohama Arena.
non_diegetic_music: N/A
```

## やらないこと

- 顔が画面内で極端に小さい超遠景オンリー（顔溶け防止）、手元の過度なドアップ（指崩れ防止）、看板やロゴ文字の映り込み（文字溶け防止）。
- 著作権保護された音源・映像の外部公開。
