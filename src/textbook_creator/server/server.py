"""画面のサーバー：画面の配信、本の一覧と新しい本、Start・Stop、要件定義、設計書、仕上げの確認、
修正項目、実行を読む API。

127.0.0.1 だけで待ち受ける。利用枠を使う操作（Start、要件定義の対話、作る）と、
状態を変える操作は、すべて RequestGuard（送り元とトークン）で守る。
"""

import asyncio
import logging
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import Body, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from textbook_creator.adapters.storage.library import Library
from textbook_creator.adapters.storage.progress import progress_summary
from textbook_creator.application import books
from textbook_creator.application.app import PLAN_GRAPH
from textbook_creator.application.assets import asset_tasks
from textbook_creator.application.chat.turn import ChatError, ChatTurnRunner
from textbook_creator.application.ledger import triage_candidates
from textbook_creator.application.phases.requirements.spec import SPEC
from textbook_creator.application.revisions import (
    import_check_candidates,
    revision_pages,
    revision_summary,
)
from textbook_creator.application.services import BookServices
from textbook_creator.application.supervisor import Supervisor
from textbook_creator.common.files import read_json, write_json_atomic
from textbook_creator.domain.book import Book
from textbook_creator.domain.ledger import LedgerError, all_conflicts
from textbook_creator.domain.revisions import RevisionError
from textbook_creator.server.runs_api import STATIC_DIR, run_router
from textbook_creator.server.security import RequestGuard
from textbook_creator.workflow.runtime.reader import RunReader

logger = logging.getLogger(__name__)
TOKEN_PLACEHOLDER = "__TEXTBOOK_TOKEN__"


