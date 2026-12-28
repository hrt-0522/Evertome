"""仕上げフェーズの役が返す形（構造化した出力）。

一貫性レビューは 2 段（docs/design/overview.md）。部ごとに読む段は、指摘に加えて
「この部で言っていること」の要約と、台帳に載せるべき決めごとを返す。全体を照らす段は、部ごとの要約と決めごとを並べて、
部をまたぐ食い違いを探す。
"""

from typing import Literal

from pydantic import BaseModel, Field

from evertome.generation.domain.ledger import LedgerCandidate

FindingKind = Literal["表記", "用語", "言い回し", "図", "食い違い"]


# 仕上げエージェントが自動で直す種類（docs/design/overview.md。用語の揺れも表記として扱う）
AUTO_FIX_KINDS: set[str] = {"表記", "用語", "言い回し", "図"}


PART_REVIEW = "PartConsistencyReview"


CROSS_REVIEW = "CrossConsistencyReview"


FIGURE_REVIEW = "FigureReview"


FINISHER_REPORT = "FinisherReport"


class Finding(BaseModel):
    kind: FindingKind = Field(
        description=(
            "表記・用語・言い回し・図は仕上げエージェントが直す。"
            "食い違い（章と章で事実や説明が矛盾する、参照先が違う）は仕上げでは直さず、"
            "修正の振り分け役に回す（直し方を決めるか、著者に聞くかを決める）"
        )
    )
    pages: list[str] = Field(description="関わるページの ID（ch05、appB など）。章をまたぐなら全部")
    location: str = Field(description="場所。節の番号、図の番号、ファイルの名前")
    problem: str = Field(description="何が問題か")
    fix: str = Field(
        description=(
            "どう直すか（表記・用語は、正しい書き方と直す箇所を具体的に。"
            "食い違いは、原稿を確かめたうえで、どちらを正とするのがよいかの案と根拠）"
        )
    )
    touches_code: bool = Field(
        default=False,
        description=(
            "直すのに、掲載コード（本文のコード欄、`code/` のファイル、その出力）を"
            "変える必要があるか。本文とコードを一緒に直して動かし直すので、修正のフェーズに回す"
        ),
    )


class Review(BaseModel):
    summary: str = Field(description="見た範囲の所見の要約（2〜4 文）")
    findings: list[Finding] = Field(description="指摘。重要な順。なければ空")
    limitations: str = Field(default="", description="見られなかったこと（読み切れなかった章など）")


class PartReview(Review):
    part_summary: list[str] = Field(
        description=(
            "この部で言っていること。ほかの部と食い違いうる主張・勧め・定義・数値・"
            "章どうしの参照を、1 行 1 件で（章の ID を添える）"
        )
    )
    ledger_candidates: list[LedgerCandidate] = Field(
        default_factory=list,
        description="台帳にまだなく、本全体でぶれてはいけない決めごと（用語・数値・名前など）",
    )


class FixResult(BaseModel):
    finding: int = Field(description="渡された指摘の「番号」")
    done: bool
    note: str = Field(description="何をどう直したか。直さなかったなら理由")
    needs_code: bool = Field(
        default=False, description="掲載コードを変えないと直せないので、直さなかったか"
    )


class FinisherReport(BaseModel):
    summary: str = Field(description="直したことの要約")
    results: list[FixResult] = Field(description="渡された指摘の 1 件ごとの結果")
