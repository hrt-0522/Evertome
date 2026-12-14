"""修正項目の時刻は domain の外から渡す（domain は時計を読まない。#240）。"""

from evertome.generation.domain.revisions import finish_attempt, new_item, start_fixing

NOW = "2026-01-02T03:04:05.000+00:00"
LATER = "2026-01-02T04:00:00.000+00:00"


def test_new_item_uses_the_time_it_is_given():
    item = new_item([], "human", ["ch01"], "問題", now=NOW)
    assert item.created_at == item.updated_at == item.history[0].time == NOW


def test_changes_record_the_time_they_are_given():
    item = new_item([], "check", ["ch01"], "問題", now=NOW)
    start_fixing(item, now=LATER)
    assert item.updated_at == item.history[-1].time == LATER
    finish_attempt(item, True, "直した", 2, now=NOW)
    assert item.history[-1].time == NOW
