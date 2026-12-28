"""動く図（stage）を設計・執筆・検査する役への指示。題材ごとの型は書かない。"""

STAGE_GUIDE = """## 動く図 stage：手順や式を、読者が一手ずつ・つまみで動かす

読者が頭の中で追わなければならない変化（一手ごとに変わる並び・つながり・表・変数、入力や係数を変えたときの結果や伸び方）があるなら、文章と止まった図で済ませず kinds に stage を入れる。変化がなく関係だけなら svg。飾りのために動かさない。題材ごとの型はない。何を並べ、どの一手でコマを出し、何を印と数で見せるかを、goal の誤解が解けるように自分で設計する。

- title、description（どこを見るかを読者に伝える。答えと制作指示は書かない）、controls、source、legend、answers を指定する。
- controls は読者が変える値（0〜3個）。values が数だけならスライダー、文字だけなら選択になる。start は最初の値の位置。全部の組み合わせは120通りまで。変えても何も変わらないつまみは置かない。素直な例だけでなく、読者が間違えやすい場合（端・空・重なり・最悪の並びなど）を選べるようにする。
- source はコマを出す制限した Python。本文と掲載コードと同じ入力・同じ手順・同じ数え方にする。つまみの値は name の変数に入っている。手順を本当に実行しながら step を呼び、状態を手で書き写さない。
  - step(説明文, 見せ方, …, values={"名前": 値})：1コマ。説明文は120字以内の1行で、この一手で何がなぜ起きたかを具体的な値で書く。見せ方は1〜4個、values は6個まで。1回の実行で120コマまで。はじめの状態と終わりの結果も出す。
  - row(名前, 列, mark={位置: 印}, at={名札: 位置}, bars=False)：横の並び。24個まで、文字は12字まで。at は添字の変数など。bars=True は0以上の数を棒の高さにする。
  - tree(名前, {節: 文字}, {親: [子, …]}, mark={節: 印}, at={名札: 節})：木。二分木は [左, 右] で、ない側は None。40個まで、文字は8字まで。
  - network(名前, {節: 文字}, [(元, 先) か (元, 先, 辺の文字)], layout="layers", place={節: (列, 段)}, mark=…, at=…, directed=True)：節と辺。20個・40本まで、文字は12字まで。向きのない辺は directed=False。layout は layers（最初の節から近い順の段）・line・circle。place は {節: (列, 段)} の格子で、文字が重ならない間を空ける。つなぎ替えや表から箱への対応もこれで見せる。
  - table(名前, [[マス, …], …], columns=[…], heads=[…], mark={(行, 列): 印})：表。
  - chart(名前, {線の名前: [(x, y), …]}, points={名前: (x, y)}, x="軸の名前（単位）", y="…")：グラフ。式の形や、量を増やしたときの伸び方に使う。線は4本（各200点）、点は6個まで。
  - 印は now（いま扱う）・compare（比べる相手）・done（済んだ）・new（加えた・変わった）・off（対象から外れた）。使った印の意味を legend に全部書き、使わない印は書かない。
  - 同じ見せ方は、どのコマでも同じ名前にする。変わった所がつながって動いて見える。
  - 使えるのは変数・関数・if・for・while・内包表記・list・dict・set・tuple・deque・f文字列と、abs all any bool dict enumerate float int len list max min range reversed round set sorted str sum tuple zip deque divmod ord chr inf sqrt log2 log sin cos exp floor ceil pi shuffled(列, 種)。import・class・try・print・ファイルは使えない。節は dict で持つ。
- 同じ説明に practice があれば、予想したあと、この図で確かめる形にする。問いの条件をつまみで選べるようにし、answers に trial（0か1）、settings（controls の順の値）、value（最後のコマの values の名前）を書く。プログラムが動かした結果と正答を照らす。
- 組み立てのとき、プログラムが全部の組み合わせを実行し、読者の画面で表示・文字の重なり・はみ出しを確かめる。失敗は行番号付きで戻る。

書き方の例（形だけの例。題材に合わせて作り直す）：
{"title": "待ち行列の動き", "description": "先に入った値から順に出ることを見てください。", "controls": [{"name": "size", "label": "入れる数", "values": [2, 3, 4], "start": 1, "unit": "個"}], "legend": [{"role": "new", "meaning": "入れた値"}, {"role": "now", "meaning": "これから出る値"}], "source": "line = []\\nstep(\\"空の行列から始める\\", row(\\"行列\\", line))\\nfor value in range(1, size + 1):\\n    line.append(value)\\n    step(f\\"{value} を後ろに入れる\\", row(\\"行列\\", line, mark={len(line) - 1: \\"new\\"}))\\nout = 0\\nwhile line:\\n    step(f\\"先頭の {line[0]} を出す\\", row(\\"行列\\", line, mark={0: \\"now\\"}), values={\\"出した数\\": out})\\n    line.pop(0)\\n    out += 1\\nstep(\\"空になった\\", row(\\"行列\\", line), values={\\"出した数\\": out})", "answers": []}"""

STAGE_WRITING = """## 動く図（kinds の stage）がある説明の書き方

図は設計の source から自動で作られ、説明の印の場所に入る。原稿に図・つまみ・ボタンを書かない。本文は、図の前で何を予想し、どこを見るかを導き、図の後で見えたことの理由をまとめる。図の一手ごとの説明を文章で繰り返さない。本文と掲載コードは、図と同じ入力・同じ手順・同じ数え方・同じ言葉にする。食い違いに気づき、原稿で直せないときは plan_problems に書く。"""

STAGE_REVIEW = """動く図 stage は、source が本文と掲載コードと同じ入力・手順・数え方か、コマの説明と印がその一手の理由を正しく言っているか、つまみが goal の誤解を確かめる条件を選べるか、間違えやすい場合が抜けていないかを照合する。手順の誤り、本文との食い違い、goal と関係のない飾りの動きは errors にする。"""

STAGE_PICTURES = """- 動く図の途中のコマの画像：`write/stages/{chapter_id}/*.png`（あれば Read で全部開いて見る。名前は stage-節-項目-コマ番号）。ページの「手順を文章で読む」に全コマの説明がある。動きを順に追い、読者が goal を分かるか、文字が読めるか、本文と同じ手順かを確かめる。直すのは設計なので problem の先頭に【設計】を付ける"""
