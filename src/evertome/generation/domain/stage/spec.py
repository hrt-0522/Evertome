"""動く図の設計の形。題材の名前は持たない。"""

import math
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

Words = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Setting = int | float | str
Role = Literal["now", "compare", "done", "new", "off"]

MAX_SETTINGS = 120


class Control(BaseModel, extra="forbid", allow_inf_nan=False):
    """読者が動かすつまみ。値が数だけならスライダー、文字だけなら選択になる。"""

    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,23}$", description="手順の中で使う変数の名前")
    label: Words = Field(description="読者に見せる名前")
    values: list[Setting] = Field(
        min_length=2, max_length=60, description="選べる値。数だけ（小さい順に並ぶ）か、文字だけ"
    )
    start: int = Field(default=0, ge=0, description="最初に選ぶ値の位置（0 始まり）")
    unit: str = Field(default="", max_length=12)

    @property
    def numeric(self) -> bool:
        return not isinstance(self.values[0], str)

    @model_validator(mode="after")
    def usable(self) -> "Control":
        if len({isinstance(v, str) for v in self.values}) > 1:
            raise ValueError("つまみの値は数だけか文字だけにそろえる")
        if len(set(self.values)) != len(self.values) or self.start >= len(self.values):
            raise ValueError("つまみの値の重複か、最初の位置を直す")
        if self.numeric and list(self.values) != sorted(self.values, key=float):
            first = self.values[self.start]
            self.values = sorted(self.values, key=float)
            self.start = self.values.index(first)
        if any(isinstance(v, str) and not 0 < len(v) <= 24 for v in self.values):
            raise ValueError("つまみの選択肢は 24 文字まで")
        return self


class LegendItem(BaseModel, extra="forbid"):
    role: Role
    meaning: Words = Field(description="この図での印の意味。短い語句")


class StageAnswer(BaseModel, extra="forbid", allow_inf_nan=False):
    """practice の問いの答えを、手順を動かした結果と照らす。"""

    trial: int = Field(ge=0, le=1, description="practice.trials の位置（0 始まり）")
    settings: list[Setting] = Field(description="つまみの値を controls の順に。問いの条件と同じ値")
    value: Words = Field(description="最後のコマの values にある名前。正答の選択肢にこの値が入る")


class Stage(BaseModel, extra="forbid"):
    title: Words
    description: Words = Field(description="どこを見るかを伝える読者向けの文。答えは書かない")
    controls: list[Control] = Field(default_factory=list, max_length=3)
    source: str = Field(
        min_length=1, max_length=6000, description="コマを出す手順（制限した Python）"
    )
    legend: list[LegendItem] = Field(default_factory=list, description="手順で使った印の意味")
    answers: list[StageAnswer] = Field(default_factory=list, max_length=2)

    @model_validator(mode="after")
    def consistent(self) -> "Stage":
        names = [c.name for c in self.controls]
        if len(set(names)) != len(names):
            raise ValueError("つまみの名前が重複")
        if len({item.role for item in self.legend}) != len(self.legend):
            raise ValueError("印の意味が重複")
        if math.prod(len(c.values) for c in self.controls) > MAX_SETTINGS:
            raise ValueError("つまみの組み合わせは 120 通りまで")
        return self
