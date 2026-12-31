"""台帳・修正項目・仕上げの状態の操作（application/records.py）が、書くときに必ずロックの中にいること。

偽のロックと、ロックの外で書いたら落ちる偽の保存の口で確かめる。書き込むメソッドを足したのに
ここで試し忘れると、最後の「メソッドの一覧」のテストが落ちる。
"""

import ast
import inspect
from contextlib import contextmanager
from pathlib import Path

import pytest

from evertome.generation.application.records import Finishing, Ledger, Revisions
from evertome.generation.domain.book import ChapterProgress, Progress
from evertome.generation.domain.ledger import LedgerCandidate, LedgerEntry
from evertome.generation.domain.revisions import HELD_NOTE


class RecordingLock:
    def __init__(self) -> None:
        self.depth = 0
        self.holds = 0

    @contextmanager
    def hold(self):
        self.depth += 1
        self.holds += 1
        try:
            yield
        finally:
            self.depth -= 1


class LockedOnlyRepository:
    """書くのはロックの中だけ。読むたびに、そのときロックの中だったかを残す。"""

    def __init__(self, lock: RecordingLock, records=None) -> None:
        self.lock = lock
        self.records = list(records or [])
        self.saves = 0
        self.loads_inside_lock: list[bool] = []

    def load(self):
        self.loads_inside_lock.append(self.lock.depth > 0)
        return [record.model_copy(deep=True) for record in self.records]

    def save(self, records) -> None:
        assert self.lock.depth > 0, "ロックの外で書いた"
        self.records = [record.model_copy(deep=True) for record in records]
        self.saves += 1

    def record_conflicts(self, decided_in, conflicts) -> None:
        assert self.lock.depth > 0, "ロックの外で書いた"


def candidate(subject: str, value: str, avoid: list[str] | None = None) -> LedgerCandidate:
    return LedgerCandidate(kind="用語", subject=subject, value=value, avoid=avoid or [], basis="章")


@pytest.fixture
def lock() -> RecordingLock:
    return RecordingLock()


# ---- 台帳 ----


LEDGER_WRITES = {
    "save",
    "follow",
    "merge",
    "approve",
    "reject",
    "update",
    "edit",
    "replace",
    "record_conflicts",
}


def test_every_ledger_write_happens_inside_the_lock(lock):
    repository = LockedOnlyRepository(lock)
    ledger = Ledger(repository, lock)
    ledger.save(
        [LedgerEntry(**candidate("用語「メモリ」", "メモリ").model_dump(), decided_in="計画")]
    )
    ledger.merge(
        "ch01",
        [candidate("用語「ツール」", "ツール"), candidate("用語「エージェント」", "エージェント")],
        status="candidate",
    )
    ledger.approve("L002")
    ledger.edit("L003", value="AI エージェント")  # 直せるのは候補のうちだけ
    ledger.reject("L003", note="いらない")
    entries = ledger.all_entries()
    entries[0].note = "振り分けのメモ"
    ledger.update([entries[0]])
    ledger.record_conflicts("ch02", [])
    ledger.replace("L001", "外部記憶")  # 決定の値を人が差し替える（#58）
    ledger.follow({"conventions": ["です・ます で書く"]})
    assert repository.saves == 8
    assert lock.depth == 0
    statuses = [entry.status for entry in repository.records]
    assert statuses == ["decided", "decided", "rejected", "decided"]
    assert repository.records[2].value == "AI エージェント"
    assert (repository.records[0].value, repository.records[0].avoid) == ("外部記憶", ["メモリ"])


def test_merge_with_conflicts_records_them_inside_the_lock(lock):
    repository = LockedOnlyRepository(lock)
    ledger = Ledger(repository, lock)
    ledger.merge("計画", [candidate("用語「メモリ」", "メモリ", avoid=["記憶"])])
    added, conflicts = ledger.merge("ch01", [candidate("用語「メモリ」", "記憶", avoid=["メモリ"])])
    assert added == [] and len(conflicts) == 1