def create_app(
    library: Library,
    supervisor: Supervisor,
    guard: RequestGuard | None = None,
    poll_seconds: float = 1.0,
    supervise: bool = True,
    static_dir: Path = STATIC_DIR,
    *,
    open_book: Callable[[Path], BookServices],
) -> FastAPI:
    """画面のサーバー。

    open_book は、本のフォルダから保存の置き場と書き出しを組み立てる関数
    （entrypoints/bootstrap.py の open_book）。見回り（supervisor）は entrypoints/bootstrap.py の
    make_supervisor で組み立てる。server は entrypoints を import しないので、どちらも外から渡す。
    """
    guard = guard or RequestGuard(port=8765)
    intake_jobs: dict[str, asyncio.Task] = {}
    intake_errors: dict[str, str] = {}
    chat_jobs: dict[str, asyncio.Task] = {}
    chat_errors: dict[str, str] = {}

    def services(book: Book) -> BookServices:
        return open_book(book.root)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # 前にサーバーが落ちたとき、考えている途中の印が残っていれば消す
        # （要件定義とチャット欄の対話は、このサーバーの中でしか動かない）
        for book in library.books():
            services(book).intake.busy_path.unlink(missing_ok=True)
            services(book).chat.busy_path.unlink(missing_ok=True)
        task = asyncio.create_task(supervisor.run_forever()) if supervise else None
        yield
        if task is not None:
            task.cancel()

    app = FastAPI(title="Textbook Creator", docs_url="/api/docs", redoc_url=None, lifespan=lifespan)
    protected = [Depends(guard.check)]

    @app.middleware("http")
    async def only_local_hosts(request: Request, call_next):
        if not guard.check_host(request):
            return JSONResponse({"detail": "この名前では受け付けません"}, status_code=421)
        return await call_next(request)

    def book_or_404(book_id: str) -> Book:
        book = library.get(book_id)
        if book is None:
            raise HTTPException(404, f"本がありません：{book_id}")
        return book

    def reader_for(book_id: str) -> RunReader:
        return RunReader(book_or_404(book_id).paths.runs_dir)

    def summary(book: Book) -> dict[str, Any]:
        data: dict[str, Any] = {
            "book": book.to_json(),
            "intake": SPEC.to_json(),
            "writing": progress_summary(book.paths),
            "assets": asset_tasks(services(book)),
            "revisions": revision_summary(services(book)),
            "finish": services(book).finish.summary(),
        }
        try:
            data["status"] = supervisor.status(book).to_json()
        except Exception as error:  # 一覧は、壊れた本があっても出す
            data["error"] = str(error)
        return data

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "books_dir": str(library.books_dir)}

    @app.get("/api/token")
    def token() -> dict[str, str]:
        """画面の開発用サーバー（Vite）のときに使う。ほかのサイトからは、
        ブラウザの同一オリジンの決まりで、この答えを読めない。"""
        return {"token": guard.token}

    # ---- 本 -------------------------------------------------------------------

    @app.get("/api/books")
    def list_books() -> list[dict[str, Any]]:
        return [summary(book) for book in library.books()]

    @app.post("/api/books", dependencies=protected)
    def create_book(
        name: Annotated[str, Body()], simulate: Annotated[bool, Body()] = False
    ) -> dict[str, Any]:
        try:
            book = library.create(name, simulate)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        except FileExistsError as error:
            raise HTTPException(409, str(error)) from error
        return summary(book)

    @app.get("/api/books/{book_id}")
    def book_detail(book_id: str) -> dict[str, Any]:
        return summary(book_or_404(book_id))

    @app.post("/api/books/{book_id}/start", dependencies=protected)
    def start(book_id: str, fresh: Annotated[bool, Body(embed=True)] = False):
        return supervisor.start(book_or_404(book_id), fresh=fresh).to_json()

    @app.post("/api/books/{book_id}/restart", dependencies=protected)
    def restart(book_id: str):
        """道具を更新したあと、動いているループを新しいコードで続きから動かす。"""
        return supervisor.restart(book_or_404(book_id)).to_json()

    @app.post("/api/books/{book_id}/stop", dependencies=protected)
    def stop(book_id: str):
        return supervisor.stop(book_or_404(book_id)).to_json()

    @app.get("/books/{book_id}/site/{file_path:path}", include_in_schema=False)
    def book_site(book_id: str, file_path: str) -> FileResponse:
        """書き出した本（site/）を開く。本のフォルダの site/ の外は見せない。"""
        site_dir = book_or_404(book_id).paths.site_dir.resolve()
        target = (site_dir / (file_path or "index.html")).resolve()
        if target.is_dir():
            target = target / "index.html"
        if not target.is_relative_to(site_dir) or not target.is_file():
            raise HTTPException(404, "ありません")
        return FileResponse(target, headers={"Cache-Control": "no-store"})

    @app.get("/api/books/{book_id}/documents")
    def documents(book_id: str) -> list[dict[str, Any]]:
        return books.plan_documents(services(book_or_404(book_id)))

    # ---- 要件定義 -------------------------------------------------------------

    def intake_state(book: Book) -> dict[str, Any]:
        state = books.intake(services(book), book.simulate).start().to_json()
        job = intake_jobs.get(book.id)
        state["busy"] = bool(job and not job.done()) or state.get("busy", False)
        state["error"] = intake_errors.get(book.id)
        return state

    @app.get("/api/books/{book_id}/intake")
    def get_intake(book_id: str) -> dict[str, Any]:
        return intake_state(book_or_404(book_id))

    @app.post("/api/books/{book_id}/intake/answer", dependencies=protected)
    async def answer(book_id: str, payload: Annotated[dict[str, Any], Body()]):
        book = book_or_404(book_id)
        job = intake_jobs.get(book.id)
        if job and not job.done():
            raise HTTPException(409, "エージェントが考えている途中です")
        intake_errors.pop(book.id, None)

        async def run() -> None:
            try:
                await books.intake(services(book), book.simulate).answer(
                    payload.get("answers", {}), payload.get("text", "")
                )
            except Exception as error:
                logger.exception("要件定義のターンに失敗しました：%s", book.id)
                intake_errors[book.id] = str(error)

        intake_jobs[book.id] = asyncio.create_task(run())
        await asyncio.sleep(0)
        return intake_state(book)

    @app.put("/api/books/{book_id}/intake/draft", dependencies=protected)
    def edit_draft(book_id: str, draft: Annotated[dict[str, Any], Body()]):
        book = book_or_404(book_id)
        books.intake(services(book), book.simulate).edit_draft(draft)
        return intake_state(book)

    @app.post("/api/books/{book_id}/intake/commit", dependencies=protected)
    def commit(book_id: str):
        """要件書の版を確定して、計画の新しい実行を始める（ここで制御がグラフに移る）。"""
        book = book_or_404(book_id)
        try:
            version = books.intake(services(book), book.simulate).commit()
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        status = supervisor.start(book, fresh=True, graph=PLAN_GRAPH)
        return {"version": version, "status": status.to_json()}

    # ---- 仕上げの確認 -----------------------------------------------------------

    @app.get("/api/books/{book_id}/finish")
    def get_finish(book_id: str) -> dict[str, Any]:
        book = book_or_404(book_id)
        diff_path = book.paths.finish_dir / "changes.diff"
        return {
            **(services(book).finish.summary() or {"state": {}, "report": None}),
            "diff": diff_path.read_text(encoding="utf-8") if diff_path.exists() else "",
        }

    @app.post("/api/books/{book_id}/finish/complete", dependencies=protected)
    def complete_finish(book_id: str, note: Annotated[str, Body(embed=True)] = ""):
        """人が完成にする（ここから修正フェーズ）。"""
        book = book_or_404(book_id)
        try:
            services(book).finish.complete(note)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        return get_finish(book_id)

    @app.post("/api/books/{book_id}/finish/reopen", dependencies=protected)
    def reopen_finish(
        book_id: str,
        chapters: Annotated[list[str], Body()],
        reason: Annotated[str, Body()],
    ):
        """章を実行に戻す。戻した章を書き終えたら、もう一度仕上げる。"""
        book = book_or_404(book_id)
        try:
            services(book).finish.reopen_chapters(chapters, reason)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        return get_finish(book_id)

    # ---- 修正項目 ---------------------------------------------------------------

    def page_choices(book: Book) -> list[dict[str, str]]:
        return revision_pages(services(book))

    def revisions_state(book: Book) -> dict[str, Any]:
        store = services(book).revisions
        meta = read_json(book.paths.meta_path) or {}
        return {
            "items": [item.to_json() for item in store.items()],
            "counts": store.counts(),
            "pages": page_choices(book),
            "auto_revise": bool(meta.get("auto_revise", True)),
        }

    def revision_or_error(book: Book, operation) -> dict[str, Any]:
        try:
            operation()
        except KeyError as error:
            raise HTTPException(404, f"修正項目がありません：{error}") from error
        except RevisionError as error:
            raise HTTPException(400, str(error)) from error
        return revisions_state(book)

    @app.get("/api/books/{book_id}/revisions")
    def get_revisions(book_id: str) -> dict[str, Any]:
        return revisions_state(book_or_404(book_id))

    @app.post("/api/books/{book_id}/revisions", dependencies=protected)
    def add_revision(book_id: str, payload: Annotated[dict[str, Any], Body()]):
        """画面で人が足す修正項目（はじめから採用）。"""
        book = book_or_404(book_id)
        known = {page["id"] for page in page_choices(book)}
        pages = [str(page) for page in payload.get("pages") or []]
        unknown = [page for page in pages if page not in known]
        if unknown:
            raise HTTPException(400, "知らないページ：" + "、".join(unknown))
        return revision_or_error(
            book,
            lambda: services(book).revisions.add(
                "human",
                pages,
                str(payload.get("problem", "")),
                request=str(payload.get("request", "")),
                location=str(payload.get("location", "")),
            ),
        )

    @app.post("/api/books/{book_id}/revisions/{item_id}/status", dependencies=protected)
    def set_revision_status(book_id: str, item_id: str, payload: Annotated[dict[str, Any], Body()]):
        book = book_or_404(book_id)
        return revision_or_error(
            book,
            lambda: services(book).revisions.set_status(
                item_id, str(payload.get("status", "")), str(payload.get("note", ""))
            ),
        )

    @app.put("/api/books/{book_id}/revisions/{item_id}", dependencies=protected)
    def edit_revision(book_id: str, item_id: str, payload: Annotated[dict[str, Any], Body()]):
        book = book_or_404(book_id)
        known = {page["id"] for page in page_choices(book)}
        pages = payload.get("pages")
        if pages is not None and any(str(page) not in known for page in pages):
            raise HTTPException(400, "知らないページがあります")
        return revision_or_error(
            book,
            lambda: services(book).revisions.edit(
                item_id,
                pages=[str(page) for page in pages] if pages is not None else None,
                location=payload.get("location"),
                request=payload.get("request"),
            ),
        )

    @app.post("/api/books/{book_id}/revisions/auto", dependencies=protected)
    def set_auto_revise(book_id: str, enabled: Annotated[bool, Body(embed=True)]):
        """採用した修正項目を、見回りが自動で直すか（book.json の auto_revise）。"""
        book = book_or_404(book_id)
        meta = read_json(book.paths.meta_path) or {}
        write_json_atomic(book.paths.meta_path, {**meta, "auto_revise": enabled})
        return revisions_state(book)

    @app.post("/api/books/{book_id}/revisions/import-checks", dependencies=protected)
    def import_checks(book_id: str) -> dict[str, Any]:
        """機械の検査（原稿と参考文献だけで確かめられるもの）の誤りを、採用の修正項目として足す。"""
        book = book_or_404(book_id)
        added = import_check_candidates(services(book))
        return {"added": len(added), **revisions_state(book)}

    # ---- 右のチャット欄 -----------------------------------------------------------
    # 使い方の説明役。「修正」のページでは修正の聞き取り役も兼ね、
    # 修正項目の案を返す（design.md 15.3）

    def chat_runner(book: Book) -> ChatTurnRunner:
        return ChatTurnRunner(services(book), simulate=book.simulate)

    def chat_state(book: Book) -> dict[str, Any]:
        state = chat_runner(book).state()
        job = chat_jobs.get(book.id)
        state["busy"] = bool(job and not job.done()) or state["busy"]
        state["error"] = chat_errors.get(book.id)
        return state

    @app.get("/api/books/{book_id}/chat")
    def get_chat(book_id: str) -> dict[str, Any]:
        return chat_state(book_or_404(book_id))

    @app.post("/api/books/{book_id}/chat/message", dependencies=protected)
    async def chat_message(book_id: str, payload: Annotated[dict[str, Any], Body()]):
        """発言（または聞き返しへの答え）を送る。page は今開いている画面のページ。"""
        book = book_or_404(book_id)
        job = chat_jobs.get(book.id)
        if job and not job.done():
            raise HTTPException(409, "エージェントが考えている途中です")
        text = str(payload.get("text", "")).strip()
        answers = payload.get("answers") or {}
        if not text and not answers:
            raise HTTPException(400, "何か書いてください")
        chat_errors.pop(book.id, None)

        async def run() -> None:
            try:
                await chat_runner(book).send(text, answers, str(payload.get("page", "book")))
            except Exception as error:
                logger.exception("チャットのターンに失敗しました：%s", book.id)
                chat_errors[book.id] = str(error)

        chat_jobs[book.id] = asyncio.create_task(run())
        await asyncio.sleep(0)
        return chat_state(book)

    @app.post("/api/books/{book_id}/chat/proposals/{proposal_id}/accept", dependencies=protected)
    def accept_chat_proposal(book_id: str, proposal_id: str) -> dict[str, Any]:
        """修正項目の案を、採用の修正項目にする。"""
        book = book_or_404(book_id)
        try:
            chat_runner(book).accept(proposal_id)
        except (ChatError, RevisionError) as error:
            raise HTTPException(400, str(error)) from error
        return chat_state(book)

    # ---- 決めごと台帳 -------------------------------------------------------------
    # 台帳は全フェーズで 1 つ。仕上げと修正から来た候補を、人が承認・却下・書き換えする。

    def ledger_state(book: Book) -> dict[str, Any]:
        ledger = services(book).ledger
        decided = [entry for entry in ledger.all_entries() if entry.status == "decided"]

        def view(entry) -> dict[str, Any]:
            data = entry.model_dump()
            if entry.status == "candidate":
                # 矛盾する決定（画面で「取り消して承認する」を出すため）
                data["conflicts"] = [
                    {
                        "id": conflict.existing.id,
                        "subject": conflict.existing.subject,
                        "value": conflict.existing.value,
                        "reason": conflict.reason,
                    }
                    for conflict in all_conflicts(entry, decided)
                ]
            return data

        return {
            "entries": [view(entry) for entry in ledger.all_entries()],
            "counts": ledger.counts(),
        }

    def ledger_or_error(book: Book, operation) -> dict[str, Any]:
        try:
            operation()
        except KeyError as error:
            raise HTTPException(404, f"台帳の項目がありません：{error}") from error
        except LedgerError as error:
            raise HTTPException(400, str(error)) from error
        return ledger_state(book)

    @app.get("/api/books/{book_id}/ledger")
    def get_ledger(book_id: str) -> dict[str, Any]:
        return ledger_state(book_or_404(book_id))

    @app.post("/api/books/{book_id}/ledger/{entry_id}/approve", dependencies=protected)
    def approve_ledger_entry(book_id: str, entry_id: str, replace: bool = False) -> dict[str, Any]:
        """承認したら、本文がその決めごとに反していれば、直す修正項目（採用）を足す。

        replace なら、矛盾する決定を取り消して（却下にして）承認する。
        """
        book = book_or_404(book_id)

        def approve() -> None:
            services(book).ledger.approve(entry_id, replace=replace)
            import_check_candidates(services(book))

        return ledger_or_error(book, approve)

    @app.post("/api/books/{book_id}/ledger/approve-all", dependencies=protected)
    def approve_all_ledger_entries(book_id: str) -> dict[str, Any]:
        """残っている候補をまとめて承認する。決定と矛盾する候補は承認せずに残し、理由をメモする。"""
        book = book_or_404(book_id)
        ledger = services(book).ledger
        approved, held = 0, 0
        for entry in ledger.candidates():
            try:
                ledger.approve(entry.id)
                approved += 1
            except LedgerError as error:
                _, kept = ledger.find(entry.id)
                kept.note = str(error)
                ledger.update([kept])
                held += 1
        added = import_check_candidates(services(book))
        return {
            **ledger_state(book),
            "approved": approved,
            "held": held,
            "revisions_added": len(added),
        }

    @app.post("/api/books/{book_id}/ledger/triage", dependencies=protected)
    def triage_ledger(book_id: str) -> dict[str, Any]:
        """候補を振り分け直す（多数派に合うものは承認し、重複・正反対は却下する）。"""
        book = book_or_404(book_id)
        report = triage_candidates(services(book))
        added = import_check_candidates(services(book))
        return {**ledger_state(book), "summary": report.summary(), "revisions_added": len(added)}

    @app.post("/api/books/{book_id}/ledger/{entry_id}/reject", dependencies=protected)
    def reject_ledger_entry(book_id: str, entry_id: str) -> dict[str, Any]:
        book = book_or_404(book_id)
        return ledger_or_error(book, lambda: services(book).ledger.reject(entry_id))

    @app.put("/api/books/{book_id}/ledger/{entry_id}", dependencies=protected)
    def edit_ledger_entry(
        book_id: str, entry_id: str, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        book = book_or_404(book_id)
        avoid = payload.get("avoid")
        return ledger_or_error(
            book,
            lambda: services(book).ledger.edit(
                entry_id,
                subject=payload.get("subject"),
                value=payload.get("value"),
                avoid=[str(phrase) for phrase in avoid] if avoid is not None else None,
            ),
        )

    # ---- 実行を読む ---------------------------------------------------------------

    app.include_router(run_router(reader_for, poll_seconds), prefix="/api/books/{book_id}")

    # ---- 画面 -------------------------------------------------------------------

    index_path = static_dir / "index.html"

    def index() -> HTMLResponse:
        if not index_path.exists():
            return HTMLResponse("画面がビルドされていません（web で npm run build）")
        html = index_path.read_text(encoding="utf-8").replace(TOKEN_PLACEHOLDER, guard.token)
        return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    app.add_api_route("/", index, methods=["GET"], include_in_schema=False)
    app.add_api_route("/index.html", index, methods=["GET"], include_in_schema=False)
    if (static_dir / "assets").exists():
        app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

    return app
