"""要件定義（対話・下書き・資料・確定・変更の見積もり）と、確定した要件書の型（#145）。"""

from typing import Literal

from pydantic import Field, JsonValue, RootModel

from evertome.entrypoints.api.schemas.books import LoopStatus
from evertome.entrypoints.api.schemas.common import ApiModel
from evertome.entrypoints.api.schemas.dialog import Activity, AnswerValue, Question, Speaker
from evertome.entrypoints.api.schemas.jobs import JobInfo
from evertome.generation.domain.resources import ResourceKind

ChangeStatus = Literal["assessing", "assessed", "failed", "applying", "apply_failed", "applied"]
ChangeDecision = Literal["partial", "whole"]


class RequirementsDocument(RootModel[dict[str, JsonValue]]):
    """要件書の中身（下書きと確定したバージョン）。

    項目の形は分野の設定が決める（GET /books/{book_id} の intake.schema にある JSON Schema）ので、
    API の型では決めない。サーバーは、その JSON Schema にない項目を捨てる。"""


class IntakeEntry(ApiModel):
    """要件定義の会話の 1 件。"""

    role: Speaker
    time: str
    text: str | None = None
    questions: list[Question] | None = Field(None, description="エージェントが聞いたこと")
    answers: dict[str, AnswerValue] | None = Field(None, description="質問の ID ごとの人の答え")
    draft_patch: RequirementsDocument | None = Field(
        None, description="このターンでエージェントが下書きに足した・直した項目"
    )
    ready: bool | None = Field(None, description="エージェントから見て確定できる状態か")
    version: int | None = Field(None, description="確定したバージョンの番号（確定の知らせ）")
    edited: bool | None = Field(None, description="人が下書きを直接直した知らせ")


class RequirementsVersionInfo(ApiModel):
    """確定した要件書のバージョン。"""

    number: int = Field(ge=1)
    committed_at: str


class IntakeResource(ApiModel):
    """人が置いた資料と、エージェントが読めるか（#71）。"""

    name: str
    size: int = Field(description="バイト数")
    kind: ResourceKind
    kind_label: str
    readable: bool
    read_path: str | None = Field(description="エージェントが読む、読める形にしたファイル")
    pages: int | None
    empty_pages: int = Field(description="文字を取り出せなかったページの数（PDF）")
    note: str
    summary: str = Field(description="画面に出す一言")


class ChapterRewrite(ApiModel):
    chapter_id: str
    reason: str


class NewChapter(ApiModel):
    title: str
    part_id: str
    after: str
    scope: str
    reason: str


class ChangeApplied(ApiModel):
    """一部を直した結果。"""

    design_version: int
    added_chapters: list[str] = Field(description="足した章の ID")
    rewrite: list[str] = Field(description="書き直す修正項目にした章の ID")
    renumber: list[str] = Field(description="番号をそろえる修正項目にしたページ")
    items: list[str] = Field(description="足した修正項目の ID")


class RequirementsChange(ApiModel):
    """設計書より新しい要件書のバージョンの、影響の見積もりと人の選択（#62）。"""

    version: int
    previous: int = Field(description="設計書が元にしたバージョン（なければ 0）")
    status: ChangeStatus
    decision: ChangeDecision | Literal[""] = Field(description="人の選択（まだなら空）")
    started_at: str | None = None
    assessed_at: str | None = None
    decided_at: str | None = None
    applied_at: str | None = None
    error: str | None = None
    scope: ChangeDecision | None = Field(None, description="見積もり役のおすすめ")
    reason: str | None = None
    rewrite: list[ChapterRewrite] | None = None
    new_chapters: list[NewChapter] | None = None
    other: list[str] | None = Field(None, description="自動ではやらないこと")
    design_version: int | None = None
    summary: ChangeApplied | None = None


class RequirementsProblem(ApiModel):
    """確定を止めている検査の結果 1 つ（#460）。画面は code と values から言語ごとに言い直す。"""

    code: str = Field(
        description="missing（埋まっていない）や分野の設定が決めた code。other は文だけ"
    )
    values: dict[str, str] = Field(description="文に差し込む値（missing は field に項目の名前）")
    text: str = Field(description="日本語の文")


class IntakeState(ApiModel):
    """要件定義の今の状態。"""

    conversation: list[IntakeEntry]
    draft: RequirementsDocument
    draft_etag: str = Field(description="下書きの印。直す・確定するときに If-Match に入れる")
    problems: list[str] = Field(description="確定を止めている検査の結果")
    problem_details: list[RequirementsProblem] = Field(
        description="problems と同じ順の、code と値（#460）"
    )
    can_commit: bool
    versions: list[RequirementsVersionInfo] = Field(description="確定したバージョン（古い順）")
    pending_questions: list[Question] = Field(description="まだ答えていない質問")
    busy: bool = Field(description="エージェントが考えている途中か")
    error: str | None = Field(description="直前のターンで起きた誤り")
    activity: Activity | None
    committed: RequirementsDocument | None = Field(description="いちばん新しいバージョンの中身")
    change: RequirementsChange | None
    resources: list[IntakeResource]


class IntakeTurn(ApiModel):
    """人の番：質問への答えと、自由に書いた文。"""

    answers: dict[str, AnswerValue] = Field(default_factory=dict)
    text: str = ""


class CommittedRequirements(ApiModel):
    """確定した結果。設計書がなければ計画が始まり、あれば影響の見積もりが始まる。"""

    version: RequirementsVersionInfo
    status: LoopStatus
    job: JobInfo | None = Field(description="始めた影響の見積もり（設計書がある本のとき）")


class ChangeDecisionRequest(ApiModel):
    decision: ChangeDecision = Field(
        description="partial：設計書の一部を直して続ける、whole：計画からやり直す"
    )


class ChangeDecided(ApiModel):
    change: RequirementsChange
    status: LoopStatus
    job: JobInfo | None = Field(description="始めた設計書の書き換え（一部を直すとき）")


class RequirementsVersionPage(ApiModel):
    items: list[RequirementsVersionInfo]
    next_cursor: str | None


class RequirementsVersionContent(RequirementsVersionInfo):
    requirements: RequirementsDocument


class BookRequirements(ApiModel):
    """本ごとの、確定した要件書のいちばん新しいバージョン。"""

    book_id: str
    book_name: str
    number: int
    committed_at: str


class BookRequirementsPage(ApiModel):
    items: list[BookRequirements]
    next_cursor: str | None