def test_ledger_locked_covers_a_whole_procedure(lock):
    repository = LockedOnlyRepository(lock)
    ledger = Ledger(repository, lock)
    with ledger.locked():
        assert lock.depth == 1
        ledger.merge("計画", [candidate("用語「メモリ」", "メモリ")])  # 入れ子
        assert lock.depth == 1
    assert lock.depth == 0 and all(repository.loads_inside_lock)


# ---- 修正項目 ----


REVISION_WRITES = {
    "save",
    "add",
    "set_status",
    "edit",
    "apply_judgment",
    "decline_stale_checks",
    "wait_for_chapters",
    "release_held",
    "release_stale_fixing",
    "start_fixing",
    "finish",
}


def test_every_revision_write_happens_inside_the_lock(lock):
    repository = LockedOnlyRepository(lock)
    revisions = Revisions(repository, lock)
    first = revisions.add("feedback", ["ch01"], "読みにくい")
    second = revisions.add("check", ["ch01"], "出典の番号がない")
    third = revisions.add("human", ["ch02"], "図を足す")
    revisions.apply_judgment(first.id, "fix", "言い換える", "直せる")
    revisions.edit(third.id, request="図を 1 枚足す")
    revisions.set_status(third.id, "declined", "今回は見送る")
    revisions.decline_stale_checks(set())  # second はもう出てこない
    revisions.start_fixing(first.id)
    revisions.release_stale_fixing()
    revisions.start_fixing(first.id)
    revisions.finish(first.id, fixed=False, note=HELD_NOTE, max_attempts=1)
    revisions.wait_for_chapters(first.id)
    revisions.release_held(set())  # 待っていた章が直った
    revisions.finish(first.id, fixed=True, note="直した", max_attempts=3)
    revisions.save(revisions.items())
    assert lock.depth == 0
    statuses = {item.id: item.status for item in repository.records}
    assert statuses == {first.id: "fixed", second.id: "declined", third.id: "declined"}
    assert repository.saves == 15


def test_revisions_locked_covers_a_whole_procedure(lock):
    repository = LockedOnlyRepository(lock)
    revisions = Revisions(repository, lock)
    with revisions.locked():
        known = {item.problem for item in revisions.items()}
        if "読みにくい" not in known:
            revisions.add("feedback", ["ch01"], "読みにくい")
    assert all(repository.loads_inside_lock)


# ---- 仕上げの状態 ----


class LockedOnlyFinishRepository:
    def __init__(self, lock: RecordingLock) -> None:
        self.lock = lock
        self.saved_state: dict = {}
        self.writes = 0
        self.loads_inside_lock: list[bool] = []

    def state(self):
        self.loads_inside_lock.append(self.lock.depth > 0)
        return dict(self.saved_state)

    def save_state(self, state) -> None:
        assert self.lock.depth > 0, "ロックの外で書いた"
        self.saved_state = dict(state)
        self.writes += 1

    def clear_state(self) -> None:
        assert self.lock.depth > 0, "ロックの外で書いた"
        self.saved_state = {}
        self.writes += 1

    def report(self):
        return None


class LockedOnlyProgress:
    def __init__(self, lock: RecordingLock) -> None:
        self.lock = lock
        self.saved = Progress(
            design_version="v1",
            chapters=[
                ChapterProgress(
                    id="ch01", title="一", part_id="p1", plan_digest="a", status="passed"
                )
            ],
        )

    def progress(self):
        return self.saved.model_copy(deep=True)

    def save_progress(self, progress) -> None:
        assert self.lock.depth > 0, "ロックの外で書いた"
        self.saved = progress


FINISHING_WRITES = {"mark_completed", "require_recheck"}


def test_every_finishing_write_happens_inside_the_lock(lock):
    repository = LockedOnlyFinishRepository(lock)
    finishing = Finishing(repository, LockedOnlyProgress(lock), lock)
    assert not finishing.completed()
    finishing.mark_completed()
    assert finishing.completed()
    assert repository.writes == 1 and repository.saved_state["status"] == "completed"
    assert lock.depth == 0


