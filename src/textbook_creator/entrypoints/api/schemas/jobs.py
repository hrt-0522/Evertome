"""仕事（長い処理）の型（#149）。"""

from typing import Annotated

from fastapi import Header
from pydantic import Field

from textbook_creator.domain.jobs import Job, JobKind, JobState
from textbook_creator.entrypoints.api.schemas.common import ApiModel
from textbook_creator.entrypoints.api.version import API_PREFIX

# 利用枠を使う POST の送り直しを見分ける鍵。同じ鍵なら、前に受け付けた仕事を返す
# （None を許す型にすると、約束の上で文字列 "null" も通ってしまうので、空を「付けない」とする）
IdempotencyKey = Annotated[
    str,
    Header(
        alias="Idempotency-Key",
        pattern=r"^(?:[A-Za-z0-9._:-]{8,200})?$",
        description="送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
    ),
]

# 仕事が終わったら読みに行く資源（本の ID のあとに付ける）
RESULT_PATHS: dict[JobKind, str] = {
    "intake_turn": "/intake",
    "requirements_assessment": "/intake",
    "requirements_update": "/intake",
    "chat_turn": "/chat",
    "llm_evaluation": "/evaluations",
    "publish": "/deployments",
    "rollback": "/deployments",
    "backup_repository": "/backup",
    "backup_push": "/backup",
    "ledger_triage": "/ledger",
    "check_import": "/revisions",
}


class JobInfo(ApiModel):
    """受け付けた仕事。終わるまでは state が queued か running。"""

    id: str
    kind: JobKind
    book_id: str
    state: JobState
    accepted_at: str
    started_at: str | None
    finished_at: str | None
    error: str | None = Field(description="失敗・取り消しの理由")
    summary: str | None = Field(
        description="何をしたかの一言（公開した URL・振り分けた数など。終わるまでは null）"
    )
    result_url: str = Field(description="終わったら読みに行く資源")

    @staticmethod
    def of_job(job: Job, book_id: str) -> "JobInfo":
        return JobInfo(
            id=job.id,
            kind=job.kind,
            book_id=book_id,
            state=job.state,
            accepted_at=job.accepted_at,
            started_at=job.started_at,
            finished_at=job.finished_at,
            error=job.error,
            summary=job.summary,
            result_url=f"{API_PREFIX}/books/{book_id}{RESULT_PATHS[job.kind]}",
        )

    @property
    def location(self) -> str:
        return f"{API_PREFIX}/jobs/{self.id}"


class JobPage(ApiModel):
    items: list[JobInfo]
    next_cursor: str | None
