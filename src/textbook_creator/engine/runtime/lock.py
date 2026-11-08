"""同時に動く実行を 1 つに限るためのロック。"""

import os
from pathlib import Path


class RunLockedError(RuntimeError):
    pass


class RunLock:
    def __init__(self, runs_dir: Path) -> None:
        self.path = runs_dir / "LOCK"

    def __enter__(self) -> "RunLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        holder = self.holder_pid()
        if holder is not None and holder != os.getpid() and process_alive(holder):
            raise RunLockedError(f"ほかの実行が動いています（プロセス {holder}）")
        self.path.write_text(str(os.getpid()))
        return self

    def __exit__(self, *exception_info: object) -> None:
        if self.holder_pid() == os.getpid():
            self.path.unlink(missing_ok=True)

    def holder_pid(self) -> int | None:
        try:
            return int(self.path.read_text().strip())
        except (FileNotFoundError, ValueError):
            return None


def process_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True
