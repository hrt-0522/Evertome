"""一覧を ?cursor=&limit= で区切る（docs/design/api.md 2 節）。

cursor は、前のページの最後の項目の鍵を 16 進にしたもの。入口は中身を読まずにそのまま返す。
形（CURSOR_PATTERN）に合う値なら、どれも「その鍵より後ろ」として読めるので、cursor で断ることはない
（形に合わない値は 422）。
"""

from collections.abc import Callable, Sequence
from typing import Annotated

from fastapi import Query

DEFAULT_LIMIT = 50
MAX_LIMIT = 200

CURSOR_PATTERN = r"^([0-9a-f]{2})*$"

Cursor = Annotated[
    str | None,
    Query(description="前のページの next_cursor", pattern=CURSOR_PATTERN, max_length=1024),
]
Limit = Annotated[int, Query(ge=1, le=MAX_LIMIT, description="1 ページの数")]


def encode_cursor(key: str) -> str:
    return key.encode().hex()


def decode_cursor(cursor: str) -> str:
    return bytes.fromhex(cursor).decode(errors="replace")


def paginate[T](
    items: Sequence[T],
    key: Callable[[T], str],
    cursor: str | None,
    limit: int,
    descending: bool = False,
) -> tuple[list[T], str | None]:
    """cursor の次から limit 個と、続きがあれば次の cursor。

    items は key の順（descending なら逆順）に並んでいること。cursor の項目が消えていても、
    その鍵より後ろから続ける（ページの間に本が消えても、飛ばしも重なりもしない）。
    """
    start = 0
    if cursor is not None:
        after = decode_cursor(cursor)
        start = next(
            (
                index
                for index, item in enumerate(items)
                if (key(item) < after if descending else key(item) > after)
            ),
            len(items),
        )
    page = list(items[start : start + limit])
    has_more = start + limit < len(items)
    return page, encode_cursor(key(page[-1])) if has_more and page else None


def id_key(item_id: str) -> str:
    """番号の付いた ID（r0001・L001 など）を、番号の順に並ぶ鍵にする
    （桁が増えても r9999 → r10000 の順になるよう、前を 0 で埋める）。"""
    return item_id.rjust(32, "0")
