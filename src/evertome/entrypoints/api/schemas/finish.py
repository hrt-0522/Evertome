"""仕上げの報告と、計画の文書（設計書・決めきれなかったこと・計画レビュー）の型（#146）。

報告（finish/report.json）は仕上げのグラフの最後に書いたもの。前の版の報告も読めるよう、
あとから足した項目には既定値を置く。
"""

from typing import Literal

from pydantic import Field

from evertome.entrypoints.api.schemas.common import ApiModel, NoteValue
from evertome.generation.application.phases.finish.schemas import FindingKind
from evertome.generation.domain.ledger import LedgerKind

FinishStatus = Literal["completed", "pending", "awaiting_human"]


class FinishState(ApiModel):
    """仕上げの状態。completed：仕上げのグラフが終わった（ここから修正のフェーズ）。
    pending：計画をやり直したので、章がそろったらもう一度仕上げる（report は前の仕上げのもの）。
    awaiting_human は前の作り（人が完成にしていたころ）の名残で、仕上げ済みとして扱う。"""

    status: FinishStatus | None = Field(default=None, description="まだ仕上げていなければ null")
    completed_at: str | None = None
    note: str | None = None


class FinishFinding(ApiModel):
    """レビューの指摘 1 件。"""

    kind: FindingKind = Field(description="表記・用語・言い回し・図は直す。食い違いは人が判断する")
    pages: list[str] = Field(description="関わるページの ID")
    location: str
    problem: str
    fix: str = Field(description="直し方の案")
    review: str | None = Field(default=None, description="指摘したレビューの名前")
    number: int | None = Field(
        default=None,
        validation_alias="番号",
        description="直す指摘の通し番号（仕上げエージェントの結果の finding と対応）",
    )
    # 直す先を振り分けるための印。画面では使わないので、答えには出さない
    touches_code: bool = Field(default=False, exclude=True)


class LedgerProposal(ApiModel):
    """レビューが見つけた、台帳に載せるべき決めごと。"""

    kind: LedgerKind
    subject: str
    value: str
    avoid: list[str]
    basis: str


class FinishReview(ApiModel):
    """レビュー 1 つの所見。"""

    name: str = Field(description="記録の名前（部の ID とレビューの種類）")
    title: str
    summary: str
    findings: list[FinishFinding]
    limitations: str = Field(default="", description="見られなかったこと")
    part_summary: list[str] = Field(
        default_factory=list, description="部ごとのレビューが読み取った、その部で言っていること"
    )
    ledger_candidates: list[LedgerProposal] = Field(default_factory=list)


class FinisherBatch(ApiModel):
    summary: str
    findings: list[int] = Field(description="束にした指摘の番号")


class FixResult(ApiModel):
    finding: int = Field(description="指摘の番号")
    done: bool
    note: str = Field(description="何をどう直したか。直さなかったなら理由")
    needs_code: bool = Field(default=False, exclude=True)
    unseen: bool = Field(default=False, exclude=True)


class FinisherReport(ApiModel):
    """仕上げエージェントが直した結果。"""

    summary: str = ""
    batches: list[FinisherBatch] = Field(default_factory=list)
    results: list[FixResult] = Field(default_factory=list)


class LedgerTally(ApiModel):
    candidates: int | None = Field(default=None, description="台帳の候補に足した数")
    conflicts: int | None = Field(default=None, description="台帳と食い違った数")
    added: int | None = Field(default=None, description="台帳に直接足していたころの数")


class FinishChecks(ApiModel):
    """直したあとに全ページに通した機械の検査。"""

    summary: str = ""
    problems: list[str] = Field(default_factory=list)


class ChapterNote(ApiModel):
    id: str
    title: str
    note: str
    note_code: str | None = Field(
        default=None, description="最後の結果の言い方（決まった文のとき。画面が言い直す。#470）"
    )
    note_values: dict[str, NoteValue] = Field(default_factory=dict, description="差し込む値")


class FinishReport(ApiModel):
    created_at: str
    # どの実行が作ったか（検証で使う）。画面では使わないので、答えには出さない
    run: str | None = Field(default=None, exclude=True)
    reviews: list[FinishReview]
    automatic: list[FinishFinding] = Field(description="仕上げエージェントが直す指摘")
    finisher: FinisherReport
    human: list[FinishFinding] = Field(description="人が判断する指摘")
    human_items: list[str] = Field(description="人が判断する指摘から作った修正項目の ID")
    check_items: list[str] = Field(
        default_factory=list, description="機械の検査から作った修正項目の ID"
    )
    ledger_candidates: int = Field(default=0, description="台帳の候補の数")
    ledger: LedgerTally
    checks: FinishChecks
    diff: str = Field(description="差分のファイル（本のフォルダからの相対パス）")
    needs_human_chapters: list[ChapterNote] = Field(description="要確認のまま残った章")
    assumptions: list[str] = Field(description="設計書の前提")
    ledger_conflicts: str = Field(description="決めごとの食い違いの記録（Markdown）")
    limitations: list[str] = Field(description="レビューが見られなかったこと")


class FinishView(ApiModel):
    """仕上げの状態と報告、仕上げエージェントが直した差分。"""

    state: FinishState
    report: FinishReport | None = Field(description="まだ報告がなければ null")
    diff: str = Field(description="仕上げエージェントが直した差分（unified diff）")


# ---- 計画の文書 ----


class PlanDocument(ApiModel):
    id: Literal["design", "issues", "reviews"] = Field(
        description="design：設計書、issues：決めきれなかったこと、reviews：計画レビュー"
    )
    title: str
    markdown: str
    updated_at: str | None


class PlanDocuments(ApiModel):
    """計画の文書（あるものだけ。多くて 3 つなので区切らない）。"""

    items: list[PlanDocument]
