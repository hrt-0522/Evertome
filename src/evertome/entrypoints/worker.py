"""ワーカー（#270）：仕事の列から仕事を借りて、種類ごとの手順で動かす。

API は仕事を受け付けて列に積むだけで、中身はここで動かす（ADR 0079）。手順は、仕事の種類と
仕事の値（job.params）から、生成の基盤（application）と配布の基盤（delivery）を呼ぶ。両方を知って
よいのは入口の層だけなので、ここに置く。

`evertome worker` で別のプロセスとして常駐させる（launchd）。テストでは画面のサーバーの中で同じ
ワーカーを動かす（create_app の inline_worker）。
"""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from evertome.delivery.application.deployments import Delivery
from evertome.delivery.domain.publishing import (
    PublishError,
    PublishFailedError,
    PublishResult,
    PublishTarget,
)
from evertome.entrypoints import evaluating
from evertome.entrypoints import publishing as publish_flow
from evertome.generation.application import (
    books,
    ledger,
    partial_update,
    requirements_change,
    revisions,
    versioning,
)
from evertome.generation.application.chat.turn import ChatTurnRunner
from evertome.generation.application.jobs import Handler, Worker
from evertome.generation.application.publishing import NotReadyToPublishError
from evertome.generation.application.services import BookServices
from evertome.generation.application.supervisor import Supervisor
from evertome.generation.domain.book import Book
from evertome.generation.domain.jobs import Job, JobKind
from evertome.generation.domain.ports import (
    BackupRepositories,
    BookCatalog,
    BookVersioning,
    JobQueue,
)
from evertome.generation.domain.versioning import BackupRepositoryError, VersioningError

logger = logging.getLogger(__name__)


class JobError(RuntimeError):
    """仕事の中の失敗（仕事の error に、人に見せる文として残る）。"""


@dataclass
class JobDeps:
    """ワーカーの手順が使う部品（bootstrap.py が組み立てる。画面のサーバーと同じもの）。"""

    catalog: BookCatalog
    open_book: Callable[[Path], BookServices]
    supervisor: Supervisor
    delivery: Delivery
    backup_repositories: BackupRepositories
    evaluations: evaluating.Evaluations | None = None

    def book(self, book_id: str) -> Book:
        book = self.catalog.get(book_id)
        if book is None:
            raise JobError(f"本がありません：{book_id}")
        return book

    def services_by_id(self, book_id: str) -> BookServices:
        return self.open_book(self.book(book_id).root)


def backup_summary(data: dict) -> str:
    """控えの仕事の結果の一言（送れなかった理由は控えの状態の last_error にも出る）。"""
    if data.get("last_error"):
        return f"控えに送れませんでした：{data['last_error']}"
    return f"控えに送りました（{data['remote_url']}）"


def triage_summary(report: str, revisions_added: int) -> str:
    """振り分けの報告に、本文を直すために足した修正項目の数を添える。"""
    if not revisions_added:
        return report
    return f"{report}（本文を直す修正項目を {revisions_added} 件足しました）"


