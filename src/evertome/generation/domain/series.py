"""順序のある観測データ。式の評価や原稿側のプログラムを必要としない。"""

import re
import statistics
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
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
        return (
            round(value, 3) == value
            and (round(value * 1000) - round(self.low * 1000)) % round(self.step * 1000) == 0
        )

    def changed(self, values: list[float]) -> list[float]:
        data = self.data.copy()
        if len(values) == 1:
            data.append(values[0])
        elif len(values) == 2:
            if not (0 <= values[0] < len(data) and float(values[0]).is_integer()):
                raise ValueError(f"values[0] は0始まりの位置。0〜{len(data) - 1} の整数を指定")
            data[int(values[0])] = values[1]
        else:
            raise ValueError("条件は [追加値] または [0始まりの位置, 変更後の値]")
        if not self.low <= values[-1] <= self.high:
            raise ValueError(f"変更・追加する値を範囲 {self.low}〜{self.high} に収める")
        if not self.contains(values[-1]):
            raise ValueError(f"{self.low} から刻み {self.step} の倍数だけ進めた値にする")
        if data == self.data:
            raise ValueError("変更前と同じ値。別の値にするか追加なら [追加値] だけを指定")
        return data

    def measure(self, data: list[float]) -> dict[str, float]:
        # 刻みの最小単位で加算し、表示直前まで丸めない。
        total = sum(round(x * 1000) for x in data)
        results = dict(
            mean=total / (1000 * len(data)),
            median=statistics.median(data),
            sum=total / 1000,
            min=min(data),
            max=max(data),
            range=max(data) - min(data),
            count=len(data),
            change=data[-1] - data[0],
        )
        return {key: results[key] for key in self.metrics}


def normalized(text: str) -> str:
    return re.sub(r"[\W\d_]+", "", unicodedata.normalize("NFKC", text).casefold())


def displayed(value: float) -> Decimal:
    """表示の小数6桁に合わせる。負の中点も絶対値の大きい側へ丸める。"""
    return Decimal(str(value)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def series_errors(p: "Practice") -> list[str]:
    s = p.series
    if not s:
        return ["series の初期データ、範囲、観測量がない"]
    if (
        s.high <= s.low
        or any(round(x, 3) != x for x in (s.low, s.high, s.step))
        or not s.contains(s.high)
    ):
        return ["low < high とし、low から step の整数倍で high に届く小数3桁以内の範囲にする"]
    errors = [
        f"data[{i}] を {s.low}〜{s.high} の刻み {s.step} にそろえる"
        for i, x in enumerate(s.data)
        if not s.contains(x)
    ]
    if len(set(s.metrics)) != len(s.metrics):
        errors.append("metrics の重複を除く")
    for i, key in enumerate(s.targets):
        if key not in s.metrics:
            errors.append(f"targets[{i}] の {key} を metrics に含める")
    if errors:
        return errors
    observations = []
    for i, (t, key) in enumerate(zip(p.trials, s.targets, strict=True)):
        where = f"trials[{i}]（{LABELS[key]}）"
        try:
            data = s.changed(t.values)
        except ValueError as exc:
            errors.append(f"{where} {exc}")
            continue
        result = s.measure(data)
        observations.append(result)
        expected = displayed(result[key])
        hint = f"初期列からこの条件だけを適用した実測は {expected:f}"
        choices = []
        for j, item in enumerate([*t.options, t.result]):
            name = f"options[{j}]" if j < len(t.options) else "result"
            if not re.fullmatch(r"[+-]?[0-9]+(?:[.][0-9]{1,6})?", item):
                errors.append(
                    f"{where} {name} は単位なしの数値文字列。小数6桁以内に四捨五入。{hint}"
                )
                continue
            value = Decimal(item)
            if name == "result":
                if value != expected:
                    errors.append(f"{where} result が不一致。{hint}")
            else:
                if value in choices:
                    errors.append(f"{where} {name} が数値として重複。別の誤答を使う")
                choices.append(value)
                if j == t.correct and value != expected:
                    errors.append(f"{where} {name} が不一致。{hint}。correct は0始まりで正答を指す")
        if t.correct >= len(t.options):
            errors.append(f"{where} correct は0〜{len(t.options) - 1} の位置。{hint}")
    a, b = p.trials
    if (
        a.values == b.values
        or normalized(a.why) == normalized(b.why)
        or not normalized(a.why)
        or not normalized(b.why)
        or (len(observations) == 2 and all(m == s.measure(s.data) for m in observations))
    ):
        errors.append("結果の変化または別条件に移す理由がなく、操作が表面的な反復")
    return errors


def unmet(requirements: dict[str, Any], practices: list["Practice"]) -> list[str]:
    """明示された操作は紙上比較に置き換えても達成扱いにしない。自由文は査読も行う。"""
    lines = []
    for field in ("goals", "in_scope", "constraints", "format", "theme", "done_definition"):
        value = requirements.get(field, [])
        lines.extend(value if isinstance(value, list) else [value])
    errors = []
    for text in re.split(r"[。！？\n]", "\n".join(str(x) for x in lines)):
        # 数列操作と同じ文で観察対象になった量だけ。章数や背景説明を拾わない。
        requested = {
            k
            for k, v in LABELS.items()
            if re.search(v + r"(?:値)?(?=[をがはもとやのにで、・／/ ,]|$)", text)
            and not re.search(v + r"(?:は|の)(?:奇数|偶数|上限|下限|制限)", text)
        }
        numeric = re.search(
            r"数値列を(?:編集|操作|変更)|(?:観測値|数値|(?<![一-龥])値|データ)を(?:追加|足す|動か)|"
            r"観測値を(?:変更|編集)|数直線.{0,30}(?:操作|動か|編集|変更)",
            text,
        )
        if not numeric and not (requested and re.search("その場で|即時|操作して|スライダー", text)):
            continue
        if any(
            p.mode == "series"
            and p.series
            and not series_errors(p)
            and requested.issubset(p.series.metrics)
            for p in practices
        ):
            continue
        names = "・".join(LABELS[k] for k in sorted(requested)) or "指定した観測量"
        errors.append(
            f"要件未達：数列の追加・移動と数直線での観測（{names}）に対応する series がない"
        )
    return list(dict.fromkeys(errors))
