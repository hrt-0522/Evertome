"""設計書の形。計画エージェントは構造化した出力でこの形を返す。

設計書 = 本の構成（Outline）＋ 部ごとの細分化（PartDetail）。実行フェーズは設計書だけを読む。

設計書の機械の検査（check_outline・check_part）もここに置く。決まった手順なので、プログラムで行う。
"""

import keyword
import math
import operator
import re
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from evertome.generation.domain.layout import COVER_ID, is_appendix
from evertome.generation.domain.line_contract import LEGEND, display_conflict
from evertome.generation.domain.motion import Motion
from evertome.generation.domain.series import (
    MARKS,
    Metric,
    NumberLine,
    Series,
    line_errors,
    line_needs,
    missing_line,
    normalized,
    series_errors,
)
from evertome.generation.domain.stage import Stage, stage_errors

Position = Literal["before", "after"]
AnswerOrder = Literal["result-first", "reason-first", "ascending-first"]


class Interaction(BaseModel, extra="forbid"):
    figure_position: Position | None = None
    layout: Literal["flow", "branch"] | None = None
    answer_order: AnswerOrder | None = None
    unit: str | None = Field(default=None, min_length=1, description="数列の入力単位")
    requirement: str = Field(min_length=1, description="要件書の読者操作の原文")
    mode: str = Field(
        min_length=1, description="必要な操作。どれでも実現できないときだけ unsupported"
    )
    metrics: list[Metric] = Field(default_factory=list, description="数列で必須の観測量")


class ChapterPlan(BaseModel):
    interactions: list[Interaction] = Field(default_factory=list)
    id: str = Field(description="章の ID。ch01 のように 2 桁の番号")
    title: str
    scope: str = Field(description="この章で扱うこと（2〜3 文）")
    out_of_scope: str = Field(default="", description="この章では扱わず、ほかの章に任せること")
    depends_on: list[str] = Field(default_factory=list, description="先に読む必要がある章の ID")
    key_sources: list[str] = Field(
        default_factory=list, description="根拠にする一次資料（URL か名前）"
    )


class PartPlan(BaseModel):
    id: str = Field(description="部の ID。p1 のように")
    title: str
    goal: str = Field(description="この部を読み終えるとできること")
    chapters: list[ChapterPlan]


class Term(BaseModel):
    term: str
    definition: str
    first_chapter: str = Field(description="最初に定義する章の ID")


class RequiredAsset(BaseModel):
    """執筆が自分では用意できず、人が入手して assets/<id>/ に置く素材（公式のアイコンなど）。"""

    id: str = Field(description="置くフォルダの名前（assets/<id>/）。英小文字・数字・ハイフン")
    title: str = Field(description="何の素材か（例：AWS 公式アーキテクチャアイコン）")
    purpose: str = Field(description="本の中で何に使うか")
    source: str = Field(description="入手先（公式の配布ページの URL）")
    steps: list[str] = Field(
        description="人がやる手順（どこから何を取ってきて、どう展開し、どのファイルを置くか）"
    )
    files: str = Field(
        description="置いたかを確かめるファイルの形（assets/<id>/ からの glob。例：**/*.svg）"
    )
    chapters: list[str] = Field(description="この素材を使う章の ID")


class AppendixPlan(BaseModel):
    """付録（章の後ろに置く、本文の章ではないページ）。原稿は manuscript/<id>/draft.html。"""

    id: str = Field(description="付録の ID。appA のように app と英大文字 1 字")
    title: str
    scope: str = Field(default="", description="この付録に載せること")


class Outline(BaseModel):
    title: str
    summary: str = Field(description="本全体の流れ（3〜5 文）")
    parts: list[PartPlan]
    glossary: list[Term] = Field(default_factory=list, description="本の中で表記を揃える用語")
    conventions: list[str] = Field(
        default_factory=list, description="本全体の決まり（表記、コードの書き方など）"
    )
    assumptions: list[str] = Field(
        default_factory=list, description="要件書で決めきれず、仮定したこと"
    )
    required_assets: list[RequiredAsset] = Field(
        default_factory=list,
        description="人が入手して置く素材（執筆が自分で用意できないもの）。なければ空",
    )
    appendices: list[AppendixPlan] = Field(
        default_factory=list,
        description="付録（開発環境の準備、早見表など、読者が要るときに引くもの）。章のあとに書く。"
        "scope に載せることを具体的に書く。なければ空",
    )


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Kind = Literal["svg", "animation", "video", "editor", "stage"]


class MaterialFinding(BaseModel, extra="forbid"):
    topic: Text
    goal: Text
    kind: Kind
    category: Literal["gap", "defect", "configuration"]
    need: Text = Field(description="本をまたいで比較できる不足機能の名前")
    template: Text = Field(description="版を含む名前。該当なしは none")
    attempted: Text
    fallback: Text


