"""章の直しを待たせている修正項目は、人の番に数えない。"""

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.revisions import revision_json, revision_summary
from evertome.generation.domain.revisions import HELD_NOTE


def test_items_waiting_for_a_chapter_are_not_the_persons_turn(tmp_path):
    services = open_book(tmp_path)
    store = services.revisions
    held = store.add("human", ["ch01"], "用語がずれている")
    stuck = store.add("human", ["ch01"], "図が読めない")
    store.finish(held.id, fixed=False, note=HELD_NOTE, max_attempts=1)
    store.finish(stuck.id, fixed=False, note="直しても検査を通らなかった", max_attempts=1)

    assert store.counts()["needs_human"] == 2
    assert revision_summary(services)["yours"] == 1  # 直せなかったほうだけ
    assert revision_json(store.find(held.id))["waiting"] is True
    assert revision_json(store.find(stuck.id))["waiting"] is False
