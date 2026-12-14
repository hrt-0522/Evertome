"""修正項目の履歴は、文と一緒に code と値も残す。前の記録は読むときに読み替える（#466）。"""

from evertome.generation.domain.revisions import (
    HistoryEntry,
    apply_judgment,
    finish_attempt,
    new_item,
    start_fixing,
)

NOW = "2026-01-02T03:04:05.000+00:00"


def test_new_events_carry_codes():
    item = new_item([], "human", ["ch01"], "問題", now=NOW)
    assert (item.history[0].event_code, item.history[0].event_values) == (
        "added",
        {"source": "human"},
    )
    start_fixing(item, now=NOW)
    entry = item.history[-1]
    assert (entry.event_code, entry.note_code, entry.note_values) == (
        "fixing",
        "attempt",
        {"number": "1"},
    )
    finish_attempt(item, True, "直した", 2, now=NOW)
    assert item.history[-1].event_code == "fixed"
    assert item.history[-1].note_code is None  # 直す役が書いたメモは中身のまま


def test_judgment_notes_carry_the_reason_as_a_value():
    item = new_item([], "chat", ["ch01"], "問題", now=NOW)
    apply_judgment(item, "fix", "", "本文と合わない", now=NOW)
    entry = item.history[-1]
    assert (entry.event_code, entry.note_code) == ("accepted", "judged_accepted")
    assert entry.note_values == {"reason": "本文と合わない"}


def test_old_entries_are_read_by_their_text():
    assert HistoryEntry(time=NOW, event="あなたが足した").event_code == "added"
    assert HistoryEntry(time=NOW, event="あなたが足した").event_values == {"source": "human"}
    assert HistoryEntry(time=NOW, event="見送り").event_code == "declined"
    assert HistoryEntry(time=NOW, event="書き直し").event_code == "rewrite"
    assert HistoryEntry(time=NOW, event="知らない出来事").event_code is None
