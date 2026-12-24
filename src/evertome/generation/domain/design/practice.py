"""操作の範囲と計算・条件の照合。"""

import math
import re

from evertome.generation.domain.series import (
    MARKS,
    NumberLine,
    line_errors,
    line_needs,
    series_errors,
)

from .materials import Diagram, Explanation, Practice, Trial
from .outline import Interaction

CONTROL_RANGES: dict[str, list[tuple[float, float, float]]] = {
    "series": [],
    "compare": [],
    "paper": [],
    "secant": [(-2, 2, 0.1), (0.01, 2, 0.01)],
    "difference": [(-15, 0, 1)],
    "gradient": [(-2, 2, 0.1), (-1.5, 1.5, 0.1), (-180, 180, 1)],
    "chain": [(-3, 3, 0.1)],
    "descent": [(0.05, 1, 0.05), (0, 10, 1)],
    "paths": [(0, 4, 1), (0, 30, 1)],
    "derivative": [(-5, 5, 1)],
    "direction": [(-3, 3, 1), (-3, 3, 1)],
    "boundary": [(0.15, 0.25, 0.001)],
}


def condition_matches(mode: str, trial: Trial) -> bool:
    """明記された代入と座標を、図に渡す操作値と照合する。"""
    values = trial.values
    if not values:
        return True
    condition = trial.condition.replace("−", "-")
    number = r"(-?(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)(?:[eE][+-]?[0-9]+)?)"
    if mode in ("direction", "gradient"):
        pair = re.fullmatch(rf"(?:点\s*)?[(（]\s*{number}\s*[,，]\s*{number}\s*[)）]", condition)
        return not pair or list(map(float, pair.groups())) == values[:2]
    if mode == "paths":
        targets = {"η": [0.02, 0.08, 0.18, 0.20, 0.21][int(values[0])]}
    elif mode == "secant":
        targets = {"a": values[0], "h": values[1]}
    elif mode == "difference":
        targets = {"h": 10 ** values[0]}
    elif mode in ("boundary", "descent"):
        targets = {"η": values[0]}
    else:
        targets = {"x": values[0]}
    for term in re.split("[、,]", condition):
        m = re.fullmatch(rf"([ahηx])\s*[=＝]\s*{number}", term.strip())
        if m and m[1] in targets and not math.isclose(targets[m[1]], float(m[2])):
            return False
    return True


def practice_errors(p: Practice) -> list[str]:
    ranges = CONTROL_RANGES.get(p.mode)
    if ranges is None:
        return [f"未対応の操作 {p.mode}。実測例の compare または紙上比較 paper と不足記録に替える"]
    errors = series_errors(p) if p.mode == "series" else []
    errors.extend(_controls(p))
    first, second = p.trials
    if (
        first.condition == second.condition
        or first.question == second.question
        or (ranges and first.values == second.values)
    ):
        errors.append("同じ問いを繰り返さず別条件で理解を確かめる")
    for trial in p.trials:
        errors.extend(_trial(p, trial, ranges))
    return errors


def _controls(p: Practice) -> list[str]:
    errors = []
    if p.answer_order == "ascending-first" and p.mode != "series":
        errors.append(
            "昇順の自動計算は series 専用。紙上では why に途中式を書き reason-first にする"
        )
    if p.answer_order == "reason-first" and p.mode in ("derivative", "direction", "boundary"):
        errors.append("専用の章末操作は result-first のみ。途中式が先なら paper で示す")
    if p.number_line:
        errors.extend(line_errors(p.number_line))
        if p.mode != "paper":
            errors.append("number_line は紙上演習専用。series は自身の初期値と観測量で描く")
    if p.mode != "series" and p.series:
        errors.append("数列の設定と操作の種類が不一致")
    return errors


def _trial(p: Practice, t: Trial, ranges: list[tuple[float, float, float]]) -> list[str]:
    errors = []
    if len(set(t.options)) != len(t.options) or t.correct >= len(t.options) or t.result == t.why:
        errors.append("選択肢・正答と、観察結果とは別の理由を確認する")
    if p.mode == "series":
        return errors
    if len(ranges) != len(t.values) or any(
        not lo <= v <= hi or not math.isclose((v - lo) / step, round((v - lo) / step), abs_tol=1e-8)
        for v, (lo, hi, step) in zip(t.values, ranges, strict=True)
    ):
        errors.append(f"{p.mode} の条件値が操作範囲と一致しない：{ranges}")
    elif not condition_matches(p.mode, t):
        errors.append(f"{p.mode} の表示条件「{t.condition}」と操作値が不一致")
    return errors


def satisfies(point: Explanation, need: Interaction) -> bool:
    """別々の教材で条件を部分的に満たしていても、一つの操作にはならない。"""
    p, svg = point.practice, point.svg
    if not p or p.mode != need.mode:
        return False
    marks = line_needs(need.requirement)
    line = p.series or p.number_line
    if not supports_marks(line, marks) or not _measurements(line, need):
        return False
    if need.answer_order and need.answer_order != p.answer_order:
        return False
    return _layout(svg, need, marks is not None and line is not None)


def supports_marks(line: NumberLine | None, marks: set[str] | None) -> bool:
    return marks is None or (
        line is not None and marks <= MARKS.keys() and marks.issubset(line.metrics)
    )


def _measurements(line: NumberLine | None, need: Interaction) -> bool:
    if need.metrics or need.unit:
        if not line or not set(need.metrics) <= set(line.metrics):
            return False
        if need.unit and need.unit != line.unit:
            return False
    return True


def _layout(svg: Diagram | None, need: Interaction, has_marks: bool) -> bool:
    if (
        need.figure_position
        and not (has_marks and need.figure_position == "before")
        and (not svg or svg.position != need.figure_position)
    ):
        return False
    if need.layout and (not svg or bool(svg.branches) != (need.layout == "branch")):
        return False
    return True
