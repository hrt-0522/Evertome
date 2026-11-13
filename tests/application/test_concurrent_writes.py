"""画面のサーバーとループが、同じ本の状態のファイルを同時に書き換えても、更新が消えない。

前は「読む → 変える → 書く」のあいだに別のプロセスが割り込み、片方の更新が消えていた
（一時ファイルの名前が固定だったので、ファイルそのものが壊れることもあった）。
ここでは本物のファイルと本物のロックで、2 つのプロセスを同時に動かして確かめる。
"""

import multiprocessing
from dataclasses import replace
from pathlib import Path

from textbook_creator.application import revisions as revisions_module
from textbook_creator.application.ledger import triage_candidates
from textbook_creator.application.records import Ledger, Revisions
from textbook_creator.application.revisions import import_check_candidates
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.ledger import LedgerCandidate
from textbook_creator.entrypoints.bootstrap import open_book

ADDS = 60
LOOP_ROUNDS = 400


def candidate(subject: str, value: str, avoid: list[str] | None = None) -> LedgerCandidate:
    return LedgerCandidate(kind="用語", subject=subject, value=value, avoid=avoid or [], basis="")


def run_together(*processes: multiprocessing.Process) -> None:
    for process in processes:
        process.start()
    for process in processes:
        process.join(timeout=120)
        assert process.exitcode == 0


# ---- 修正項目：画面が足すあいだに、ループが同じファイルを書き直す ----


def screen_adds_revisions(root: str) -> None:
    revisions = open_book(Path(root)).revisions
    for number in range(ADDS):
        revisions.add("human", ["ch01"], f"画面で足した {number}")


def loop_edits_revision(root: str) -> None:
    revisions = open_book(Path(root)).revisions
    for round_number in range(LOOP_ROUNDS):
        revisions.edit("r0001", request=f"ループ {round_number}")


def test_revisions_added_on_screen_survive_the_loop_writing(tmp_path):
    open_book(tmp_path).revisions.add("human", ["ch01"], "はじめの項目")
    run_together(
        multiprocessing.Process(target=screen_adds_revisions, args=(str(tmp_path),)),
        multiprocessing.Process(target=loop_edits_revision, args=(str(tmp_path),)),
    )
    items = open_book(tmp_path).revisions.items()
    assert len(items) == 1 + ADDS  # 足したものが 1 つも消えていない
    assert len({item.id for item in items}) == len(items)  # 番号もぶつかっていない
    assert items[0].request == f"ループ {LOOP_ROUNDS - 1}"


# ---- 台帳：ループが候補を入れるあいだに、画面が候補を直す ----


def loop_merges_candidates(root: str) -> None:
    ledger = open_book(Path(root)).ledger
    for number in range(ADDS):
        ledger.merge("仕上げ", [candidate(f"用語{number}", f"値{number}")], status="candidate")


def screen_edits_candidate(root: str) -> None:
    ledger = open_book(Path(root)).ledger
    for round_number in range(LOOP_ROUNDS):
        ledger.edit("L001", value=f"直した {round_number}")


def test_ledger_candidates_merged_by_the_loop_survive_screen_edits(tmp_path):
    open_book(tmp_path).ledger.merge(
        "仕上げ", [candidate("はじめの用語", "値")], status="candidate"
    )
    run_together(
        multiprocessing.Process(target=loop_merges_candidates, args=(str(tmp_path),)),
        multiprocessing.Process(target=screen_edits_candidate, args=(str(tmp_path),)),
    )
    entries = open_book(tmp_path).ledger.all_entries()
    assert len(entries) == 1 + ADDS
    assert len({entry.id for entry in entries}) == len(entries)
    assert entries[0].value == f"直した {LOOP_ROUNDS - 1}"


# ---- 読んで判断してから書く手順は、手順全体をロックの中で ----


class ReadsRecordingRepository:
    """本物の保存の口に、読んだときにロックの中だったかを残す。"""

    def __init__(self, inner, lock) -> None:
        self.inner = inner
        self.lock = lock
        self.loads_inside_lock: list[bool] = []

    def load(self):
        self.loads_inside_lock.append(self.lock.held)
        return self.inner.load()

    def save(self, records) -> None:
        self.inner.save(records)

    def record_conflicts(self, decided_in, conflicts) -> None:
        self.inner.record_conflicts(decided_in, conflicts)


def book_with_text(root: Path, text: str) -> BookPaths:
    paths = BookPaths(root)
    draft = paths.manuscript_dir / "ch01" / "draft.html"
    draft.parent.mkdir(parents=True)
    draft.write_text(f"<html><body><p>{text}</p></body></html>", encoding="utf-8")
    paths.figures_dir.mkdir(parents=True, exist_ok=True)
    return paths


def test_triage_reads_and_writes_the_ledger_inside_one_lock(tmp_path):
    paths = book_with_text(tmp_path, "ツールを呼ぶ。ツールの結果。道具。")
    services = open_book(paths.root)
    services.ledger.merge("仕上げ", [candidate("tool", "ツール", ["道具"])], status="candidate")
    recording = ReadsRecordingRepository(services.ledger.repository, services.ledger.lock)
    services = replace(services, ledger=Ledger(recording, services.ledger.lock))
    triage_candidates(services)
    assert recording.loads_inside_lock and all(recording.loads_inside_lock)
    assert services.ledger.all_entries()[0].status == "decided"  # 多数派なので承認された


def test_importing_check_findings_reads_and_adds_inside_one_lock(tmp_path, monkeypatch):
    services = open_book(tmp_path)
    lock = services.revisions.lock
    recording = ReadsRecordingRepository(services.revisions.repository, lock)
    services = replace(services, revisions=Revisions(recording, lock))
    checked_inside_lock = []

    def fake_check_candidates(given):
        checked_inside_lock.append(lock.held)
        return [(["ch01"], "出典の番号がない", "番号を付ける")]

    monkeypatch.setattr(revisions_module, "check_candidates", fake_check_candidates)
    first = import_check_candidates(services)
    second = import_check_candidates(services)
    assert [item.problem for item in first] == ["出典の番号がない"] and second == []
    assert checked_inside_lock == [False, False]  # 時間のかかる検査はロックの外
    assert recording.loads_inside_lock and all(recording.loads_inside_lock)
