"""テストが別のプロセスで動かす関数。

別のプロセスは、関数をモジュールの名前で import し直して動かす（macOS の spawn、
Python 3.14 からの Linux の forkserver）。テストのファイル（tests.… の名前）は子のプロセスから
import できないので、pythonpath に入っている tests/ の直下（このファイル）に置く。
"""

import time
from pathlib import Path

from textbook_creator.adapters.storage.lock import FileStateLock
from textbook_creator.common.files import write_json_atomic
from textbook_creator.domain.ledger import LedgerCandidate
from textbook_creator.entrypoints.bootstrap import open_book


def write_many(path: str, writer: int, rounds: int) -> None:
    """同じファイルに何度も書く。"""
    for number in range(rounds):
        write_json_atomic(Path(path), {"writer": writer, "number": number, "padding": "あ" * 2000})


def hold_for_a_while(lock_path: str, held, release_log: str) -> None:
    """ロックを取り、取ったと知らせ、少し持ってから放す。放す直前の時刻を残す。"""
    lock = FileStateLock.for_path(Path(lock_path))
    with lock.hold():
        held.set()
        time.sleep(0.5)
        Path(release_log).write_text(str(time.monotonic()))


def raise_inside(lock_path: str, raised) -> None:
    """ロックの中で例外を起こし、プロセスは生きたまま少し待つ（ロックだけが放されているはず）。"""
    lock = FileStateLock.for_path(Path(lock_path))
    try:
        with lock.hold():
            raise RuntimeError("中で落ちた")
    except RuntimeError:
        raised.set()
    time.sleep(2)


def screen_adds_revisions(root: str, adds: int) -> None:
    """画面のかわり：修正項目を足し続ける。"""
    revisions = open_book(Path(root)).revisions
    for number in range(adds):
        revisions.add("human", ["ch01"], f"画面で足した {number}")


def loop_edits_revision(root: str, rounds: int) -> None:
    """ループのかわり：同じ修正項目を書き直し続ける。"""
    revisions = open_book(Path(root)).revisions
    for round_number in range(rounds):
        revisions.edit("r0001", request=f"ループ {round_number}")


def loop_merges_candidates(root: str, adds: int) -> None:
    """ループのかわり：台帳に候補を入れ続ける。"""
    ledger = open_book(Path(root)).ledger
    for number in range(adds):
        candidate = LedgerCandidate(
            kind="用語", subject=f"用語{number}", value=f"値{number}", avoid=[], basis=""
        )
        ledger.merge("仕上げ", [candidate], status="candidate")


def screen_edits_candidate(root: str, rounds: int) -> None:
    """画面のかわり：同じ候補を直し続ける。"""
    ledger = open_book(Path(root)).ledger
    for round_number in range(rounds):
        ledger.edit("L001", value=f"直した {round_number}")
