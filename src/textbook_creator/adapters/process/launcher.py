"""ループのプロセスを起こし、生きているかを見る（domain/ports.py の LoopLauncher）。

ループは同じ Python で `python -m textbook_creator loop` として、
別のセッション（start_new_session）で起こす。画面のサーバーが落ちても動き続ける。
出力は <本>/runs/loop.log に足していく。
"""

import logging
import subprocess
import sys
from pathlib import Path

from textbook_creator.common.files import now_iso
from textbook_creator.domain.book import Book
from textbook_creator.workflow.runtime.lock import process_alive

logger = logging.getLogger(__name__)

PACKAGE_DIR = Path(__file__).resolve().parents[2]  # textbook_creator のパッケージ
CAFFEINATE = Path("/usr/bin/caffeinate")  # macOS：動いているあいだ、スリープさせない


def newest_code_time() -> float:
    """ループが読み込むコードとテーマの、いちばん新しい更新時刻（画面の static は除く）。"""
    newest = 0.0
    for path in PACKAGE_DIR.rglob("*"):
        if "__pycache__" in path.parts or "static" in path.parts or not path.is_file():
            continue
        newest = max(newest, path.stat().st_mtime)
    return newest


def loop_command(book: Book, subcommand: str, graph: str) -> list[str]:
    """ループのプロセスを起こすコマンド（同じ Python で textbook_creator を動かす）。

    macOS では caffeinate を前に付け、ループが動いているあいだ Mac を眠らせない
    （電源につながっていれば -s でシステムのスリープも防ぐ）。
    """
    command = [sys.executable, "-m", "textbook_creator", "loop", "--book", str(book.root)]
    command += [subcommand, "--graph", graph]
    if CAFFEINATE.exists():
        command = [str(CAFFEINATE), "-is", *command]
    if book.simulate:
        command.append("--simulate")
    return command


class ProcessLauncher:
    """subprocess でループを起こす。起こしたプロセスは本ごとに覚えておく。"""

    def __init__(self) -> None:
        self.processes: dict[str, subprocess.Popen] = {}

    def spawn(self, book: Book, subcommand: str, graph: str) -> int:
        runs_dir = book.paths.runs_dir
        runs_dir.mkdir(parents=True, exist_ok=True)
        log = (runs_dir / "loop.log").open("a", encoding="utf-8")
        log.write(f"\n===== {now_iso()} {subcommand} {graph} =====\n")
        log.flush()
        process = subprocess.Popen(
            loop_command(book, subcommand, graph),
            cwd=book.root,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        self.processes[book.id] = process
        logger.info("%s：%s を起こしました（プロセス %s）", book.id, subcommand, process.pid)
        return process.pid

    def child_pid(self, book: Book) -> int | None:
        process = self.processes.get(book.id)
        if process is None:
            return None
        if process.poll() is not None:  # 終わった（poll で後始末もする）
            del self.processes[book.id]
            return None
        return process.pid

    def alive(self, pid: int) -> bool:
        return process_alive(pid)

    def newest_code_time(self) -> float:
        return newest_code_time()
