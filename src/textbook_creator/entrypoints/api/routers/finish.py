"""仕上げ：報告と、仕上げエージェントが直した差分を読む。

仕上げは人に返さないので、完成にする・章を実行に戻す操作はない（#41）。
"""

from typing import Any

from fastapi import APIRouter

from textbook_creator.application.books import finish_view
from textbook_creator.entrypoints.api.deps import Context

router = APIRouter()


@router.get("/api/books/{book_id}/finish")
def get_finish(ctx: Context, book_id: str) -> dict[str, Any]:
    return finish_view(ctx.services(ctx.book_or_404(book_id)))