# 図の文は描くときに文字参照へ直す。比較の < > と割り算の // は通し、タグ・アドレス・改行を断る
MARKUP = re.compile(
    r"[\x00-\x1f]|</?[a-z][\w-]*(?:\s[^<>]*)?/?>|<!--"
    r"|(?:javascript|https?):|data:[a-z]+/|(?<![\w)\]])(?<![\w)\]] )//(?=[a-z])",
    re.I,
)


BoxText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)]


class Diagram(BaseModel, extra="forbid"):
    """共通の手順と、最後の箱から分かれる並列の行き先。"""

    position: Position = "after"
    branches: list[BoxText] = Field(default_factory=list, max_length=6)

    labels: list[BoxText] = Field(min_length=1, max_length=12)
    description: Text = Field(
        max_length=400,
        description="図の意味・順序を伝える読者向けの説明。alt と図注にそのまま掲載。400 字以内",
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
            if MARKUP.search(text):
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


def editorial(text: str) -> bool:
    """教材の作成・配置・開示を指示する文は読者への補足として使わない。"""
    return bool(
        re.search(
            r"details|<summary|<!--material:|fallback|執筆(者|役)|編集者|原稿に|"
            r"(?:JS|JavaScript).{0,12}(?:無効|なくても|なし).{0,50}(?:書く|載せ|表示させ|配置)|"
            r"(?:答え|解答|正解|計算過程|設問|本文|選択肢).{0,40}"
            r"(?:書く|書いて|載せ|記載|配置|表示する|隠す|入れる|折り[畳た]|示すこと)",
            text,
            re.I | re.S,
        )
    )


def diagram_instruction(text: str) -> bool:
    return editorial(text) or bool(
        re.search(
            r"(?:図示|作図|描画|図を作成)(?:する|して|せよ|[。.]?$)|"
            r"描(?:くこと|いてください|け$)|図にする|(?:示す|記す|配置する)こと|"
            r"(?:図|矢印|ラベル|ボックス|枠|色).{0,32}"
            r"(?:配置する|結ぶ|つなぐ|付ける|置く|描く|示すように|してください|すること)[。.]?$",
            text,
            re.S,
        )
    )


def supplement(p: Practice, fallback: str) -> str:
    if editorial(fallback) or any(
        fallback in (t.result, t.why, t.question) or t.question in fallback for t in p.trials
    ):
        return ""
    return fallback


def practice_errors(p: Practice) -> list[str]:
    ranges = CONTROL_RANGES.get(p.mode)
    if ranges is None:
        return [f"未対応の操作 {p.mode}。実測例の compare または紙上比較 paper と不足記録に替える"]
    errors = series_errors(p) if p.mode == "series" else []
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
    first, second = p.trials
    # 条件を変えて同じ問いに答えるのは、違いを見比べる良い問題。問いの文では判断しない
    if first.condition == second.condition or (ranges and first.values == second.values):
        errors.append("同じ問いを繰り返さず別条件で理解を確かめる")
    for t in p.trials:
        if (
            len(set(t.options)) != len(t.options)
            or t.correct >= len(t.options)
            or t.result == t.why
        ):
            errors.append("選択肢・正答と、観察結果とは別の理由を確認する")
        if p.mode == "series":
            continue
        if len(ranges) != len(t.values) or any(
            not lo <= v <= hi
            or not math.isclose((v - lo) / step, round((v - lo) / step), abs_tol=1e-8)
            for v, (lo, hi, step) in zip(t.values, ranges, strict=True)
        ):
            errors.append(f"{p.mode} の条件値が操作範囲と一致しない：{ranges}")
        elif not condition_matches(p.mode, t):
            errors.append(f"{p.mode} の表示条件「{t.condition}」と操作値が不一致")
    return errors


class Explanation(BaseModel, extra="forbid"):
    practice: Practice | None = None
    reading_only: Text | None = None
    topic: Text
    goal: Text
    motion: Motion | None = Field(default=None, description="kinds を選ぶ前に決める。新規は必須")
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
    stage: Stage | None = Field(default=None, description="動く図。手順を動かしてコマにする")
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
        if self.stage and "stage" not in self.kinds:
            raise ValueError("選択していない動く図")
        if len(set(self.kinds)) != len(self.kinds):
            raise ValueError("教材の種類が重複")
        if any((f.topic, f.goal) != (self.topic, self.goal) for f in self.findings):
            raise ValueError("不足の記録と説明の項目・目標が不一致")
        return self


def satisfies(point: Explanation, need: Interaction) -> bool:
    """別々の教材で条件を部分的に満たしていても、一つの操作にはならない。"""
    p, svg = point.practice, point.svg
    if not p or p.mode != need.mode:
        return False
    marks = line_needs(need.requirement)
    line = p.series or p.number_line
    if marks is not None and (
        not line or not marks <= MARKS.keys() or not marks.issubset(line.metrics)
    ):
        return False
    if need.metrics or need.unit:
        if not line or not set(need.metrics) <= set(line.metrics):
            return False
        if need.unit and need.unit != line.unit:
            return False
    if need.answer_order and need.answer_order != p.answer_order:
        return False
    if (
        need.figure_position
        and not (marks is not None and line and need.figure_position == "before")
        and (not svg or svg.position != need.figure_position)
    ):
        return False
    if need.layout and (not svg or bool(svg.branches) != (need.layout == "branch")):
        return False
    return True


def fulfilled(detail: "ChapterDetail", need: Interaction) -> bool:
    """章の約束を果たす教材があるか。動く図と掲載コードは、問いの有無に関わらず数える。"""
    points = [p for s in detail.sections for p in s.points if isinstance(p, Explanation)]
    if need.mode == "stage":
        return any(p.stage and "stage" in p.kinds for p in points)
    if need.mode == "code":
        return any(not x.fallback and not x.problems() for x in detail.listings or [])
    return any(satisfies(p, need) for p in points)


class SectionPlan(BaseModel):
    id: str = Field(description="節の ID。1.2 のように")
    title: str
    points: list[str | Explanation] = Field(description="この節で書くこと（箇条）")


class Artifact(BaseModel):
    id: str = Field(description="図なら fig-01-1、コードなら code-01-1 のように")
    title: str
    purpose: str = Field(description="何を分からせるための図・コードか")


class Listing(BaseModel, extra="forbid"):
    file: str = Field(pattern=r"^[a-zA-Z0-9_][a-zA-Z0-9_-]{0,85}\.[a-z0-9]{1,10}$")
    stdout: str = Field(max_length=32768)
    figures: list[Text] = Field(default_factory=list, max_length=8)
    mock: str = Field(default="", max_length=2048)
    fallback: str = Field(default="", max_length=500)

    def problems(self) -> list[str]:
        suffix = self.file.split(".")[-1]
        if self.fallback:
            if not self.stdout.strip() or self.figures or self.mock:
                return ["表示のみの例には検証済みの出力と理由を残す"]
            return []
        if suffix not in {"py", "sql", "js"}:
            return ["未対応の言語。検証済みの出力と fallback を指定する"]
        if self.mock and suffix == "sql":
            return ["固定モックは Python か JavaScript のみ"]
        if not self.stdout.strip() and not self.figures:
            return ["実行で確かめる出力または PNG がない"]
        if len(set(self.figures)) != len(self.figures) or any(
            not re.fullmatch(r"[\w-]+[.]png", f) for f in self.figures
        ):
            return ["図は重複しない PNG 名を指定する"]
        return []


class ChapterDetail(BaseModel):
    quality_version: int | None = None
    unmet: list[Text] = Field(default_factory=list)
    listings: list[Listing] | None = None
    chapter_id: str
    sections: list[SectionPlan]
    figures: list[Artifact] = Field(default_factory=list)
    code: list[Artifact] = Field(default_factory=list)
    acceptance: list[str] = Field(
        description="この章の合格の条件（機械か検査役が確かめられる書き方で）"
    )


class PartDetail(BaseModel):
    part_id: str
    chapters: list[ChapterDetail]


CHAPTER_ID = re.compile(r"^ch\d{2}$")


ASSET_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")


APPENDIX_ID = re.compile(r"^app[A-Z]$")


def chapter_numbers(outline: dict[str, Any]) -> dict[str, int]:
    """章 ID → 表示する番号（部をまたいだ通し番号、1 から）。

    番号は ID（ch05）ではなく設計書の並び順で決める（#60）。新しい章を差し込むとき、
    ID とファイルはそのままにして、空いている ID（ch23 など）を付けられるようにするため。
    """
    return {chapter_id: index for index, chapter_id in enumerate(chapter_ids(outline), start=1)}


def chapter_ids(outline: dict[str, Any]) -> list[str]:
    """設計書の構成（outline）に並ぶ章の ID（部をまたいだ並び順）。"""
    return [
        chapter["id"] for part in outline.get("parts", []) for chapter in part.get("chapters", [])
    ]


def parts_needing_detail(
    previous: Outline | None, revised: Outline, flagged: set[str]
) -> list[str]:
    """構成を直したあと、細分化をやり直す部の ID（構成の並び順）。

    細分化は、部の中身（題・ねらい・章）、章の通し番号（節の ID の頭になる）、
    本全体の決まり（用語・表記）に従って作る。どれも変わっていない部はやり直さない（#130）。
    指摘のあった部（flagged）は、変わっていなくてもやり直す。
    """
    if previous is None or (previous.glossary, previous.conventions) != (
        revised.glossary,
        revised.conventions,
    ):
        return [part.id for part in revised.parts]
    previous_parts = {part.id: part for part in previous.parts}
    previous_numbers = chapter_numbers(previous.model_dump())
    revised_numbers = chapter_numbers(revised.model_dump())
    redo = []
    for part in revised.parts:
        numbers_moved = any(
            previous_numbers.get(chapter.id) != revised_numbers[chapter.id]
            for chapter in part.chapters
        )
        if part.id in flagged or part != previous_parts.get(part.id) or numbers_moved:
            redo.append(part.id)
    return redo


def page_number(outline: dict[str, Any], page_id: str) -> int | str:
    """見出し・図のキャプションに使う番号。章は設計書の並び順、表紙は 0（#80）、付録は A・B。"""
    if is_appendix(page_id):
        return page_id[3:]
    return 0 if page_id == COVER_ID else chapter_numbers(outline)[page_id]


# 表紙の本文の 0.3 に置く目次の印。プログラムが部と章の目次に差し替える（#80）
TOC_MARKER = "<!--TOC-->"


def cover_plan(outline: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """表紙の本文の設計（部・章・細分化の形。#80）。計画エージェントは作らず、設計書から決める。

    表紙は設計書の題・要約・部と章の並び・付録だけから書くので、それが変われば設計も変わる
    （実行フェーズは設計の印が変わった表紙を書き直す）。
    """
    numbers = chapter_numbers(outline)
    parts = [
        {
            "title": part.get("title", ""),
            "chapters": [
                f"第 {numbers[chapter['id']]} 章　{chapter.get('title', '')}"
                for chapter in part.get("chapters", [])
            ],
        }
        for part in outline.get("parts", [])
    ]
    appendices = [appendix.get("title", "") for appendix in outline.get("appendices", [])]
    chapter = {
        "id": COVER_ID,
        "title": "表紙の本文",
        "scope": (
            "本の目次のページ（site/index.html）に、本の題の下に載せる本文。読者が最初に読む。"
            "この本が何を、どの順で、何のために扱うかを伝え、本全体の全体像を図 1 枚で示し、"
            "最後に目次を置く。"
        ),
        "out_of_scope": (
            "章の中身の説明（各章で扱う）。章の要約を章ごとに並べ直すこと（目次と重なる）。"
        ),
        "depends_on": list(numbers),
        "key_sources": [],
        "book": {
            "title": outline.get("title", ""),
            "summary": outline.get("summary", ""),
            "parts": parts,
            "appendices": appendices,
        },
    }
    detail = {
        "chapter_id": COVER_ID,
        "sections": [
            {
                "id": "0.1",
                "title": "本書の構成と読み方",
                "points": [
                    "この本が誰の何のための本か、読み終えると何ができるか（要件書の読者と目標から）",
                    "部の構成（各部が何を扱い、どうつながるか）と、読む順序（飛ばしてよい章があれば）",
                ],
            },
            {
                "id": "0.2",
                "title": "全体像",
                "points": [
                    "本全体で扱うものの全体像を図 0-1 で示し、"
                    "図の読み方と、どの部・章で扱うかを書く",
                ],
            },
            {
                "id": "0.3",
                "title": "目次",
                "points": [
                    f"見出しのあとに {TOC_MARKER} とだけ書く"
                    "（プログラムが部と章の目次に差し替える）",
                ],
            },
        ],
        "figures": [
            {
                "id": "fig-00-1",
                "title": "本書の全体像",
                "purpose": "本で扱うものと、そのつながりを 1 枚で示し、どの部・章で扱うかを添える",
            }
        ],
        "code": [],
        "acceptance": [
            "節 0.1〜0.3 がこの順にある",
            "図 0-1 があり、本で扱うものと各部・章との対応が読み取れる",
            f"0.3 に {TOC_MARKER} がある（目次を自分で書かない）",
            "章の中身を先回りして説明していない",
        ],
    }
    return {"id": "front", "title": "表紙"}, chapter, detail


def appendix_plan(item: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """付録の設計（部・章・細分化の形）。計画の役が決めた題と載せることから、プログラムが作る。"""
    letter = item["id"][3:]
    chapter = {
        "id": item["id"],
        "title": item["title"],
        "scope": item.get("scope") or item["title"],
        "out_of_scope": "章の説明のくり返し。付録に載せると決めていない新しい話題。",
        "depends_on": [],
        "key_sources": [],
    }
    detail = {
        "chapter_id": item["id"],
        "sections": [
            {
                "id": f"{letter}.1",
                "title": "この付録の使い方",
                "points": ["何を載せているか、本文のどこを読むときに使うか"],
            }
        ],
        "figures": [],
        "code": [],
        "acceptance": [
            "scope に書いたことが、すべて載っている",
            "本文が付録に任せたことに答えている",
            "手順・数値・一覧が、全章の原稿とコードに書かれた内容と食い違わない",
        ],
    }
    return {"id": "appendix", "title": "付録"}, chapter, detail


def figure_first(text: str) -> bool:
    """図を前提にした作業と、図の直後に解く指定を一つの文の中で探す。"""
    for sentence in re.split(r"[。！？!?\n]", text):
        match = re.search(
            r"図(?:を|で手順を)(?:見て|読んで|確認して)から"
            r"|図の(?:あと|後|直後)に.{0,40}?(?:紙上の問題|演習|練習問題|設問|問題を解)"
            r"|図の手順を.{0,20}?紙に(?:書き|写し)ながら(?:進め|解|計算)",
            sentence,
        )
        if match and not re.match(
            r"[^、,]{0,16}(?:なら(?:ば)?[、, ]|としたら|の場合は|置かない|設けない|配置しない)",
            sentence[match.end() :],
        ):
            return True
    return False


def parallel_conditions(labels: list[str]) -> bool:
    """単独の「なら」は仮定や順次手順にも現れる。同じ判断対象の別条件を探す。"""
    previous = None
    for label in labels:
        condition = re.match(
            r"([^、,。]+?)(の場合|のとき|の時は|ならば|なら(?=[、,：:\s]|$))", label
        )
        if not condition or label.startswith(("次に", "その後", "続いて", "あなた", "読者")):
            previous = None
            continue
        parts = re.split("[がは]", condition[1], maxsplit=1)
        if len(parts) == 1 and condition[2] == "なら":
            # 「初めてなら」のような読者への助言から分岐を推定しない。
            previous = None
            continue
        subject, value = parts if len(parts) == 2 else ("", parts[0])
        if previous and previous[0] == subject and previous[1] != value:
            return True
        previous = (subject, value)
    return False


def check_outline(outline: Outline) -> list[str]:
    problems = []
    chapters = [chapter for part in outline.parts for chapter in part.chapters]
    ids = [chapter.id for chapter in chapters]
    duplicated = sorted({i for i in ids if ids.count(i) > 1})
    if duplicated:
        problems.append("章の ID が重なっている：" + "、".join(duplicated))
    bad = [i for i in ids if not CHAPTER_ID.match(i)]
    if bad:
        problems.append("章の ID の形が違う（ch01 の形にする）：" + "、".join(bad))
    part_ids = [part.id for part in outline.parts]
    if len(set(part_ids)) != len(part_ids):
        problems.append("部の ID が重なっている")
    known = set(ids)
    order = {chapter_id: index for index, chapter_id in enumerate(ids)}
    for chapter in chapters:
        for index, need in enumerate(chapter.interactions):
            where = f"要件未達：{chapter.id} interactions[{index}]"
            if need.mode not in {*CONTROL_RANGES, "stage", "code", "unsupported"}:
                problems.append(f"{where} 知らない操作 {need.mode}")
            marks = line_needs(need.requirement)
            if marks is not None and (
                need.mode not in ("paper", "series")
                or not marks <= MARKS.keys()
                or not marks.issubset(need.metrics)
            ):
                problems.append(
                    f"{where} 数直線は series または paper。比較する位置 {sorted(marks)}"
                    " を metrics にそろえる。印にできるのは mean,median,min,max"
                )
            if need.mode != "series" and (
                need.answer_order == "ascending-first"
                or (need.mode != "paper" and (need.unit or need.metrics))
            ):
                problems.append(f"{where} 数列の単位・観測量・自動昇順は series に指定")
            if need.figure_position != "before" and figure_first(need.requirement):
                problems.append(f"{where} 図を先に見る指定を figure_position=before に反映")
            if need.layout != "branch" and re.search("図で場合分け|分岐図", need.requirement):
                problems.append(f"{where} 分岐図の指定を layout=branch に反映")
        for dependency in chapter.depends_on:
            if dependency not in known:
                problems.append(f"{chapter.id} が知らない章 {dependency} に依存している")
            elif order[dependency] >= order[chapter.id]:
                problems.append(
                    f"{chapter.id} があとの章 {dependency} に依存している（読む順と逆）"
                )
    for term in outline.glossary:
        if term.first_chapter not in known:
            problems.append(f"用語「{term.term}」を定義する章 {term.first_chapter} がない")
    appendix_ids = [appendix.id for appendix in outline.appendices]
    if len(set(appendix_ids)) != len(appendix_ids):
        problems.append("付録の ID が重なっている")
    bad_appendices = [i for i in appendix_ids if not APPENDIX_ID.match(i)]
    if bad_appendices:
        problems.append("付録の ID の形が違う（appA の形にする）：" + "、".join(bad_appendices))
    asset_ids = [asset.id for asset in outline.required_assets]
    if len(set(asset_ids)) != len(asset_ids):
        problems.append("素材の ID が重なっている")
    for asset in outline.required_assets:
        if not ASSET_ID.match(asset.id):
            problems.append(f"素材の ID の形が違う（英小文字・数字・ハイフン）：{asset.id}")
        if not asset.files.strip() or asset.files.startswith("/") or ".." in asset.files:
            problems.append(f"素材 {asset.id} の確かめるファイルの形が使えない：{asset.files!r}")
        if not asset.steps:
            problems.append(f"素材 {asset.id} に、人がやる手順がない")
        unknown = [chapter_id for chapter_id in asset.chapters if chapter_id not in known]
        if unknown or not asset.chapters:
            problems.append(f"素材 {asset.id} を使う章がない・知らない章：" + "、".join(unknown))
    return problems


def check_part(outline: Outline, detail: PartDetail) -> list[str]:
    part = next((p for p in outline.parts if p.id == detail.part_id), None)
    if part is None:
        return [f"構成にない部 {detail.part_id} の細分化がある"]
    problems = []
    expected = [chapter.id for chapter in part.chapters]
    got = [chapter.chapter_id for chapter in detail.chapters]
    missing = [i for i in expected if i not in got]
    extra = [i for i in got if i not in expected]
    if missing:
        problems.append(f"{part.id} で細分化していない章：" + "、".join(missing))
    if extra:
        problems.append(f"{part.id} の構成にない章：" + "、".join(extra))
    numbers = chapter_numbers(outline.model_dump())
    for chapter in detail.chapters:
        if not chapter.sections:
            problems.append(f"{chapter.chapter_id} に節がない")
        number = numbers.get(chapter.chapter_id)
        wrong = [
            section.id
            for section in chapter.sections
            if number is not None and not section.id.startswith(f"{number}.")
        ]
        if wrong:
            problems.append(
                f"{chapter.chapter_id} は第 {number} 章なので、節の ID は「{number}.」で始める："
                + "、".join(wrong)
            )
        if not chapter.acceptance:
            problems.append(f"{chapter.chapter_id} に合格の条件がない")
    return problems


def instruction(text: str) -> bool:
    return editorial(text) or bool(
        re.search(
            r"(?:読者|学習者|生徒|ユーザー)(?:に|へ).{0,60}(?:させ|促す|示す|提示|答えさ|選ばせ|考えさ|見せ|気づかせ)|"
            r"(?:比較|操作|確認|観察|移動|追加|予想|入力)させ(?:る|ます|て)|"
            r"(?:凡例|印|点|破線|数直線|スライダー|ボタン).{0,24}(?:描画|実装|配置|表示)(?:する|して|させ|せよ|すること)",
            text,
        )
    )


def reader_errors(point: Explanation, style: str, uses_line: bool = False) -> list[str]:
    """文体を明示した本だけ、説明文の明らかな終止形を検査。ラベルや数式は対象外。"""
    texts = {"fallback": point.fallback}
    errors = []
    if editorial(point.fallback):
        errors.append("【設計】fallback の編集指示を読者向けの補足に直す")
    if point.svg:
        svg = point.svg
        texts["svg.description"] = svg.description
        if any(editorial(label) for label in [*svg.labels, *svg.branches]):
            errors.append("【設計】図の手順・分岐から編集指示を除く")
        if parallel_conditions(svg.labels):
            errors.append("【設計】場合別の手順は直列の labels から並列の branches に移す")
        if (
            point.practice
            and svg.position == "after"
            and any(
                figure_first(text)
                for text in (
                    point.reason,
                    point.goal,
                    point.topic,
                    svg.description,
                    point.practice.anchor,
                    point.practice.action,
                    point.practice.observe,
                )
            )
        ):
            errors.append("【設計】図を先に読むなら svg.position を before にする")
        if diagram_instruction(point.svg.description):
            errors.append("【設計】svg.description は作図指示を除き図の順序と意味を読者に伝える")
    if point.video:
        texts["video.description"] = point.video.description
    p = point.practice
    descriptions = [point.topic, point.goal, point.reason, point.fallback]
    if point.svg:
        descriptions.append(point.svg.description)
    if p:
        descriptions.extend(
            [
                p.anchor,
                p.action,
                p.observe,
                *(t.condition for t in p.trials),
                *(t.question for t in p.trials),
            ]
        )
    line = (p.series or p.number_line) if p else None
    for text in descriptions:
        if (marks := line_needs(text)) is not None and (
            not line or not marks <= MARKS.keys() or not marks.issubset(line.metrics)
        ):
            errors.append(
                "【設計】数直線には series または paper.number_line が必要。"
                "比較する印を同じ metrics に指定：" + ",".join(sorted(marks))
            )
            break
    if point.practice:
        texts.update(action=point.practice.action, observe=point.practice.observe)
        for i, trial in enumerate(point.practice.trials):
            texts[f"trials[{i}].condition"] = trial.condition
            texts[f"trials[{i}].question"] = trial.question
            p = point.practice
            visible = (trial.question, trial.condition, p.action, p.observe, *trial.options)
            if point.svg:
                visible = (*visible, point.svg.description, *point.svg.labels, *point.svg.branches)
            label = (
                re.escape(trial.options[trial.correct])
                if trial.correct < len(trial.options)
                else None
            )
            if any(
                trial.why in text
                or (len(trial.result) >= 6 and trial.result in text and text not in trial.options)
                or re.search(r"[（(]正解[）)]", text)
                or (label and re.search(rf"(?:答え|正解)[は：:]\s*{label}", text))
                for text in visible
            ):
                errors.append(
                    f"【設計】trials[{i}] の正答・理由の先出しを除き result と why に移す"
                )
            texts[f"trials[{i}].why"] = trial.why
            texts[f"trials[{i}].result"] = trial.result
    errors.extend(copy_errors(texts, style))
    if uses_line or line or any("数直線" in text for text in descriptions):
        errors.extend(legend_errors(point))
    return errors


def legend_errors(point: Explanation) -> list[str]:
    texts = dict(fallback=point.fallback, topic=point.topic, goal=point.goal, reason=point.reason)
    if p := point.practice:
        texts.update(action=p.action, observe=p.observe, anchor=p.anchor)
        for i, t in enumerate(p.trials):
            for field in ("condition", "question", "result", "why"):
                texts[f"trials[{i}].{field}"] = getattr(t, field)
            texts.update({f"trials[{i}].options[{j}]": opt for j, opt in enumerate(t.options)})
    if point.svg:
        texts["svg.description"] = point.svg.description
        for field in ("labels", "branches"):
            texts.update(
                {f"svg.{field}[{j}]": label for j, label in enumerate(getattr(point.svg, field))}
            )
    return [
        f"【設計】{key} の印・表示規約を修正。{LEGEND}、全て紫。結果は小数最大6桁"
        for key, text in texts.items()
        if display_conflict(text)
    ]


def copy_errors(texts: dict[str, str], style: str) -> list[str]:
    errors = []
    polite = bool(re.search("です[・、/ ]*ます|敬体", style))
    plain = bool(re.search("である調|常体|だ・である|^である$", style))
    for field, text in texts.items():
        if (
            field in ("action", "observe") or field.endswith((".condition", ".question"))
        ) and instruction(text):
            errors.append(f"【設計】{field} の制作指示を除き、読者自身の操作・条件・観察に直す")
        if field == "video.description" and editorial(text):
            errors.append("【設計】video.description に編集指示を入れず内容を説明する")
        if polite == plain:
            continue
        mismatch = (
            r"[うくぐすつぬぶむるいだた]。|(?:である|なのだ|からだ|となる|になる|する)$"
            if polite
            else r"(?:です|ます|ました|でした|ません)(?:。|$)"
        )
        if polite:
            text = re.sub(r"(?:です|ます|ください|ました|でした)。", "", text)
        if re.search(mismatch, text):
            errors.append(
                f"【設計】{field} の説明文を要件の{'です・ます' if polite else '常体'}にそろえる"
            )
    return errors


STAGE_PROBLEM = "【動く図】"


def point_stage_errors(point: Explanation) -> list[str]:
    if "stage" not in point.kinds:
        return []
    if not point.stage:
        return ["stage の設定がない"]
    errors = stage_errors(point.stage, point.practice.trials if point.practice else ())
    if editorial(point.stage.description) or editorial(point.stage.title):
        errors.append("title と description の制作指示を除き、読者に見る所を伝える")
    return errors


def practice_issues(detail: PartDetail, style: str = "") -> list[tuple[str, SectionPlan, int, str]]:
    """新規の計画に適用する。確定済みの文字列の設計書はそのまま読める。"""
    issues = []
    for chapter in detail.chapters:
        uses_line = any(
            isinstance(pt, Explanation)
            and pt.practice
            and (pt.practice.series or pt.practice.number_line)
            for sec in chapter.sections
            for pt in sec.points
        )
        seen = set()
        for section in chapter.sections:
            plots = [
                set[str](line.metrics)
                for item in section.points
                if isinstance(item, Explanation)
                and item.practice
                and (line := item.practice.series or item.practice.number_line)
            ]
            for i, point in enumerate(section.points):
                reasons = (
                    reader_errors(point, style, uses_line) if isinstance(point, Explanation) else []
                )
                if i == 0 and missing_line(section.title, plots):
                    reasons.append(
                        "【設計】節題の数直線と印を同じ節の series または paper.number_line に指定"
                    )
                if isinstance(point, Explanation) and "svg" in point.kinds and not point.svg:
                    reasons.append("【設計】選択した図の svg に手順と説明を指定")
                if isinstance(point, Explanation):
                    reasons.extend(STAGE_PROBLEM + e for e in point_stage_errors(point))
                if isinstance(point, Explanation) and point.reading_only and not point.practice:
                    if any(getattr(point, k) is None for k in point.kinds):
                        reasons.append("選択した教材の設定がない")
                elif isinstance(point, str) or not point.practice:
                    reasons.append("読者の誤解、予想、観察、別条件の practice がない")
                else:
                    p = point.practice
                    reasons.extend(practice_errors(p))
                    if not editorial(point.fallback) and not supplement(p, point.fallback):
                        reasons.append(
                            "【設計】fallback は読者向けの別手順にし、編集指示や設問の再掲を除く"
                        )
                    if any(editorial(x) for x in (p.action, p.observe, p.misconception)):
                        reasons.append("【設計】操作説明に編集指示を含めず読者の言葉に直す")
                    for j, trial in enumerate(p.trials):
                        if trial.question in p.anchor:
                            reasons.append("【設計】anchor は問いを含まない導入段落の語句にする")
                        if any(
                            editorial(x)
                            for x in (
                                trial.condition,
                                trial.question,
                                trial.why,
                                trial.result,
                                *trial.options,
                            )
                        ):
                            reasons.append(
                                f"【設計】trials[{j}] の編集指示を除き読者向けの文に直す"
                            )
                    signature = tuple(
                        sorted((normalized(t.question), normalized(t.why)) for t in p.trials)
                    )
                    if signature in seen:
                        reasons.append("同じ予想と確認の重複。観察する量か別条件を見直す")
                    seen.add(signature)
                    for kind in point.kinds:
                        if getattr(point, kind) is None:
                            reasons.append(f"{kind} の設定がない")
                    if point.editor and point.editor.language != "python-int-v1":
                        reasons.append("未対応の言語。実行を求めず紙面で結果を比較する")
                if reasons:
                    issues.append((chapter.chapter_id, section, i, "、".join(reasons)))
    return issues


def drop_broken_stages(detail: PartDetail) -> bool:
    """上限まで直らなかった動く図だけを外し、代替と理由を残す。本づくりは止めない。"""
    dropped = False
    for chapter in detail.chapters:
        for section in chapter.sections:
            for point in section.points:
                if not isinstance(point, Explanation):
                    continue
                errors = point_stage_errors(point)
                if not errors:
                    continue
                point.findings.append(
                    MaterialFinding(
                        topic=point.topic,
                        goal=point.goal,
                        kind="stage",
                        category="configuration",
                        need=point.stage.title if point.stage else point.goal,
                        template="stage-v1",
                        attempted="、".join(errors)[:1000],
                        fallback=point.fallback,
                    )
                )
                point.stage = None
                point.kinds = [kind for kind in point.kinds if kind != "stage"]
                dropped = True
    return dropped


def use_static_alternatives(detail: PartDetail) -> bool:
    """上限でも使えない操作は配信せず、目標と代替を残す。"""
    dropped = drop_broken_stages(detail)
    issues = practice_issues(detail)
    for _, section, i, reason in issues:
        point = section.points[i]
        if isinstance(point, str):
            continue
        if "【設計】" in reason:
            continue
        trial = point.practice
        if trial:
            paper = trial.model_copy(
                update={
                    "mode": "paper",
                    "series": None,
                    "trials": [t.model_copy(update={"values": []}) for t in trial.trials],
                }
            )
            point.practice = (
                None if trial.series or practice_errors(paper) or "重複" in reason else paper
            )
        point.findings.append(
            MaterialFinding(
                topic=point.topic,
                goal=point.goal,
                kind=point.kinds[0] if point.kinds else "svg",
                category="gap" if "未対応" in reason else "configuration",
                need=trial.mode if trial else point.goal,
                template="none",
                attempted=reason,
                fallback=point.fallback,
            )
        )
        point.kinds = [k for k in point.kinds if getattr(point, k) is not None]
        if point.editor and point.editor.language != "python-int-v1":
            point.kinds.remove("editor")
            point.editor = None
            point.link = None
    return dropped or bool(issues)
