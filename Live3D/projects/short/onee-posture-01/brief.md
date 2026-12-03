# 顔も服も同じ。変えたのは背筋だけ

「構成.md」（2026-12-02）のオネエ検証第1本。架空のバーのママ、クイコンダが同じ顔・同じ服・同じ場所で二つの姿勢を実演する。冒頭1秒で猫背と伸びた背筋を硬切りで見せる。後半は視聴者の弱音だけを字幕カードで受け、ママの声とまなざしを柔らかくする。最後に二択を投げる。全76秒、768×1344・24fpsで生成。投稿用の正確な9:16は中央756×1344から書き出す。

## 固定層

**人物**

Quiconda is the same elegant Japanese drag bar mama as the canonical supplied portrait <Picture 1>. <Picture 2> shows the close frontal view and <Picture 3> shows the left three-quarter face. Preserve the face from <Picture 1>, especially the distinctive jawline, chin, cheeks, brows, nose, warm complexion, and mature expression. She wears glamorous drag makeup with sculpted brows, smoky plum eyeshadow, sharp black wings, full lashes, dark berry lipstick, and a tiny gold star below the outer corner of the anatomical left eye. Her long black Hollywood waves fall over her anatomical right shoulder. A gold crescent earring and small upper-ear gold jewelry are on her anatomical left. The same square-neck, floor-length burgundy velvet gown and long black opera gloves appear in every shot. Preserve her build, silhouette, hair arrangement and the exact wardrobe seen in <Picture 1>. Photoreal live-action skin and velvet texture, with an approachable, witty presence.

**空間と光**

The same small fictional bar at night, with a deep plum curtain, dark paneled wood, an amber practical lamp, and a dark wood bar counter with a few glasses on a low shelf. The warm doorway opens into a dark hallway at the back left. A partly filled red wine glass, a folded black napkin and a little amber table lamp stay on the counter. Soft amber practicals and even, low-key front fill keep the eyes and lips clearly legible. A gentle warm edge light shapes the black waves and catches the gold crescent. Clean unlabeled decor, clear air, natural 35mm film texture. Keep the portrait subject near center, allowing the top 10 percent and bottom 20 percent for the finished graphic layout.

添付「上品な占いママ.png」の原本を Picture 1 とし、原本から派生した胸上を Picture 2、左の斜めを Picture 3 とする。「同じジャケット」の台詞とテロップは「同じドレス」に合わせる。ドレスの裾は自然に揺らし、ヒールの着地は足元の挿入で見せる。

入口からスツールまでが動線。歩きはカメラを客席側に置き、入口が画面左奥、カウンターが画面右にある配置で固定する。着席は同じ客席側からの斜め構図に固定。語りはレンズ目線。カット10で視線をコメント位置に落とし、終盤でレンズへ戻す。カット11は戻した目線を保ち、冒頭0.3秒の間を置いて話す。カット11・12はゆっくりと発音し、息継ぎで両目が自然に一度閉じて開く。

## 生成・編集

初回の胸上AudioLock検証は、4.200秒の「やだ、何それ。🤭そういうとこ好きよ。」を使った。口元・目元・左の三日月と星・元画像との顔の一致を検品した。新規台詞は [クイコンダママの承認済み音声](../../../../Voice/characters/quiconda/README.md) に従い、Drama-3-Japaneseの同一参照で生成する。二択は [この動画の音声フォルダ](../../../../Voice/projects/short/onee-posture-01/README.md) の `approved/13a_cta.wav` を使う。

同じ画角の姿勢比較は、冒頭 A/B、歩き3/6、着席4/7。背筋を伸ばした側の現物を先に確定し、猫背側に同じセット・画角の参照を渡す。冒頭Aは背筋を伸ばした実生成動画の安定コマを基準にした猫背の静止画を0.5秒使う。冒頭Bは最初の1コマの画角飛びを次のコマで置き換え、台詞の位置を保ったまま胸上に切り出す。カット8で着席の2枚を編集で左右に配置し、正面の判定へ硬切りする。9a〜9cの台詞は手順映像に重ねる。字幕カード、全テロップ、BGM、効果音は編集で追加する。カメラより下に出る小道具は口元と両目を遮らないようにする。

ショットの尺と台詞は `project.toml` を参照。元の15カットは76秒を維持して、冒頭、比較、長い語りを編集上の19ショットに展開した。ビフォー／アフターは同じフレーム位置で見比べ、顔、衣装、左耳の耳飾り、画角、背景の線、光量が揃うか確認する。明瞭な近距離台詞はAudioLock、姿勢と足元を見せる画は動作優先とする。

音声テイクの実測に合わせ、冒頭の「姿勢、変えただけ。」を2.75秒、着席後の判定と最後の二択を各5.5秒、耳の後ろの実演を4.5秒にした。猫背と背筋の歩きはそれぞれ6秒で、同じ入口から同じスツール脇まで進む。着席は開始と終了、歩きは入口・通路中央・スツール脇の3点を同じ固定カメラで揃える。

`prepare.py` は本編のH3プロンプト、台詞ごとの `drama3_settings.py`、承認済みの声を含む転送アーカイブを書き出す。初回のAudioLock検証用アーカイブも再現用に作る。レベルCのテイクは、同じ画角の始点と必要な終点を本生成前に用意し、プロンプト先頭のアライメントと参照画像番号に反映する。カット12は前後の連続性を検品する。カット11はAudioLock入力の冒頭に0.3秒の無音を加え、編集時は同じ0.3秒を `narration_delay` で適用する。

判定の初回テイクは、着席側と参照のカウンター正面が途中で混ざった。再生成は着席の同一コマを開始と終了の時間ガイドにし、照明、背景、膝上に置いた手を固定して、表情と口の動きを出す。
