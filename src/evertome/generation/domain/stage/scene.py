"""コマに置ける見せ方。並び・木・つながり・表・グラフの 5 つで、題材の名前は持たない。

位置と大きさは全部ここで決め、読者の画面はそのまま描く（重なりをテストで確かめられる）。
"""

import math
import unicodedata
from collections import deque
from typing import Any, get_args

from evertome.generation.domain.stage.program import CONTAINERS, ProgramError, shown
from evertome.generation.domain.stage.spec import Role

ROLES = set(get_args(Role))
Point = tuple[float, float]
CHARACTER = 16  # 図の文字の大きさ
NODE_HEIGHT = 34


class View(dict[str, Any]):
    """見せ方の関数だけが作る。手順が dict で似せたものは step が受け取らない。"""


def number(value: float) -> str:
    if isinstance(value, bool) or not math.isfinite(value):
        return "∞" if value == math.inf else "-∞" if value == -math.inf else str(value)
    return str(value) if isinstance(value, int) else f"{value:.6g}"


def label(value: Any, limit: int = 24) -> str:
    if value is None:
        return ""
    if isinstance(value, CONTAINERS):
        shown(value)
    text = number(value) if isinstance(value, (int, float)) else str(shown(value))
    if len(text) > limit or any(unicodedata.category(c).startswith("C") for c in text):
        raise ProgramError(f"図の文字は {limit} 文字までの 1 行にする：{text[:30]!r}")
    return text


def width(text: str) -> float:
    return CHARACTER * sum(1 if unicodedata.east_asian_width(c) in "FWA" else 0.6 for c in text)


def roles(mark: Any, known: Any, what: str) -> dict[Any, str]:
    if not isinstance(mark, dict):
        raise ProgramError("mark は {場所: 印} の dict にする")
    for place, role in mark.items():
        if role not in ROLES:
            raise ProgramError(f"印は {'・'.join(sorted(ROLES))} のどれか：{role!r}")
        if place not in known:
            raise ProgramError(f"{what} にない場所 {place!r} に印を付けている")
    return mark


def row(
    name: Any,
    items: Any,
    mark: Any = None,
    at: Any = None,
    bars: bool = False,
    numbers: bool = True,
) -> View:
    """並び。at は {名札: 位置}。位置は両端の 1 つ外（-1 と長さ）まで置ける。
    numbers は、下に 0 からの番号を出すか。"""
    items = list(items)
    if len(items) > 24:
        raise ProgramError("並びは 24 個まで。多いときは一部かグラフで見せる")
    texts = [label(item, 12) for item in items]
    marks = roles(mark or {}, range(len(items)), "並び")
    pointers = []
    for title, place in (at or {}).items():
        if not isinstance(place, int) or not -1 <= place <= len(items):
            raise ProgramError(f"名札 {title!r} の位置 {place!r} が並びの外")
        pointers.append([label(title, 8), place])
    view = View(
        kind="row",
        label=label(name),
        items=texts,
        cell=round(max([34, *(width(t) + 14 for t in texts)])),
        mark={str(k): v for k, v in marks.items()},
        at=pointers,
        numbers=bool(numbers),
    )
    if bars:
        if any(
            isinstance(i, bool) or not isinstance(i, (int, float)) or not 0 <= i < 1e9
            for i in items
        ):
            raise ProgramError("棒で見せる並びは 0 以上の数だけ")
        view["bars"] = items
    return view


def tree(name: Any, texts: Any, children: Any, mark: Any = None, at: Any = None) -> View:
    """木。children は {親: [子, …]}。二分木は [左, 右] で、ない側は None。"""
    texts = {key: label(value, 8) for key, value in dict(texts).items()}
    links = {parent: list(kids) for parent, kids in dict(children).items()}
    parents: dict[Any, Any] = {}
    for parent, kids in links.items():
        for kid in [parent, *(k for k in kids if k is not None)]:
            if kid not in texts:
                raise ProgramError(f"木の節 {kid!r} の文字がない")
        for kid in kids:
            if kid is not None and (kid in parents or kid == parent):
                raise ProgramError(f"木の節 {kid!r} の親が 2 つある")
            if kid is not None:
                parents[kid] = parent
    if len(texts) > 40:
        raise ProgramError("木の節は 40 個まで")
    gap = max([46, *(width(t) + 22 for t in texts.values())])
    places: dict[Any, Point] = {}

    def place(key: Any, left: float, depth: int) -> float:
        """部分木を左端から置き、右端を返す。ない側にも幅を残して左右が分かるようにする。"""
        kids = links.get(key, [])
        if not any(k is not None for k in kids):
            places[key] = (left + gap / 2, depth * 62.0)
            return left + gap
        cursor = left
        middles = []
        for kid in kids:
            if kid is None:
                middles.append(cursor + gap / 4)
                cursor += gap / 2
            else:
                cursor = place(kid, cursor, depth + 1)
                middles.append(places[kid][0])
        places[key] = ((middles[0] + middles[-1]) / 2, depth * 62.0)
        return cursor

    edge = 0.0
    for key in texts:
        if key not in parents:
            edge = place(key, edge, 0)
    if len(places) != len(texts):
        raise ProgramError("木に輪がある。network を使う")
    edges = [(p, k, "") for p, kids in links.items() for k in kids if k is not None]
    return drawn(name, texts, places, edges, mark, at, directed=False)


