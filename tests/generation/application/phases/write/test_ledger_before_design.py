"""設計と台帳が食い違うとき、章の役が全員同じ側を選ぶ。"""

from evertome.generation.application.checks import chapter_plan
from evertome.generation.application.phases.write.prompts import (
    citation_review_prompt,
    content_review_prompt,
    writer_prompt,
)

DESIGN = {
    "outline": {
        "title": "本",
        "summary": "",
        "parts": [
            {"id": "p1", "title": "部", "chapters": [{"id": "ch01", "title": "一", "scope": ""}]}
        ],
    },
    "parts": [{"part_id": "p1", "chapters": [{"chapter_id": "ch01", "sections": []}]}],
}


def test_every_role_sides_with_the_ledger_when_the_design_disagrees():
    plan = chapter_plan(DESIGN, "ch01")
    writer = writer_prompt({"title": "本"}, DESIGN, plan, "表", 1, 1, 3, {}, "check")
    content = content_review_prompt({}, DESIGN, plan, "表", None, None)
    citation = citation_review_prompt({}, DESIGN, plan, None)
    assert "食い違うときは、台帳を先にします" in writer
    assert "食い違うときは、台帳を先にします" in content
    # 出典の検査役は台帳を持たないので、書き方の一致は判断しない
    assert "合格の条件を満たしているかは、内容の検査役が" in citation