def job_handlers(deps: JobDeps) -> dict[JobKind, Handler]:
    """仕事の種類ごとの手順。値は job.params（API のルーターが受け付けたときに入れる）。"""

    async def intake_turn(book_id: str, job: Job) -> None:
        book = deps.book(book_id)
        others = books.other_requirements(deps.catalog, deps.open_book, book)
        runner = books.intake(deps.services_by_id(book_id), book.simulate, others)
        await runner.answer(job.params.get("answers") or {}, job.params.get("text", ""))

    async def requirements_assessment(book_id: str, job: Job) -> None:
        book = deps.book(book_id)
        await requirements_change.assess(deps.services_by_id(book_id), book.simulate)

    async def requirements_update(book_id: str, job: Job) -> None:
        # 一部を直す：設計書の該当部分を直し、終わったら本の状態から決まるフェーズを始める（#64）
        book = deps.book(book_id)
        await partial_update.update(deps.services_by_id(book_id), book.simulate)
        deps.supervisor.start(book, fresh=True)

    async def chat_turn(book_id: str, job: Job) -> None:
        book = deps.book(book_id)
        runner = ChatTurnRunner(deps.services_by_id(book_id), simulate=book.simulate)
        params = job.params
        await runner.send(
            params.get("text", ""), params.get("answers") or {}, params.get("page", "book")
        )

    async def llm_evaluation(book_id: str, job: Job) -> None:
        book = deps.book(book_id)
        if deps.evaluations is None:
            raise JobError("LLM の採点役を動かす Claude がつながっていません")

        def open_versioning(wanted: str) -> BookVersioning | None:
            return deps.services_by_id(book_id).versioning if wanted == book.id else None

        # 実験の本（target が experiment）は公開の先を見ず、最新の記録を採点する（#536）
        wanted = job.params["target"]
        target = PublishTarget.PRODUCTION if book.experiment else PublishTarget(wanted)
        await asyncio.to_thread(
            evaluating.evaluate_with_llm,
            deps.evaluations,
            deps.delivery,
            open_versioning,
            book,
            target,
        )

    async def run_publish(work: Callable[[], PublishResult]) -> str:
        try:
            result = await asyncio.to_thread(work)
        except PublishFailedError as error:
            raise JobError(f"公開に失敗しました：{error}") from error
        except (PublishError, NotReadyToPublishError) as error:  # 受け付けたあとに変わったとき
            raise JobError(str(error)) from error
        return publish_flow.result_summary(result)

    async def publish(book_id: str, job: Job) -> str:
        book = deps.book(book_id)
        target = PublishTarget(job.params["target"])
        return await run_publish(
            lambda: publish_flow.publish_book(deps.supervisor, deps.delivery, book, target)
        )

    async def rollback(book_id: str, job: Job) -> str:
        book = deps.book(book_id)
        target = PublishTarget(job.params["target"])
        release_id = str(job.params["release_id"])
        return await run_publish(
            lambda: publish_flow.roll_back_book(deps.delivery, book, target, release_id)
        )

    async def backup_repository(book_id: str, job: Job) -> str:
        book = deps.book(book_id)
        services = deps.services_by_id(book_id)
        slug = book.publish_slug
        try:
            data = await asyncio.to_thread(
                versioning.create_backup_repository,
                services,
                deps.backup_repositories,
                slug,
                job.params.get("if_match"),
            )
        except BackupRepositoryError as error:
            raise JobError(f"控えのリポジトリを作れませんでした：{error}") from error
        except VersioningError as error:
            raise JobError(f"控えの先を決められませんでした：{error}") from error
        return backup_summary(data)

    async def backup_push(book_id: str, job: Job) -> str:
        services = deps.services_by_id(book_id)
        try:
            data = await asyncio.to_thread(versioning.push_backup, services)
        except VersioningError as error:
            raise JobError(f"控えに送れませんでした：{error}") from error
        return backup_summary(data)

    async def ledger_triage(book_id: str, job: Job) -> str:
        services = deps.services_by_id(book_id)
        report, revisions_added = await asyncio.to_thread(ledger.triage_and_import, services)
        return triage_summary(report.summary(), revisions_added)

    async def check_import(book_id: str, job: Job) -> str:
        services = deps.services_by_id(book_id)
        added = await asyncio.to_thread(revisions.import_check_candidates, services)
        if not added:
            return "機械の検査で、新しく足す誤りはありませんでした"
        return f"機械の検査の誤りを、採用の修正項目として {len(added)} 件足しました"

    return {
        "intake_turn": intake_turn,
        "requirements_assessment": requirements_assessment,
        "requirements_update": requirements_update,
        "chat_turn": chat_turn,
        "llm_evaluation": llm_evaluation,
        "publish": publish,
        "rollback": rollback,
        "backup_repository": backup_repository,
        "backup_push": backup_push,
        "ledger_triage": ledger_triage,
        "check_import": check_import,
    }


def clear_stale_busy_marks(deps: JobDeps) -> None:
    """前のワーカーが落ちて、考えている途中の印（要件定義・チャット）だけが残っていれば消す。

    待っているか動いている仕事がある本の印は残す（ほかのワーカーが動かしている）。
    """
    for book in deps.catalog.books():
        services = deps.open_book(book.root)
        if any(job.active for job in services.jobs.jobs()):
            continue
        services.intake.busy_path.unlink(missing_ok=True)
        services.chat.busy_path.unlink(missing_ok=True)


def make_worker(deps: JobDeps, queue: JobQueue) -> Worker:
    return Worker(queue, services_of=deps.services_by_id, handlers=job_handlers(deps))