def network(
    name: Any,
    texts: Any,
    links: Any,
    layout: str = "layers",
    place: Any = None,
    mark: Any = None,
    at: Any = None,
    directed: bool = True,
) -> View:
    """つながり。links は (から, へ) か (から, へ, 文字)。layout は line・circle・layers。"""
    texts = {key: label(value, 12) for key, value in dict(texts).items()}
    edges = []
    for link in links:
        link = tuple(link)
        if len(link) not in (2, 3) or link[0] not in texts or link[1] not in texts:
            raise ProgramError(f"つながり {link!r} の端がない")
        if link[0] == link[1]:
            raise ProgramError(f"自分へのつながり {link!r} は描けない")
        edges.append((link[0], link[1], label(link[2], 8) if len(link) == 3 else ""))
    if len(texts) > 20 or len(edges) > 40:
        raise ProgramError("つながりは 20 個・40 本まで")
    if layout not in ("line", "circle", "layers"):
        raise ProgramError("layout は line・circle・layers のどれか")
    gap = max([48, *(width(t) + 24 for t in texts.values())]) + (34 if directed else 16)
    if any(text for *_, text in edges):
        gap += 24
    keys = list(texts)
    if place is not None:
        if set(place) != set(texts) or len(set(map(tuple, place.values()))) != len(place):
            raise ProgramError("place は全部の節に、重ならない (列, 段) を書く")
        places = {k: (float(x) * gap, float(y) * 78) for k, (x, y) in place.items()}
    elif layout == "line":
        places = {k: (i * gap, 0.0) for i, k in enumerate(keys)}
    elif layout == "circle":
        radius = max(60.0, gap / 2 / math.sin(math.pi / max(len(keys), 2)))
        places = {
            k: (
                radius * math.sin(2 * math.pi * i / len(keys)),
                -radius * math.cos(2 * math.pi * i / len(keys)),
            )
            for i, k in enumerate(keys)
        }
    else:
        places = layered(keys, edges, gap, directed)
    return drawn(name, texts, places, edges, mark, at, directed, bend=layout == "line")


def layered(keys: list[Any], edges: Any, gap: float, directed: bool) -> dict[Any, Point]:
    """最初の節から近い順に段へ分ける（幅優先）。"""
    depth: dict[Any, int] = {}
    for start in keys:
        if start in depth:
            continue
        depth[start] = 0
        waiting = deque([start])
        while waiting:
            here = waiting.popleft()
            for a, b, _ in edges:
                for source, target in ((a, b), (b, a)) if not directed else ((a, b),):
                    if source == here and target not in depth:
                        depth[target] = depth[here] + 1
                        waiting.append(target)
    rows: dict[int, list[Any]] = {}
    for key in keys:
        rows.setdefault(depth[key], []).append(key)
    return {
        key: ((i - (len(group) - 1) / 2) * gap, level * 78.0)
        for level, group in rows.items()
        for i, key in enumerate(group)
    }


def border(start: Point, toward: Point, half: float) -> Point:
    """箱の縁の点。線と矢印の先が、文字に重ならないようにする。"""
    dx, dy = toward[0] - start[0], toward[1] - start[1]
    scale = min(half / abs(dx) if dx else math.inf, NODE_HEIGHT / 2 / abs(dy) if dy else math.inf)
    return start[0] + dx * scale, start[1] + dy * scale


