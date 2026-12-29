"""仕上げのレビュー役は、待っている項目と見送った項目を知っていて、同じ指摘を繰り返さない。"""

from evertome.generation.application.phases.finish.prompts import (
    cross_review_prompt,
    known_items_section,
    part_review_prompt,
)
from evertome.generation.domain.revisions import HistoryEntry, RevisionItem

DESIGN = {"outline": {"title": "本", "summary": "流れ", "parts": []}, "parts": []}


def item(number, status, pages, note=""):
    return RevisionItem(
        id=f"r000{number}",
        status=status,
        source="finish",
        pages=pages,
        problem=f"問題{number}",
        created_at="",
        updated_at="",
        history=[HistoryEntry(time="", event="記録", note=note)] if note else [],
    )


ITEMS = [
    item(1, "needs_human", ["ch02"]),
    item(2, "accepted", ["ch02", "ch03"]),
    item(3, "declined", ["ch02"], "公式の書き方のまま"),
    item(4, "fixed", ["ch02"]),
    item(5, "candidate", ["ch05"]),
]


def test_waiting_and_declined_items_of_these_pages_are_shown():
    shown = known_items_section(ITEMS, ["ch02"])
    assert "r0001" in shown and "r0002" in shown
    assert "問題3" in shown and "公式の書き方のまま" in shown
    assert "問題4" not in shown  # 直したものは、また出たら新しい指摘
    assert "問題5" not in shown  # 関わらないページ
    assert "同じ問題は findings に入れない" in shown
    assert "問題5" in known_items_section(ITEMS, None)  # 本全体を見る役には全部
    assert known_items_section(ITEMS, ["ch01"]) == ""


def test_both_review_steps_get_the_list():
    pages = [dict(id="ch02", title="章")]
    assert "問題1" in part_review_prompt({}, DESIGN, "部", pages, "", ITEMS)
    assert "問題5" not in part_review_prompt({}, DESIGN, "部", pages, "", ITEMS)
    assert "問題5" in cross_review_prompt({}, DESIGN, [], "", ITEMS)
