"""台帳・修正項目・仕上げの状態の操作。domain の規則と、保存の約束（domain/ports.py）をつなぐ。

どれも「読む → domain の規則で変える → 書く」だけにする。規則そのものは domain/ledger.py・
domain/revisions.py・domain/book.py にある。読み書きの実装は adapters/storage/ が持ち、
entrypoints/bootstrap.py の open_book が差し込む。

書き込むメソッドは、読むところから書くところまでを本ごとのロック（StateLock）で囲む。
画面のサーバーとループが同じファイルを同時に書き換えても、更新が消えないようにするため。
読んで判断してから書く手順（振り分けなど）は、locked() で手順全体を囲む（ロックは入れ子にできる）。
"""

from contextlib import AbstractContextManager
from typing import Any

from textbook_creator.common.files import now_iso
from textbook_creator.domain.book import reopen_chapters
from textbook_creator.domain.ledger import (
    Conflict,
    LedgerCandidate,
    LedgerEntry,
    LedgerStatus,
    approve_entry,
    count_entries,
    decided_conflicts,
    edit_entry,
    find_entry,
    merge_candidates,
    number_new_entries,
    reject_entry,
    replace_changed,
)
from textbook_creator.domain.ports import (
    FinishRepository,
    LedgerRepository,
    ProgressRepository,
    RevisionRepository,
    StateLock,
)
from textbook_creator.domain.revisions import (
    RevisionItem,
    Source,
    apply_judgment,
    count_items,
    decline_stale_checks,
    edit_item,
    finish_attempt,
    new_item,
    next_accepted,
    pick_item,
    release_stale_fixing,
    set_status_by_human,
    start_fixing,
    unjudged,
)


class Ledger:
    """決めごと台帳（write/ledger.json）。"""

    def __init__(self, repository: LedgerRepository, lock: StateLock) -> None:
        self.repository = repository
        self.lock = lock

    def locked(self) -> AbstractContextManager[None]:
        """読んで判断してから書く手順全体を、ほかの書き手から守る。"""
        return self.lock.hold()

    def all_entries(self) -> list[LedgerEntry]:
        """決定・候補・却下のすべて。"""
        return self.repository.load()

    def entries(self) -> list[LedgerEntry]:
        """決定した項目だけ（機械の検査と役が守るもの）。"""
        return [entry for entry in self.all_entries() if entry.status == "decided"]

    def candidates(self) -> list[LedgerEntry]:
        return [entry for entry in self.all_entries() if entry.status == "candidate"]

    def save(self, entries: list[LedgerEntry]) -> None:
        with self.lock.hold():
            number_new_entries(entries)
            self.repository.save(entries)

    def merge(
        self,
        decided_in: str,
        candidates: list[LedgerCandidate],
        status: LedgerStatus = "decided",
    ) -> tuple[list[LedgerEntry], list[Conflict]]:
        """候補を入れる。決定した項目と矛盾したものは返し、conflicts.md に残す。"""
        with self.lock.hold():
            entries = self.all_entries()
            added, conflicts = merge_candidates(entries, decided_in, candidates, status)
            self.save(entries)
            if conflicts:
                self.repository.record_conflicts(decided_in, conflicts)
        return added, conflicts

    def find(self, entry_id: str) -> tuple[list[LedgerEntry], LedgerEntry]:
        entries = self.all_entries()
        return entries, find_entry(entries, entry_id)

    def conflicts(self, entry_id: str) -> list[Conflict]:
        """候補と矛盾する決定。"""
        entries, entry = self.find(entry_id)
        return decided_conflicts(entries, entry)

    def approve(self, entry_id: str, replace: bool = False) -> LedgerEntry:
        with self.lock.hold():
            entries = self.all_entries()
            entry = approve_entry(entries, entry_id, replace)
            self.save(entries)
        return entry

    def reject(self, entry_id: str, note: str = "") -> LedgerEntry:
        with self.lock.hold():
            entries = self.all_entries()
            entry = reject_entry(entries, entry_id, note)
            self.save(entries)
        return entry

    def update(self, changed: list[LedgerEntry]) -> None:
        """自動の振り分けが変えた項目（状態とメモ）を書き戻す。"""
        with self.lock.hold():
            self.save(replace_changed(self.all_entries(), changed))

    def edit(
        self,
        entry_id: str,
        subject: str | None = None,
        value: str | None = None,
        avoid: list[str] | None = None,
    ) -> LedgerEntry:
        with self.lock.hold():
            entries = self.all_entries()
            entry = edit_entry(entries, entry_id, subject, value, avoid)
            self.save(entries)
        return entry

    def counts(self) -> dict[str, int]:
        return count_entries(self.all_entries())

    def record_conflicts(self, decided_in: str, conflicts: list[Conflict]) -> None:
        with self.lock.hold():
            self.repository.record_conflicts(decided_in, conflicts)


