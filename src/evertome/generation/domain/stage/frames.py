"""手順をつまみの全部の組み合わせで動かし、コマにする。"""

import itertools
import json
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


def same_scales(runs: list[list[Frame]]) -> None:
    """同じ名前のグラフと棒は、どのコマ・どのつまみでも同じ目盛りで描く。"""
    bounds: dict[str, list[float]] = {}
    tops: dict[str, float] = {}
    views = [view for run in runs for frame in run for view in frame["views"]]
    for view in views:
        key = view["label"]
        if view["kind"] == "chart":
            points = [p for _, line in view["lines"] for p in line]
            points += [[px, py] for _, px, py in view["points"]]
            box = bounds.setdefault(key, [*points[0], *points[0]])
            for px, py in points:
                box[:] = [min(box[0], px), min(box[1], py), max(box[2], px), max(box[3], py)]
        elif "bars" in view:
            tops[key] = max([tops.get(key, 0), *view["bars"]])
    for view in views:
        if view["kind"] == "chart":
            view["bounds"] = bounds[view["label"]]
        elif "bars" in view:
            view["top"] = tops[view["label"]] or 1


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
