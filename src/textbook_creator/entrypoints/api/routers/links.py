"""見に行ったリンクの記録（#168）：本ごとの一覧と、本をまたいだ一覧。

開くたびに、生ログの増えた分を記録（research/visits.jsonl）に足してから返す。足すのは生ログから
作り直せるものだけなので、読むだけの要求でも守り（protected）は付けない。
"""

from fastapi import APIRouter

from textbook_creator.application import link_visits
from textbook_creator.application.link_visits import LinksView
from textbook_creator.entrypoints.api.deps import Context

router = APIRouter()


@router.get("/books/{book_id}/links")
def get_book_links(ctx: Context, book_id: str) -> LinksView:
    """本 1 冊の、見に行ったリンク（URL か検索語ごと。新しく見に行った順）と、結果・役ごとの数。"""
    return link_visits.book_links_view(ctx.services(ctx.book_or_404(book_id)))


@router.get("/links")
def get_library_links(ctx: Context) -> LinksView:
    """すべての本をまたいだ一覧。URL ごとに、使った本を並べる。"""
    return link_visits.library_links_view(
        (book.id, ctx.services(book)) for book in ctx.catalog.books()
    )
