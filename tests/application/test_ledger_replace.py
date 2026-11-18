"""決まった値の差し替え：台帳を書き換え、本文全体をそろえる修正項目を足す（#58、#47 の B）。"""

import pytest
from book_fixtures import write_text, write_two_chapter_book

from textbook_creator.application.ledger import replace_and_align
from textbook_creator.domain.ledger import LedgerEntry, LedgerError, replace_decided
from textbook_creator.entrypoints.bootstrap import open_book


def entry(entry_id, subject, value, status="decided", avoid=(), decided_in="ch01"):
    return LedgerEntry(
        id=entry_id,
        kind="用語",
        subject=subject,
        value=value,
        avoid=list(avoid),
        basis="計画で決めた",
        decided_in=decided_in,
        status=status,
    )


def book_with_terms(tmp_path):
    paths = write_two_chapter_book(tmp_path)
    write_text(paths.draft_path("ch01"), "<p>エージェントは道具を呼ぶ。外部記憶を使う。</p>")
    write_text(paths.draft_path("ch02"), "<p>外部記憶の作り方。AI エージェントの例。</p>")
    services = open_book(paths.root)
    services.ledger.save(
        [
            entry("L001", "用語「記憶」", "外部記憶"),
            entry("L002", "用語「エージェント」", "エージェント"),
            entry("L004", "候補", "なにか", status="candidate"),
        ]
    )
    return paths, services


def items_about(paths, phrase):
    """足した修正項目のうち、差し替えた値に関わるもの（機械の検査はほかの誤りも足す）。"""
    return [
        item
        for item in open_book(paths.root).revisions.items()
        if phrase in item.problem + item.request
    ]


def test_replacing_a_decision_moves_the_old_value_to_avoid():
    entries = [entry("L001", "用語「記憶」", "外部記憶"), entry("L003", "用語「道具」", "ツール")]
    changed, old_avoided = replace_decided(entries, "L001", "長期メモリ", None)
    assert (changed.value, changed.avoid, old_avoided) == ("長期メモリ", ["外部記憶"], True)
    assert "前の値：外部記憶" in changed.note


def test_old_value_inside_the_new_value_is_not_avoided():
    entries = [entry("L002", "用語「エージェント」", "エージェント")]
    changed, old_avoided = replace_decided(entries, "L002", "AI エージェント", None)
    assert (changed.value, changed.avoid, old_avoided) == ("AI エージェント", [], False)


@pytest.mark.parametrize(
    ("entry_id", "value", "avoid"),
    [
        ("L004", "別の値", None),  # 候補は差し替えない（承認・書き換えで決める）
        ("L001", "  ", None),  # 空
        ("L001", "外部 記憶", None),  # 同じ値
        ("L001", "ツール", None),  # ほかの決定と同じ値（決めごとが重なる）
        ("L001", "道具", None),  # ほかの決定で使ってはいけない言い方
        ("L001", "長期メモリ", ["メモリ"]),  # 正しい値の中に、使ってはいけない言い方が入る
    ],
)
def test_invalid_replacements_are_errors(entry_id, value, avoid):
    entries = [
        entry("L001", "用語「記憶」", "外部記憶"),
        entry("L003", "用語「道具」", "ツール", avoid=["道具"]),
        entry("L004", "候補", "なにか", status="candidate"),
    ]
    with pytest.raises(LedgerError):
        replace_decided(entries, entry_id, value, avoid)


def test_replace_and_align_adds_revision_items_for_the_old_value(tmp_path):
    paths, services = book_with_terms(tmp_path)
    added = replace_and_align(services, "L001", "長期メモリ", None)
    assert added == len(open_book(paths.root).revisions.items())
    items = items_about(paths, "外部記憶")
    assert len(items) == 1
    item = items[0]
    assert (item.source, item.status, sorted(item.pages)) == ("check", "accepted", ["ch01", "ch02"])
    assert "外部記憶" in item.problem and "長期メモリ" in item.problem


def test_replace_and_align_when_the_old_value_is_inside_the_new_one(tmp_path):
    paths, services = book_with_terms(tmp_path)
    added = replace_and_align(services, "L002", "AI エージェント", None)
    assert added == len(open_book(paths.root).revisions.items())
    items = items_about(paths, "AI エージェント")
    assert len(items) == 1
    item = items[0]
    # ch02 はもう「AI エージェント」なので、ch01 だけ
    assert (item.source, item.status, item.pages) == ("human", "accepted", ["ch01"])
    assert "「エージェント」" in item.request and "「AI エージェント」" in item.request
    decided = {entry.id: entry for entry in open_book(paths.root).ledger.all_entries()}
    assert decided["L002"].value == "AI エージェント" and decided["L002"].avoid == []
