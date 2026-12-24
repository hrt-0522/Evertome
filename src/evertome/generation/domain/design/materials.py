"""説明に添える教材と操作・確認問題の型。"""

import keyword
import math
import operator
import re
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from evertome.generation.domain.series import (
    NumberLine,
    Series,
)

from .outline import AnswerOrder, Position

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Kind = Literal["svg", "animation", "video", "editor"]


class MaterialFinding(BaseModel, extra="forbid"):
    topic: Text
    goal: Text
    kind: Kind
    category: Literal["gap", "defect", "configuration"]
    need: Text = Field(description="本をまたいで比較できる不足機能の名前")
    template: Text = Field(description="版を含む名前。該当なしは none")
    attempted: Text
    fallback: Text


class Diagram(BaseModel, extra="forbid"):
    """共通の手順と、最後の箱から分かれる並列の行き先。"""

    position: Position = "after"
    branches: list[Text] = Field(default_factory=list, max_length=6)

    labels: list[Text] = Field(min_length=1, max_length=12)
    description: Text = Field(
        description="図の意味・順序を伝える読者向けの説明。alt と図注にそのまま掲載"
    )

    @model_validator(mode="after")
    def plain_text(self) -> "Diagram":
        if not self.branches and len(self.labels) < 2:
            raise ValueError("直列の手順は2個以上")
        if self.branches and (
            len(self.branches) < 2 or len(set(self.branches)) != len(self.branches)
        ):
            raise ValueError("分岐は異なる行き先を2個以上")
        for text in [*self.labels, *self.branches, self.description]:
            if len(text) > 180 or re.search(
                r"[<>\x00-\x1f]|//|(?:javascript|data|https?):", text, re.I
            ):
                raise ValueError("図には短い平文だけを指定")
        return self


ATOM = r"(?:-?(?:0|[1-9][0-9]{0,8})|[a-z][a-z0-9_]*)"
EXPR = re.compile(rf"({ATOM})(?: *([+*-]|//) *({ATOM}))?")
OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul, "//": operator.floordiv}


class Editor(BaseModel, extra="forbid"):
    language: Text
    source: Text = Field(max_length=2048)
    expected: Text = Field(max_length=1024)

    @model_validator(mode="after")
    def check_example(self) -> "Editor":
        """配布する初期例は直線的な計算だけ。読者の入力は専用 Worker で扱う。"""
        if self.language != "python-int-v1":
            return self
        values: dict[str, int] = {}
        output = []

        def value(token: str) -> int:
            if token in values:
                return values[token]
            return int(token)

        for line in self.source.split("\n"):
            assign = re.fullmatch(r"([a-z][a-z0-9_]*) *= *(.+)", line)
            show = re.fullmatch(r"print\((.+)\)", line)
            if assign and not keyword.iskeyword(assign[1]) and assign[1] != "print":
                expr = assign[2]
            elif show:
                expr = show[1]
            else:
                raise ValueError("整数の代入と print だけを使う")
            match = EXPR.fullmatch(expr)
            if not match:
                raise ValueError("式の演算は1回まで")
            n = value(match[1])
            if match[2]:
                b = value(match[3])
                if match[2] == "//" and not b:
                    raise ValueError("ゼロ除算")
                n = OPS[match[2]](n, b)
            if abs(n) > 999999999:
                raise ValueError("整数は9桁以内")
            if assign:
                values[assign[1]] = n
            else:
                output.append(str(n))
        if "\n".join(output) != self.expected:
            raise ValueError("期待する出力と計算結果が不一致")
        return self


class Gradient(BaseModel, extra="forbid", allow_inf_nan=False):
    start: float = Field(ge=-100, le=100)
    rate: float = Field(gt=0, le=1.5)
    steps: int = Field(ge=1, le=20)
    expected: float

    def positions(self) -> list[float]:
        return [self.start * (1 - 2 * self.rate) ** i for i in range(self.steps + 1)]

    @model_validator(mode="after")
    def check_result(self) -> "Gradient":
        if not math.isclose(self.positions()[-1], self.expected, abs_tol=1e-10):
            raise ValueError("勾配降下の最終値と期待値が不一致")
        return self


class Video(BaseModel, extra="forbid"):
    description: Text
    gradient: Gradient | None = None
    file: Text | None = None
    transcript: Text | None = None

    @model_validator(mode="after")
    def source(self) -> "Video":
        if bool(self.gradient) == bool(self.file):
            raise ValueError("更新列または素材を一つ指定")
        if self.file and (
            not self.transcript
            or not re.fullmatch(r"(?:[a-z0-9_-]+/)*[a-z0-9_-]+[.]webm", self.file)
        ):
            raise ValueError("assets 内の WebM と書き起こしを指定")
        return self


VideoBuilder = Callable[[Path, Video], bytes]


class Trial(BaseModel, extra="forbid", allow_inf_nan=False):
    condition: Text
    question: Text
    options: list[Text] = Field(min_length=2, max_length=4)
    correct: int = Field(ge=0)
    result: Text
    why: Text
    values: list[float] = Field(default_factory=list, max_length=3)


class Practice(BaseModel, extra="forbid"):
    """本文の一節で予想して試し、条件を変えて確かめる。"""

    mode: Text
    answer_order: AnswerOrder = "result-first"
    series: Series | None = None
    number_line: NumberLine | None = Field(
        default=None, description="紙上演習の初期値の数直線。印は mean,median,min,max"
    )
    anchor: Text = Field(description="直前の説明に一度だけ出る短い語句")
    misconception: Text
    action: Text
    observe: Text
    trials: list[Trial] = Field(min_length=2, max_length=2)


# 入力順と範囲は配信する操作部品と合わせる。比較・紙上演習は数式を必要としない。
class Explanation(BaseModel, extra="forbid"):
    practice: Practice | None = None
    reading_only: Text | None = None
    topic: Text
    goal: Text
    kinds: list[Kind] = Field(description="見せる順。文章のみは空")
    reason: Text
    fallback: Text
    link: Literal["rate-percent"] | None = Field(
        default=None, description="整数コードの出力を学習率（%）にするときだけ指定"
    )
    video: Video | None = None
    animation: Gradient | None = None
    editor: Editor | None = None
    svg: Diagram | None = None
    findings: list[MaterialFinding] = Field(default_factory=list)

    @model_validator(mode="after")
    def consistent(self) -> "Explanation":
        if self.link:
            if not self.editor or self.editor.language != "python-int-v1" or not self.animation:
                raise ValueError("学習率の連携には整数コードと勾配降下の両方が必要")
            output = self.editor.expected
            if (
                not re.fullmatch(r"[1-9][0-9]{0,2}", output)
                or int(output) / 100 != self.animation.rate
            ):
                raise ValueError("コードの出力と学習率が不一致。1〜150 の整数を1つ出力")
            if self.video and self.video.gradient != self.animation:
                raise ValueError("連携した動画の更新列とアニメーションの初期設定が不一致")
        if self.video and "video" not in self.kinds:
            raise ValueError("選択していない動画")
        if self.animation and "animation" not in self.kinds:
            raise ValueError("選択していないアニメーション")
        if self.editor and "editor" not in self.kinds:
            raise ValueError("選択していないコード")
        if self.svg and "svg" not in self.kinds:
            raise ValueError("選択していない図")
        if len(set(self.kinds)) != len(self.kinds):
            raise ValueError("教材の種類が重複")
        if any((f.topic, f.goal) != (self.topic, self.goal) for f in self.findings):
            raise ValueError("不足の記録と説明の項目・目標が不一致")
        return self
