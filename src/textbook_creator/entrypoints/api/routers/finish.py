"""仕上げ：報告と、仕上げエージェントが直した差分を読む。型は schemas/finish.py（#146）。

仕上げは人に返さないので、完成にする・章を実行に戻す操作はない（#41）。
"""

from fastapi import APIRouter

from textbook_creator.application.books import finish_view
from textbook_creator.entrypoints.api.deps import Context
from textbook_creator.entrypoints.api.schemas.finish import FinishView

router = APIRouter()


@router.get("/books/{book_id}/finish")
def get_finish(ctx: Context, book_id: str) -> FinishView:
    """仕上げの状態と報告（まだ仕上げていなければ state は空、report は null）。"""
    return FinishView.of(finish_view(ctx.services(ctx.book_or_404(book_id))))
