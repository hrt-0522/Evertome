"""動く図の例。題材が違っても、部品に手を入れずにデータだけで書けることを確かめる。"""

INSERTION_SORT = dict(
    title="挿入ソート",
    description="取り出した値が、どこまで左へ動くかを見てください。",
    controls=[
        dict(name="n", label="データの数", values=[4, 6, 8], start=1, unit="個"),
        dict(name="order", label="最初の並び", values=["ばらばら", "整列済み", "逆順"]),
    ],
    legend=[
        dict(role="now", meaning="動かしている値"),
        dict(role="compare", meaning="比べている値"),
        dict(role="done", meaning="並べ終えた範囲"),
    ],
    source="""
data = list(range(1, n + 1))
if order == "逆順":
    data.reverse()
if order == "ばらばら":
    data = shuffled(data, 3)
count = 0
def show(note, now=None, other=None, done=0):
    mark = {i: "done" for i in range(done)}
    if other is not None:
        mark[other] = "compare"
    if now is not None:
        mark[now] = "now"
    step(note, row("データ", data, mark=mark, bars=True), values={"比較の回数": count})
show("左端の 1 個は並んでいるとみなす", done=1)
for i in range(1, n):
    j = i
    while j > 0:
        count += 1
        show(f"{data[j]} と左の {data[j - 1]} を比べる", j, j - 1, i + 1)
        if data[j - 1] <= data[j]:
            break
        data[j - 1], data[j] = data[j], data[j - 1]
        j -= 1
show("すべて並んだ", done=n)
""",
)

BINARY_SEARCH = dict(
    title="二分探索",
    description="調べる範囲がどれだけ狭くなるかを見てください。",
    controls=[dict(name="target", label="探す値", values=[3, 8, 20], unit="")],
    legend=[dict(role="now", meaning="中央"), dict(role="off", meaning="もう調べない範囲")],
    source="""
data = [2, 3, 5, 8, 11, 15, 20]
left, right, count = 0, len(data) - 1, 0
while left <= right:
    middle = (left + right) // 2
    count += 1
    mark = {i: "off" for i in range(len(data)) if i < left or i > right}
    mark[middle] = "now"
    step(f"中央の {data[middle]} と {target} を比べる",
         row("データ", data, mark=mark, at={"左": left, "右": right}), values={"比較の回数": count})
    if data[middle] == target:
        break
    if data[middle] < target:
        left = middle + 1
    else:
        right = middle - 1
""",
)

SEARCH_TREE = dict(
    title="二分探索木への挿入",
    description="新しい値が、根からどちらへ下りるかを見てください。",
    controls=[],
    legend=[dict(role="now", meaning="比べている節"), dict(role="new", meaning="入れた節")],
    source="""
children, texts = {}, {}
def insert(value):
    here = 50 if texts else None
    while here is not None:
        step(f"{value} を {here} と比べる", tree("木", texts, children, mark={here: "now"}))
        side = 0 if value < here else 1
        if children[here][side] is None:
            children[here][side] = value
            here = None
        else:
            here = children[here][side]
    texts[value] = value
    children[value] = [None, None]
    step(f"{value} を入れる", tree("木", texts, children, mark={value: "new"}))
for value in [50, 30, 70, 20, 40, 60, 80, 35]:
    insert(value)
""",
)

BREADTH_FIRST = dict(
    title="幅優先探索",
    description="近い町から順に調べることを見てください。",
    controls=[dict(name="start", label="始める町", values=["A", "C"])],
    legend=[dict(role="now", meaning="調べている町"), dict(role="done", meaning="調べ終えた町")],
    source="""
links = [("A", "B"), ("A", "C"), ("B", "D"), ("C", "D"), ("D", "E")]
near = {k: [] for k in "ABCDE"}
for a, b in links:
    near[a].append(b)
    near[b].append(a)
waiting, seen, done = deque([start]), {start}, []
while waiting:
    here = waiting.popleft()
    for other in near[here]:
        if other not in seen:
            seen.add(other)
            waiting.append(other)
    step(f"{here} を調べ、まだ見ていない隣を待ち行列に入れる",
         network("町", {k: k for k in "ABCDE"}, links, directed=False,
                 mark=dict([(k, "done") for k in done] + [(here, "now")])),
         row("待ち行列", waiting))
    done.append(here)
""",
)

LINKED_LIST = dict(
    title="連結リストへの挿入",
    description="矢印のつなぎ替えの順番を見てください。",
    controls=[],
    legend=[dict(role="new", meaning="入れる箱")],
    source="""
texts = {"a": "3", "b": "8", "new": "5"}
show = lambda note, links: step(
    note, network("リスト", texts, links, place={"a": (0, 0), "b": (2, 0), "new": (1, 1)},
                  mark={"new": "new"}, at={"先頭": "a"}))
show("5 の箱を作る", [("a", "b")])
show("5 の次を 8 にする", [("a", "b"), ("new", "b")])
show("3 の次を 5 に替える", [("a", "new"), ("new", "b")])
""",
)

PARABOLA = dict(
    title="傾き",
    description="a を動かすと、放物線の開き方が変わります。",
    controls=[dict(name="a", label="係数 a", values=[-2, -1, -0.5, 0.5, 1, 2], start=4)],
    legend=[],
    source="""
points = [(x / 4, a * (x / 4) ** 2) for x in range(-12, 13)]
step(f"y = {a}x² のグラフ", chart("放物線", {"y": points}, {"x = 2": (2, a * 4)}, "x", "y"),
     values={"x = 2 のときの y": a * 4})
""",
)

KNAPSACK_TABLE = dict(
    title="表を埋める",
    description="前の行から次の行ができる様子を見てください。",
    controls=[],
    legend=[dict(role="new", meaning="いま埋めたマス")],
    source="""
rows = [[1, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
step("1 行目の左端に 1 を置く",
     table("表", rows, ["0", "1", "2", "3"], ["1", "2", "3"], {(0, 0): "new"}))
for r in range(1, 3):
    for c in range(4):
        rows[r][c] = rows[r - 1][c] + (rows[r - 1][c - 1] if c else 0)
        step(f"{r + 1} 行 {c + 1} 列を埋める",
             table("表", rows, ["0", "1", "2", "3"], ["1", "2", "3"], {(r, c): "new"}))
""",
)

EXAMPLES = dict(
    insertion_sort=INSERTION_SORT,
    binary_search=BINARY_SEARCH,
    search_tree=SEARCH_TREE,
    breadth_first=BREADTH_FIRST,
    linked_list=LINKED_LIST,
    parabola=PARABOLA,
    table=KNAPSACK_TABLE,
)