@pytest.mark.parametrize("status", ["completed", "awaiting_human"])
def test_recheck_reads_and_writes_under_one_lock(lock, status):
    repository = LockedOnlyFinishRepository(lock)
    repository.saved_state = {"status": status, "completed_at": "old"}
    finishing = Finishing(repository, LockedOnlyProgress(lock), lock)
    finishing.require_recheck()
    assert repository.loads_inside_lock == [True]
    assert repository.writes == 1
    assert repository.saved_state == {"status": "pending"}
    assert lock.holds == 1 and lock.depth == 0


@pytest.mark.parametrize("state", [{}, {"status": "pending"}, {"status": "running", "batch": 3}])
def test_recheck_preserves_unfinished_state(lock, state):
    repository = LockedOnlyFinishRepository(lock)
    repository.saved_state = dict(state)
    finishing = Finishing(repository, LockedOnlyProgress(lock), lock)
    finishing.require_recheck()
    assert repository.loads_inside_lock == [True]
    assert repository.writes == 0
    assert repository.saved_state == state
    assert lock.holds == 1 and lock.depth == 0


def test_recheck_inside_plan_commit_lock(tmp_path):
    from evertome.common.file_lock import FileStateLock
    from evertome.entrypoints.bootstrap import open_book

    services = open_book(tmp_path)
    assert isinstance(services.lock, FileStateLock)
    services.finish.mark_completed()
    with services.lock.hold():
        services.finish.require_recheck()
        assert services.lock.held
        assert services.finish.state() == {"status": "pending"}
    assert not services.lock.held


# ---- 試し忘れの見張り ----

READS = {
    Ledger: {
        "behind",
        "all_entries",
        "entries",
        "candidates",
        "find",
        "conflicts",
        "counts",
        "locked",
    },
    Revisions: {"items", "find", "unjudged", "next_accepted", "counts", "locked"},
    Finishing: {"state", "completed", "summary"},
}
WRITES = {Ledger: LEDGER_WRITES, Revisions: REVISION_WRITES, Finishing: FINISHING_WRITES}


@pytest.mark.parametrize("cls", [Ledger, Revisions, Finishing])
def test_every_public_method_is_either_a_read_or_tested_as_a_write(cls):
    public = {
        name
        for name, member in inspect.getmembers(cls, inspect.isfunction)
        if not name.startswith("_")
    }
    assert public == READS[cls] | WRITES[cls], "足したメソッドを、読むか書くかに分けてここで試す"


def test_services_share_one_lock_per_book(tmp_path):
    from evertome.entrypoints.bootstrap import open_book

    services = open_book(tmp_path)
    again = open_book(tmp_path)
    assert services.lock is services.ledger.lock is services.revisions.lock is services.finish.lock
    assert services.ledger.lock is again.ledger.lock


def test_every_progress_write_in_application_is_inside_the_lock():
    """application の中で progress.json を書く所（save_progress）は、どれもロックの中。"""
    import evertome.generation.application as application

    def inside_lock(ancestors: list[ast.AST]) -> bool:
        for node in ancestors:
            if isinstance(node, ast.With):
                for item in node.items:
                    call = item.context_expr
                    if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute):
                        if call.func.attr in ("hold", "locked"):
                            return True
        return False

    found = []
    for path in Path(application.__file__).parent.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        stack: list[tuple[ast.AST, list[ast.AST]]] = [(tree, [])]
        while stack:
            node, ancestors = stack.pop()
            is_save = (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "save_progress"
            )
            if is_save:
                found.append((path.name, node.lineno, inside_lock(ancestors)))
            for child in ast.iter_child_nodes(node):
                stack.append((child, [*ancestors, node]))
    assert len(found) >= 4  # 実行のノードの 4 か所
    assert [place for place in found if not place[2]] == [], "ロックの外で進み具合を書いている"