def drawn(
    name: Any,
    texts: dict[Any, str],
    places: dict[Any, Point],
    edges: list[Any],
    mark: Any,
    at: Any,
    directed: bool,
    bend: bool = False,
) -> View:
    marks = roles(mark or {}, texts, "図")
    half = {key: max(17.0, width(text) / 2 + 9) for key, text in texts.items()}
    paths = []
    points: list[Point] = []
    pairs = {(a, b) for a, b, _ in edges}
    for a, b, text in edges:
        p, q = places[a], places[b]
        span = q[0] - p[0]
        neighbours = not any(min(p[0], q[0]) < x < max(p[0], q[0]) for x, _ in places.values())
        if bend and not (neighbours and span > 0):
            # 並んだ節を飛び越す・戻る線は、上か下を回す
            side = -1 if span > 0 else 1
            lift = side * (30 + 12 * min(abs(span) / 90, 6))
            x1, x2 = p[0] + (8 if span > 0 else -8), q[0] - (8 if span > 0 else -8)
            y = side * NODE_HEIGHT / 2
            top = y + lift
            path = f"M{x1:.0f} {y:.0f}C{x1:.0f} {top:.0f} {x2:.0f} {top:.0f} {x2:.0f} {y:.0f}"
            middle = ((x1 + x2) / 2, y + lift * 0.75)
            points.append((middle[0], y + lift))
        else:
            shift = 0.0
            if directed and (b, a) in pairs:
                shift = 7.0  # 行きと帰りの線を離す
            length = math.dist(p, q) or 1
            ox, oy = -(q[1] - p[1]) / length * shift, (q[0] - p[0]) / length * shift
            s, e = border(p, q, half[a]), border(q, p, half[b])
            path = f"M{s[0] + ox:.0f} {s[1] + oy:.0f}L{e[0] + ox:.0f} {e[1] + oy:.0f}"
            middle = ((s[0] + e[0]) / 2 + ox, (s[1] + e[1]) / 2 + oy)
        paths.append([path, text, round(middle[0]), round(middle[1])])
    tags: dict[Any, list[str]] = {}
    for title, key in (at or {}).items():
        if key not in texts:
            raise ProgramError(f"名札 {title!r} の先 {key!r} がない")
        tags.setdefault(key, []).append(label(title, 8))
    boxes = []
    for key, text in texts.items():
        x, y = places[key]
        tag = "・".join(tags.get(key, []))
        boxes.append(
            [
                label(str(key), 40),
                text,
                round(x),
                round(y),
                round(half[key]),
                marks.get(key, ""),
                tag,
            ]
        )
        side = max(half[key], width(tag) * 0.45) + 6
        points += [(x - side, y - (38 if tag else 22)), (x + side, y + 22)]
    xs, ys = [x for x, _ in points] or [0], [y for _, y in points] or [0]
    box = [round(min(xs)), round(min(ys)), round(max(xs) - min(xs)), round(max(ys) - min(ys))]
    return View(kind="net", label=label(name), nodes=boxes, links=paths, directed=directed, box=box)


def table(name: Any, rows: Any, columns: Any = None, heads: Any = None, mark: Any = None) -> View:
    """表。mark は {(行, 列): 印}。heads は各行の見出し。"""
    lines = [[label(cell, 20) for cell in line] for line in rows]
    size = len(lines[0]) if lines else 0
    if not lines or len(lines) > 20 or not 1 <= size <= 12 or any(len(x) != size for x in lines):
        raise ProgramError("表は 20 行・12 列までで、どの行も同じ列の数にする")
    if (columns is not None and len(columns) != size) or (
        heads is not None and len(heads) != len(lines)
    ):
        raise ProgramError("表の見出しの数が合わない")
    known = {(r, c) for r in range(len(lines)) for c in range(size)}
    marks = roles(mark or {}, known, "表")
    return View(
        kind="table",
        label=label(name),
        rows=lines,
        columns=[label(c, 16) for c in columns or []],
        heads=[label(h, 16) for h in heads or []],
        mark={f"{r},{c}": role for (r, c), role in marks.items()},
    )


def chart(
    name: Any,
    lines: Any = None,
    points: Any = None,
    x: Any = "",
    y: Any = "",
    fit: bool = False,
) -> View:
    """グラフ。lines は {名前: [(x, y), …]}、points は {名前: (x, y)}。
    fit は、軸をつまみの値ごとに合わせるか（ふつうは全部の値で同じ軸にして見比べる）。"""

    def pair(value: Any) -> list[float]:
        px, py = value
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in (px, py)):
            raise ProgramError("グラフの座標は数だけ")
        if not all(math.isfinite(v) and abs(v) < 1e12 for v in (px, py)):
            raise ProgramError("グラフの座標が大きすぎるか、計算できない値")
        return [float(f"{px:.5g}"), float(f"{py:.5g}")]

    drawn_lines = [[label(k, 16), [pair(p) for p in v]] for k, v in (lines or {}).items()]
    drawn_points = [[label(k, 16), *pair(p)] for k, p in (points or {}).items()]
    if not drawn_lines and not drawn_points:
        raise ProgramError("グラフに線も点もない")
    if len(drawn_lines) > 4 or len(drawn_points) > 6 or any(len(v) > 200 for _, v in drawn_lines):
        raise ProgramError("グラフは線 4 本（各 200 点）・点 6 個まで")
    return View(
        kind="chart", label=label(name), lines=drawn_lines, points=drawn_points,
        x=label(x, 16), y=label(y, 16), fit=bool(fit),
    )  # fmt: skip


VIEWS = {"row": row, "tree": tree, "network": network, "table": table, "chart": chart}
