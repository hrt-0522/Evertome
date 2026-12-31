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

from evertome.common.files import now_iso
from evertome.generation.domain.ledger import (
    Conflict,
    LedgerCandidate,
    LedgerEntry,
    LedgerStatus,
    approve_entry,
    count_entries,
    decided_conflicts,
    edit_entry,
    find_entry,
    follow_plan,
    initial_entries,
    merge_candidates,
    number_new_entries,
    reject_entry,
    replace_changed,
    replace_decided,
)
from evertome.generation.domain.ports import (
    FinishRepository,
    LedgerRepository,
    ProgressRepository,
    RevisionRepository,
    StateLock,
)
from evertome.generation.domain.revisions import (
    Kind,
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
    release_held,
    release_stale_fixing,
    set_status_by_human,
    start_fixing,
    unjudged,
    wait_for_chapters,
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

    def behind(self, outline: dict[str, Any]) -> bool:
        """計画で決めた項目が、いまの設計より古いか。"""
        entries = self.all_entries()
        return bool(entries) and follow_plan(entries, initial_entries(outline)) != entries

    def follow(self, outline: dict[str, Any]) -> None:
        with self.lock.hold():
            self.save(follow_plan(self.all_entries(), initial_entries(outline)))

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

    def replace(
        self, entry_id: str, value: str, avoid: list[str] | None = None
    ) -> tuple[LedgerEntry, str, bool]:
        """人が決定の値を差し替える。返すのは（差し替えた項目、前の値、前の値を避ける言い方にしたか）。"""
        with self.lock.hold():
            entries = self.all_entries()
            old = find_entry(entries, entry_id).value
            entry, old_avoided = replace_decided(entries, entry_id, value, avoid)
            self.save(entries)
        return entry, old, old_avoided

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
        kind: Kind = "fix",
    ) -> RevisionItem:
        with self.lock.hold():
            items = self.items()
            item = new_item(
                items, source, pages, problem, request, location, quoted, kind, now=now_iso()
            )
            self.save([*items, item])
            return item

    def set_status(self, item_id: str, status: str, note: str = "") -> RevisionItem:
        """人の操作で状態を変える（採用・見送り・候補に戻す・やり直す）。"""
        with self.lock.hold():
            items = self.items()
            item = set_status_by_human(pick_item(items, item_id), status, note, now=now_iso())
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
            item = edit_item(pick_item(items, item_id), pages, location, request, now=now_iso())
            self.save(items)
            return item

    # ---- 直すループだけが使う ----

    def unjudged(self) -> list[RevisionItem]:
        """振り分け役がまだ見ていない候補（読者と仕上げから届いたもの）。古い順。"""
        return unjudged(self.items())

    def apply_judgment(
        self, item_id: str, decision: str, request: str, reason: str
    ) -> RevisionItem:
        with self.lock.hold():
            items = self.items()
            item = pick_item(items, item_id)
            if item.status != "candidate":
                return item  # 振り分けている間に、人が先に決めた
            apply_judgment(item, decision, request, reason, now=now_iso())
            self.save(items)
            return item

    def decline_stale_checks(self, current: set[tuple[tuple[str, ...], str]]) -> list[str]:
        """機械の検査でもう出てこない誤りの項目（まだ直していないもの）を見送りにする。"""
        with self.lock.hold():
            items = self.items()
            declined = decline_stale_checks(items, current, now=now_iso())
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
            released = release_stale_fixing(items, now=now_iso())
            if released:
                self.save(items)
            return released

    def wait_for_chapters(self, item_id: str) -> None:
        """章を設計・組立に戻した項目を、章が直るまで待たせる。"""
        with self.lock.hold():
            items = self.items()
            if wait_for_chapters(pick_item(items, item_id), now=now_iso()):
                self.save(items)

    def release_held(self, blocked: set[str]) -> list[str]:
        """章を待たせていた項目のうち、待つ章がなくなったものを採用に戻す。"""
        with self.lock.hold():
            items = self.items()
            released = release_held(items, blocked, now=now_iso())
            if released:
                self.save(items)
            return released

    def start_fixing(self, item_id: str, rewrite_attempt: int | None = None) -> RevisionItem:
        with self.lock.hold():
            items = self.items()
            item = start_fixing(pick_item(items, item_id), rewrite_attempt, now=now_iso())
            self.save(items)
            return item

    def finish(self, item_id: str, fixed: bool, note: str, max_attempts: int) -> RevisionItem:
        """試行の結果を付ける。直らず上限に達したら要確認、まだなら採用に戻して次の試行を待つ。"""
        with self.lock.hold():
            items = self.items()
            item = finish_attempt(
                pick_item(items, item_id), fixed, note, max_attempts, now=now_iso()
            )
            self.save(items)
            return item

    def counts(self) -> dict[str, int]:
        return count_items(self.items())


class Finishing:
    """仕上げの状態（finish/state.json）と報告（finish/report.json）。

    state の status：
    - （ファイルなし）：まだ仕上げていない
    - completed：仕上げのグラフが終わった。ここから修正のフェーズ（直すループの自動起動もここから）
    - pending：計画をやり直した。章がそろったらもう一度仕上げる。前の報告は次の仕上げまで残る
    - awaiting_human：前の作り（人が「完成にする」を押していたころ）の名残。仕上げ済みとして扱う

    仕上げは人に返さない。判断の要る指摘は、修正の項目の候補として並べるだけ（#41）。
    仕上げのあとは、実行と仕上げに戻らない。
    """

    FINISHED = ("completed", "awaiting_human")

    def __init__(
        self, repository: FinishRepository, progress: ProgressRepository, lock: StateLock
    ) -> None:
        self.repository = repository
        self.progress = progress
        self.lock = lock

    def state(self) -> dict[str, Any]:
        return self.repository.state()

    def completed(self) -> bool:
        return self.state().get("status") in self.FINISHED

    def require_recheck(self) -> None:
        """承認後の再執筆には再度仕上げが必要。前回の報告は仕上げ開始まで残す。"""
        with self.lock.hold():
            if self.completed():
                self.repository.save_state({"status": "pending"})

    def mark_completed(self) -> None:
        with self.lock.hold():
            self.repository.save_state({"status": "completed", "completed_at": now_iso()})

    def summary(self) -> dict[str, Any] | None:
        """画面に出す、仕上げの状態と報告（まだ仕上げていなければ None）。"""
        state = self.state()
        report = self.repository.report()
        if not state and report is None:
            return None
        return {"state": state, "report": report}
