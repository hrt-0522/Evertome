"""実行フェーズの進み具合（domain/book.py の Progress）の表紙（#80）。"""

from evertome.generation.domain.book import COVER_TITLE, Progress
from evertome.generation.domain.layout import COVER_ID


def test_progress_written_before_the_cover_step_reads_with_a_cover_to_write():
    progress = Progress.model_validate(
        {
            "design_version": "v001",
            "chapters": [
                {
                    "id": "ch01",
                    "title": "一",
                    "part_id": "p1",
                    "plan_digest": "x",
                    "status": "passed",
                }
            ],
        }
    )
    assert (progress.cover.id, progress.cover.title) == (COVER_ID, COVER_TITLE)
    assert (progress.cover.status, progress.cover.plan_digest) == ("todo", "")
    # 表紙は find で見つかるが、章の数・次の章には入らない
    assert progress.find(COVER_ID) is progress.cover
    assert progress.counts()["todo"] == 0
    assert progress.next_todo() is None
    assert progress.chapters_settled()


def test_the_cover_waits_until_no_chapter_is_left_to_write():
    progress = Progress.model_validate(
        {
            "design_version": "v001",
            "chapters": [
                {"id": "ch01", "title": "一", "part_id": "p1", "plan_digest": "x"},
                {
                    "id": "ch02",
                    "title": "二",
                    "part_id": "p1",
                    "plan_digest": "y",
                    "waiting_for": ["icons"],
                },
            ],
        }
    )
    assert not progress.chapters_settled()
    progress.chapters[0].status = "needs_human"
    assert not progress.chapters_settled()  # 素材待ちの章が残っている
    progress.chapters[1].status = "passed"
    assert progress.chapters_settled()
