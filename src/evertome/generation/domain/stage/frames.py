"""手順をつまみの全部の組み合わせで動かし、コマにする。"""

import itertools
import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from evertome.generation.domain.stage.program import ProgramError, execute, shown
from evertome.generation.domain.stage.scene import VIEWS, View, label, number
from evertome.generation.domain.stage.spec import Setting, Stage

MAX_STEPS = 120
MAX_BYTES = 400_000

Frame = dict[str, Any]


@dataclass(frozen=True)
class StageRuns:
    """つまみの組み合わせ（controls の順の直積）と、それぞれのコマ。"""

    settings: tuple[tuple[Setting, ...], ...]
    runs: tuple[list[Frame], ...]

    def at(self, settings: list[Setting] | tuple[Setting, ...]) -> list[Frame] | None:
        wanted = tuple(settings)
        return next(
            (run for key, run in zip(self.settings, self.runs, strict=True) if key == wanted), None
        )


class Recorder:
    def __init__(self) -> None:
        self.frames: list[Frame] = []

    def step(self, note: Any, *views: Any, values: Any = None) -> None:
        text = str(shown(note)).strip()
        if not text or len(text) > 120 or "\n" in text:
            raise ProgramError("コマの説明は 1〜120 文字の 1 行にする")
        if not 1 <= len(views) <= 4 or not all(isinstance(view, View) for view in views):
            raise ProgramError("step には row・tree・network・table・chart の図を 1〜4 個渡す")
        if len({view["label"] for view in views}) != len(views):
            raise ProgramError("同じコマの図の名前が重複")
        if len(self.frames) >= MAX_STEPS:
            raise ProgramError(f"コマは {MAX_STEPS} まで。入力を小さくするか、間を省く")
        if len(values or {}) > 6:
            raise ProgramError("values は 6 個まで")
        self.frames.append(
            dict(
                note=text,
                views=list(views),
                values=[
                    [label(k, 16), number(v) if isinstance(v, (int, float)) else label(v)]
                    for k, v in (values or {}).items()
                ],
            )
        )


def around(boxes: Iterable[list[float]]) -> list[float]:
    """全部を囲む [左, 上, 右, 下]。"""
    left, top, right, bottom = zip(*boxes, strict=True)
    return [min(left), min(top), max(right), max(bottom)]


def extent(view: View) -> list[float]:
    points = [p for _, line in view["lines"] for p in line]
    points += [[px, py] for _, px, py in view["points"]]
    return around([*p, *p] for p in points)


def same_scales(runs: list[list[Frame]]) -> None:
    """同じ名前の見せ方は、同じ目盛りと大きさで描く。

    グラフと棒はどのつまみの値でも同じ目盛り（fit のグラフだけは値ごと）。つながりの図の枠と
    名札の段は、一手ごとに図とボタンが動かないように、1 回の実行の中でそろえる。
    """
    groups: dict[tuple, list[View]] = {}
    for index, run in enumerate(runs):
        for frame in run:
            for view in frame["views"]:
                alone = view["kind"] == "net" or view.get("fit")
                key = (view["kind"], view["label"], index if alone else None)
                groups.setdefault(key, []).append(view)
    for (kind, *_), views in groups.items():
        if kind == "chart":
            bounds = around(map(extent, views))
            for view in views:
                view["bounds"] = bounds
        elif kind == "row":
            tags = max(most_tags(view) for view in views)
            top = max((bar for view in views for bar in view.get("bars", [])), default=0) or 1
            for view in views:
                view["tags"] = tags
                if "bars" in view:
                    view["top"] = top
        elif kind == "net":
            left, up, right, down = around(
                [x, y, x + w, y + h] for x, y, w, h in (view["box"] for view in views)
            )
            for view in views:
                view["box"] = [left, up, right - left, down - up]


def most_tags(view: View) -> int:
    """1 つの場所に重なる名札の数の最大。"""
    return max(Counter(place for _, place in view["at"]).values(), default=0)


@lru_cache(maxsize=256)
def computed(serialized: str) -> StageRuns:
    spec = Stage.model_validate_json(serialized)
    settings = tuple(itertools.product(*(c.values for c in spec.controls)))
    recorders = [Recorder() for _ in settings]
    execute(
        spec.source,
        [
            {
                **VIEWS,
                "step": recorder.step,
                **{c.name: value for c, value in zip(spec.controls, chosen, strict=True)},
            }
            for chosen, recorder in zip(settings, recorders, strict=True)
        ],
    )
    runs = [recorder.frames for recorder in recorders]
    if not all(runs):
        raise ProgramError("step を一度も呼ばないつまみの組み合わせがある")
    same_scales(runs)
    if len(json.dumps(runs, ensure_ascii=False).encode()) > MAX_BYTES:
        raise ProgramError("コマが大きすぎる。つまみの値・コマの数・図の大きさを減らす")
    return StageRuns(settings, tuple(runs))


def frames_of(spec: Stage) -> StageRuns:
    return computed(spec.model_dump_json())
