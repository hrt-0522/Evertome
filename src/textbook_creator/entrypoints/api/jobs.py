"""要件定義とチャット欄のターンを、要求を待たせずに裏で動かす表。

サーバーのプロセスの中だけの状態（考え中のタスクと、最後の失敗）なので、ファイルには残さない。
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)


class TurnJobs:
    def __init__(self, failure_message: str) -> None:
        self.failure_message = failure_message  # 失敗したときにログに書く文（%s に本の ID）
        self.tasks: dict[str, asyncio.Task] = {}
        self.errors: dict[str, str] = {}

    def busy(self, book_id: str) -> bool:
        """その本のターンが、まだ考えている途中か。"""
        job = self.tasks.get(book_id)
        return bool(job and not job.done())

    def error(self, book_id: str) -> str | None:
        return self.errors.get(book_id)

    async def start(self, book_id: str, turn: Callable[[], Awaitable[None]]) -> None:
        """前の失敗を消して、ターンを裏で始める。失敗したら、理由を覚えておく。"""
        self.errors.pop(book_id, None)

        async def run() -> None:
            try:
                await turn()
            except Exception as error:
                logger.exception(self.failure_message, book_id)
                self.errors[book_id] = str(error)

        self.tasks[book_id] = asyncio.create_task(run())
        await asyncio.sleep(0)
