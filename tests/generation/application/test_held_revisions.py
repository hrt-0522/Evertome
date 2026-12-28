"""章の直しを待たせている修正項目は、人の番に数えない。"""

import pytest

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.revisions import revision_json, revision_summary
from evertome.generation.domain.book import ChapterProgress, Progress
from evertome.generation.domain.evidence import fingerprint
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
    assert revision_json(services, store.find(held.id))["waiting"] is True
    assert revision_json(services, store.find(stuck.id))["waiting"] is False


@pytest.mark.parametrize(
    ("state", "yours"),
    [("pending", 0), ("approved", 0), ("held", 1)],  # held は、戻す回数を使い切った章
)
def test_items_sent_back_to_planning_are_not_the_persons_turn(tmp_path, state, yours):
    services = open_book(tmp_path)
    store = services.revisions
    item = store.add("human", ["ch01"], "コードの出力の言葉がずれている")
    store.finish(item.id, fixed=False, note="設計の変更が要る", max_attempts=1)
    stamp = fingerprint(store.find(item.id).model_dump())
    chapter = ChapterProgress(
        id="ch01",
        title="章",
        part_id="p1",
        plan_digest="d",
        status="needs_human",
        review_return={"state": state, "issues": [{"revision": item.id, "stamp": stamp}]},
    )
    services.progress.save_progress(Progress(design_version="v001", chapters=[chapter]))

    assert revision_summary(services)["yours"] == yours
    assert revision_json(services, store.find(item.id))["waiting"] is (not yours)
