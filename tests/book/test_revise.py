"""修正フェーズ：修正項目の置き場と、機械の検査から候補を作る取り込み。"""

import pytest
from book_fixtures import write_two_chapter_book

from textbook_creator.book.plan.store import PlanStore
from textbook_creator.book.revise.checks import citation_key_conflicts, import_check_candidates
from textbook_creator.book.revise.items import RevisionError, RevisionStore, revision_summary
from textbook_creator.book.workspace import BookPaths


def test_items_start_as_candidate_or_accepted_by_source(tmp_path):
    store = RevisionStore(BookPaths(tmp_path))
    assert revision_summary(store.paths) is None
    mine = store.add("human", ["ch05"], "5.4 が分かりにくい", request="例を足す")
    reader = store.add("feedback", ["ch05"], "ここ違うと思う", quoted=True)
    assert (mine.id, mine.status) == ("r0001", "accepted")
    assert (reader.id, reader.status, reader.quoted) == ("r0002", "candidate", True)
    assert revision_summary(store.paths)["counts"]["candidate"] == 1


def test_human_transitions_are_limited(tmp_path):
    store = RevisionStore(BookPaths(tmp_path))
    item = store.add("feedback", ["ch01"], "誤り", quoted=True)
    assert item.status == "candidate"
    assert store.set_status(item.id, "accepted").status == "accepted"
    assert store.set_status(item.id, "declined").status == "declined"
    assert store.set_status(item.id, "candidate").status == "candidate"
    with pytest.raises(RevisionError):
        store.set_status(item.id, "fixed")  # 直したは直すループだけが付ける
    events = [entry.event for entry in store.find(item.id).history]
    assert events[1:] == ["採用", "見送り", "候補"]
    # 機械の検査で見つかったもの（台帳の決めごとからのずれなど）は、はじめから採用になる
    assert store.add("check", ["ch01"], "台帳からのずれ").status == "accepted"


def test_edit_keeps_the_reported_problem(tmp_path):
    store = RevisionStore(BookPaths(tmp_path))
    item = store.add("feedback", ["ch01"], "読者の文", quoted=True)
    edited = store.edit(item.id, pages=["ch01", "ch02"], request="二つの章でそろえる")
    assert edited.problem == "読者の文" and edited.pages == ["ch01", "ch02"]
    with pytest.raises(RevisionError):
        store.edit(item.id, pages=[" "])
    with pytest.raises(RevisionError):
        store.add("human", [], "ページがない")


def test_check_candidates_group_key_conflicts_and_are_not_repeated(tmp_path):
    paths = write_two_chapter_book(tmp_path)
    assert PlanStore(paths).latest_design() is not None
    assert citation_key_conflicts(paths) == {"DOC": ["ch01", "ch02"]}

    added = import_check_candidates(paths)
    problems = {item.problem: item for item in added}
    conflict = next(item for item in added if "DOC" in item.problem)
    assert conflict.pages == ["ch01", "ch02"] and conflict.status == "accepted"
    assert sum("DOC" in problem for problem in problems) == 1  # 章ごとに重ならない
    assert any(
        "番号がない" in problem and item.pages == ["ch02"] for problem, item in problems.items()
    )

    RevisionStore(paths).set_status(conflict.id, "declined")
    assert import_check_candidates(paths) == []  # 見送りにしたものも作り直さない
