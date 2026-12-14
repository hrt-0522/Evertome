"""本の ID（books/ の下のフォルダ名）を英語の識別子に移す（#207）。

#207 より前の本は、フォルダ名を題から作っていた（例：LLM_入門）。それを英語の名前に移す。
- 動いている本は移さない（Supervisor.change_id が断る）
- 本ごとの git・控えのリポジトリ・公開用の名前は変えない。公開用の名前がまだない本は、
  新しい ID を公開用の名前にもする（新しい本と同じく、最初は ID と同じ）
- 前の ID は book.json に残り、画面の古い URL でも開ける
"""

from evertome.generation.application.publishing import check_slug_free
from evertome.generation.application.supervisor import Supervisor
from evertome.generation.domain.book import Book, check_book_id
from evertome.generation.domain.ports import BookCatalog


def change_book_id(catalog: BookCatalog, supervisor: Supervisor, book: Book, new_id: str) -> Book:
    """本の ID を new_id に移す。規則に合わなければ ValueError、ほかの本と重なれば
    FileExistsError か SlugTakenError、動いていれば BookBusyError（どれも何も変えずに断る）。"""
    new_id = check_book_id(new_id)
    if not book.publish_slug:
        check_slug_free(catalog, new_id, book.id)
    moved = supervisor.change_id(book, new_id)
    if not moved.publish_slug:
        moved = catalog.set_publish_slug(moved, new_id)
    return moved
