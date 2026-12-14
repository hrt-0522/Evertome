"""仕事（job）：受け付けてから裏で動く、数秒より長い処理の記録（#149）。

入口は受け付けたら 202 と仕事を返し、終わったかどうかは仕事を読んで見る。仕事は本のフォルダ
（jobs/<ID>.json）に記録し、サーバーのメモリーだけに置かない。動かすのは API とは別のワーカーで、
API は仕事の列に積むだけ（#270）。ループは仕事にしない（何日も動き、
待ちと再開を繰り返すため。進行と実行の記録で表す）。
"""

import secrets
import time
from dataclasses import dataclass, field, replace
from typing import Any, Literal

JobKind = Literal[
    "intake_turn",  # 要件定義の 1 ターン
    "requirements_assessment",  # 要件書の変更の影響の見積もり
    "requirements_update",  # 「一部を直す」の設計書の書き換え
    "chat_turn",  # チャット欄の 1 ターン
    "llm_evaluation",  # LLM の採点役で、公開に出ている本を採点する（#346）
    "publish",  # テスト公開・公開（git の clone・push を待つ。#269）
    "rollback",  # 前に出したリリースに戻す（#269）
    "backup_repository",  # 控えのリポジトリを作って送る（#269）
    "backup_push",  # 控えに送る（#269）
    "ledger_triage",  # 決めごと台帳の候補の振り分け（#269）
    "check_import",  # 機械の検査を全章に通し、誤りを修正項目に取り込む（#269）
]
JobState = Literal["queued", "running", "succeeded", "failed", "canceled"]
ACTIVE_STATES: tuple[JobState, ...] = ("queued", "running")
JOB_ID_PATTERN = r"^job-[0-9a-f]{16}-[0-9a-f]{8}$"
# ワーカーが止まって、借りていた仕事を返さなかった（借りる期限が切れた。#270）
WORKER_STOPPED = (
    "仕事を動かすワーカーが止まったため、途中で終わりました。もう一度やり直してください"
)


@dataclass(frozen=True)
class Claim:
    """ワーカーが列から取り出した仕事（どの本の、どの仕事を、どのワーカーが借りているか）。"""

    book_id: str
    job_id: str
    worker_id: str | None = None  # まだ列で待っているあいだは None


def new_job_id() -> str:
    """時刻の順に並ぶ、重ならない ID（job-<ナノ秒の 16 進>-<乱数>）。"""
    return f"job-{time.time_ns():016x}-{secrets.token_hex(4)}"


@dataclass(frozen=True)
class Job:
    id: str
    kind: JobKind
    state: JobState
    accepted_at: str
    started_at: str | None = None
    finished_at: str | None = None
    error: str | None = None  # 失敗の理由（人に見せる文）
    idempotency_key: str | None = None  # 同じ要求の送り直しを見分ける鍵（Idempotency-Key）
    summary: str | None = None  # 何をしたかの一言（人に見せる文。結果の資源に残らないこと。#269）
    # 仕事の中身を決める値（ワーカーが仕事の種類ごとの手順に渡す。JSON にできる値だけ。#270）
    params: dict[str, Any] = field(default_factory=dict)

    @property
    def active(self) -> bool:
        return self.state in ACTIVE_STATES

    def running(self, at: str) -> "Job":
        return replace(self, state="running", started_at=at)

    def finished(
        self, state: JobState, at: str, error: str | None = None, summary: str | None = None
    ) -> "Job":
        return replace(self, state=state, finished_at=at, error=error, summary=summary)

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "state": self.state,
            "accepted_at": self.accepted_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "error": self.error,
            "idempotency_key": self.idempotency_key,
            "summary": self.summary,
            "params": self.params,
        }

    @staticmethod
    def from_json(data: dict[str, Any]) -> "Job":
        return Job(
            id=str(data["id"]),
            kind=data["kind"],
            state=data["state"],
            accepted_at=str(data["accepted_at"]),
            started_at=data.get("started_at"),
            finished_at=data.get("finished_at"),
            error=data.get("error"),
            idempotency_key=data.get("idempotency_key"),
            summary=data.get("summary"),
            params=dict(data.get("params") or {}),
        )