class Revisions:
    """修正項目（revise/items.json）。"""

    def __init__(self, repository: RevisionRepository, lock: StateLock) -> None:
        self.repository = repository
        self.lock = lock

    def locked(self) -> AbstractContextManager[None]:
        """読んで判断してから書く手順全体を、ほかの書き手から守る。"""
        return self.lock.hold()

    def items(self) -> list[RevisionItem]:
        return self.repository.load()

    def save(self, items: list[RevisionItem]) -> None:
        with self.lock.hold():
            self.repository.save(items)

    def find(self, item_id: str) -> RevisionItem:
        return pick_item(self.items(), item_id)

    def add(
        self,
        source: Source,
        pages: list[str],
        problem: str,
        request: str = "",
        location: str = "",
        quoted: bool = False,
    ) -> RevisionItem:
        with self.lock.hold():
            items = self.items()
            item = new_item(items, source, pages, problem, request, location, quoted)
            self.save([*items, item])
            return item

    def set_status(self, item_id: str, status: str, note: str = "") -> RevisionItem:
        """人の操作で状態を変える（採用・見送り・候補に戻す・やり直す）。"""
        with self.lock.hold():
            items = self.items()
            item = set_status_by_human(pick_item(items, item_id), status, note)
            self.save(items)
            return item

    def edit(
        self,
        item_id: str,
        pages: list[str] | None = None,
        location: str | None = None,
        request: str | None = None,
    ) -> RevisionItem:
        """中身を書き直す。読者の書いた問題（problem）は書き換えず、頼み方（request）で直す。"""
        with self.lock.hold():
            items = self.items()
            item = edit_item(pick_item(items, item_id), pages, location, request)
            self.save(items)
            return item

    # ---- 直すループだけが使う ----

    def unjudged(self) -> list[RevisionItem]:
        """振り分け役がまだ見ていない候補（読者と仕上げから届いたもの）。古い順。"""
        return unjudged(self.items())

    def apply_judgment(
        self, item_id: str, decision: str, request: str, ask: str, reason: str
    ) -> RevisionItem:
        with self.lock.hold():
            items = self.items()
            item = pick_item(items, item_id)
            if item.status != "candidate":
                return item  # 振り分けている間に、人が先に決めた
            apply_judgment(item, decision, request, ask, reason)
            self.save(items)
            return item

    def decline_stale_checks(self, current: set[tuple[tuple[str, ...], str]]) -> list[str]:
        """機械の検査でもう出てこない誤りの項目（まだ直していないもの）を見送りにする。"""
        with self.lock.hold():
            items = self.items()
            declined = decline_stale_checks(items, current)
            if declined:
                self.save(items)
            return declined

    def next_accepted(self) -> RevisionItem | None:
        """次に直す項目（採用した項目のうち、いちばん古いもの）。"""
        return next_accepted(self.items())

    def release_stale_fixing(self) -> list[str]:
        """前の実行が途中で終わり「直し中」のまま残った項目を、採用に戻す。"""
        with self.lock.hold():
            items = self.items()
            released = release_stale_fixing(items)
            if released:
                self.save(items)
            return released

    def start_fixing(self, item_id: str) -> RevisionItem:
        with self.lock.hold():
            items = self.items()
            item = start_fixing(pick_item(items, item_id))
            self.save(items)
            return item

    def finish(self, item_id: str, fixed: bool, note: str, max_attempts: int) -> RevisionItem:
        """試行の結果を付ける。直らず上限に達したら要確認、まだなら採用に戻して次の試行を待つ。"""
        with self.lock.hold():
            items = self.items()
            item = finish_attempt(pick_item(items, item_id), fixed, note, max_attempts)
            self.save(items)
            return item

    def counts(self) -> dict[str, int]:
        return count_items(self.items())


class Finishing:
    """仕上げの人の確認の状態（finish/state.json）と報告（finish/report.json）。

    state の status：
    - （ファイルなし）：まだ仕上げていない
    - awaiting_human：仕上げのグラフが終わり、人の確認を待っている
    - completed：人が完成にした（ここから修正フェーズ。直すループの自動起動もここから）

    章を実行に戻すと、state を消し、その章を実行フェーズの「これから」に戻す。
    実行が全章を書き終えたら、もう一度仕上げる。
    """

    def __init__(
        self, repository: FinishRepository, progress: ProgressRepository, lock: StateLock
    ) -> None:
        self.repository = repository
        self.progress = progress
        self.lock = lock

    def state(self) -> dict[str, Any]:
        return self.repository.state()

    def completed(self) -> bool:
        return self.state().get("status") == "completed"

    def mark_awaiting(self) -> None:
        with self.lock.hold():
            self.repository.save_state({"status": "awaiting_human", "updated_at": now_iso()})

    def complete(self, note: str = "") -> dict[str, Any]:
        with self.lock.hold():
            if self.state().get("status") != "awaiting_human":
                raise ValueError("仕上げの報告がまだない（先に仕上げを動かす）")
            state = {"status": "completed", "completed_at": now_iso(), "note": note.strip()}
            self.repository.save_state(state)
        return state

    def reopen_chapters(self, chapter_ids: list[str], reason: str) -> list[str]:
        """章を実行に戻す。戻した章は次の実行で書き直され、全章がそろったらもう一度仕上げる。"""
        with self.lock.hold():
            progress = self.progress.progress()
            if progress is None:
                raise ValueError("実行フェーズの進み具合がない")
            reopen_chapters(progress, chapter_ids, reason)
            self.progress.save_progress(progress)
            self.repository.clear_state()
        return chapter_ids

    def summary(self) -> dict[str, Any] | None:
        """画面に出す、仕上げの状態と報告（まだ仕上げていなければ None）。"""
        state = self.state()
        report = self.repository.report()
        if not state and report is None:
            return None
        return {"state": state, "report": report}
