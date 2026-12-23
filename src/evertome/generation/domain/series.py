"""順序のある観測データ。式の評価や原稿側のプログラムを必要としない。"""

import math
import re
import statistics
import unicodedata
from typing import TYPE_CHECKING, Annotated, Any, Literal

from pydantic import BaseModel, Field, StringConstraints

if TYPE_CHECKING:
    from evertome.generation.domain.design import Practice

Metric = Literal["mean", "median", "sum", "min", "max", "range", "count", "change"]
LABELS = dict(
    mean="平均",
    median="中央値",
    sum="合計",
    min="最小値",
    max="最大値",
    range="範囲幅",
    count="個数",
    change="最後と最初の差",
)
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=48)]


class Series(BaseModel, extra="forbid", allow_inf_nan=False):
    label: Label
    unit: Label
    data: list[float] = Field(min_length=2, max_length=16)
    low: float = Field(ge=-1000000)
    high: float = Field(le=1000000)
    step: float = Field(default=1, ge=0.001)
    metrics: list[Metric] = Field(min_length=1, max_length=5)
    targets: list[Metric] = Field(min_length=2, max_length=2)

    def contains(self, value: float) -> bool:
        if not self.low <= value <= self.high:
            return False
        n = (value - self.low) / self.step
        return abs(n - round(n)) < 1e-6

    def changed(self, values: list[float]) -> list[float]:
        data = self.data.copy()
        if len(values) == 1:
            data.append(values[0])
        elif len(values) == 2 and 0 <= values[0] < len(data) and float(values[0]).is_integer():
            data[int(values[0])] = values[1]
        else:
            raise ValueError("条件は [追加値] または [0始まりの位置, 変更後の値]")
        if not self.contains(values[-1]) or data == self.data:
            raise ValueError("範囲と刻みに合う別の値にする")
        return data

    def measure(self, data: list[float]) -> dict[str, float]:
        results = dict(
            mean=statistics.mean(data),
            median=statistics.median(data),
            sum=sum(data),
            min=min(data),
            max=max(data),
            range=max(data) - min(data),
            count=len(data),
            change=data[-1] - data[0],
        )
        return {key: results[key] for key in self.metrics}


def normalized(text: str) -> str:
    return re.sub(r"[\W\d_]+", "", unicodedata.normalize("NFKC", text).casefold())


def series_errors(p: "Practice") -> list[str]:
    s = p.series
    if not s:
        return ["series の初期データ、範囲、観測量がない"]
    errors = []
    if (
        s.high <= s.low
        or not all(s.contains(v) for v in [*s.data, s.high])
        or len(set(s.metrics)) != len(s.metrics)
        or set(s.targets) - set(s.metrics)
        or any(round(v, 3) != v for v in (s.low, s.high, s.step))
    ):
        return ["数列の初期値・範囲・刻み（小数3桁まで）・観測量を確認"]
    observations = []
    for t, key in zip(p.trials, s.targets, strict=True):
        try:
            data = s.changed(t.values)
            result = s.measure(data)
            observations.append(result)
            actual = result[key]
            choices = [float(item) for item in t.options]
            if (
                not all(map(math.isfinite, choices))
                or len({round(x, 6) for x in choices}) != len(choices)
                or t.correct >= len(choices)
                or abs(choices[t.correct] - actual) > 0.00000051
                or not math.isfinite(float(t.result))
                or abs(float(t.result) - actual) > 0.00000051
            ):
                errors.append(f"{t.condition} の正答・結果が実測 {LABELS[key]} {actual:g} と不一致")
        except (ValueError, OverflowError):
            errors.append("values は [追加値] か [位置, 新しい値]。刻み・範囲・数値の選択肢を確認")
    a, b = p.trials
    if (
        a.values == b.values
        or normalized(a.why) == normalized(b.why)
        or not normalized(a.why)
        or not normalized(b.why)
        or all(m == s.measure(s.data) for m in observations)
    ):
        errors.append("結果の変化または別条件に移す理由がなく、操作が表面的な反復")
    return errors


def unmet(requirements: dict[str, Any], practices: list["Practice"]) -> list[str]:
    """明示された操作は紙上比較に置き換えても達成扱いにしない。自由文は査読も行う。"""
    lines = []
    for field in ("goals", "in_scope", "constraints", "format", "theme", "done_definition"):
        value = requirements.get(field, [])
        lines.extend(value if isinstance(value, list) else [value])
    text = "\n".join(str(x) for x in lines)
    numeric = bool(
        re.search(
            r"数値列を(?:編集|操作|変更)|値を(?:追加|足す|動か)|データを(?:追加|動か)|観測値を(?:変更|編集)|数直線.{0,30}(?:操作|動か|編集|変更)",
            text,
        )
    )
    requested = {k for k, v in LABELS.items() if v in text}
    if not numeric and not (requested and re.search("その場で|即時|操作して|スライダー", text)):
        return []
    if any(
        p.mode == "series"
        and p.series
        and not series_errors(p)
        and requested.issubset(p.series.metrics)
        for p in practices
    ):
        return []
    names = "・".join(LABELS[k] for k in sorted(requested))
    return [f"要件未達：数列の追加・移動と数直線での観測（{names}）に対応する series がない"]
