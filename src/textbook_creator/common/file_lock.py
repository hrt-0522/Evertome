"""ファイルのロック。本 1 冊の状態のファイル（domain/ports.py の StateLock の実装）と、
配布の公開用リポジトリの写しで使う（基盤をまたぐので common に置く。標準ライブラリだけ）。

本のフォルダの .state.lock に fcntl.flock をかける（macOS と Linux）。
- プロセスのあいだ：flock の排他で待たせる（画面のサーバーとループ）
- 同じプロセスのスレッドのあいだ：threading.RLock で待たせる。flock は同じプロセスの中だと
  入れ子で取り直せないことがあるので、いちばん外で 1 回だけ取る
- 同じスレッドの入れ子：深さを数え、いちばん外を抜けたときに放す

同じ本には、同じプロセスの中で同じロックを使う（for_path）。open_book を呼ぶたびに別のロックを
作ると、同じスレッドの入れ子がプロセスの中で自分を待って止まるため。
"""

import fcntl
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO, ClassVar


class FileStateLock:
    _by_path: ClassVar[dict[str, "FileStateLock"]] = {}
    _registry_lock: ClassVar[threading.Lock] = threading.Lock()

    def __init__(self, path: Path) -> None:
        self.path = path
        self._thread_lock = threading.RLock()
        self._depth = 0
        self._handle: IO[str] | None = None

    @classmethod
    def for_path(cls, path: Path) -> "FileStateLock":
        key = str(path.resolve())
        with cls._registry_lock:
            if key not in cls._by_path:
                cls._by_path[key] = cls(path)
            return cls._by_path[key]

    @property
    def held(self) -> bool:
        """このプロセスの中で、今だれかが持っているか（テストと見張り用）。"""
        return self._depth > 0

    @contextmanager
    def hold(self) -> Iterator[None]:
        with self._thread_lock:
            if self._depth == 0:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                handle = self.path.open("a", encoding="utf-8")
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX)
                except BaseException:
                    handle.close()
                    raise
                self._handle = handle
            self._depth += 1
            try:
                yield
            finally:
                self._depth -= 1
                if self._depth == 0 and self._handle is not None:
                    fcntl.flock(self._handle, fcntl.LOCK_UN)
                    self._handle.close()
                    self._handle = None
