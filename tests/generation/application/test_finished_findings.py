"""エラーで打ち切った周でも、終わっていた検査の指摘は残る（#715）。"""

from generation.application.test_review_returns import issue, run

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.app import next_graph, respond


async def test_findings_survive_when_the_other_reviewer_keeps_failing(book, run_plan):
    """出典の検査が落ち続けても、内容の検査が見つけた設計の指摘は計画に届く。"""
    s = open_book(book)
    write_json_atomic(s.paths.meta_path, dict(name="打ち切り", simulate=True))
    await run_plan(book)

    def broken(options, prompt, services):
        obj = respond(options, prompt, services)
        title = options.output_format["schema"]["title"]
        if title == "ContentReview" and "ch01" in prompt:
            obj["errors"] = [issue("【設計】単位の誤り")]
        return {"合わない": "形"} if title == "CitationReview" else obj

    await run(book, "write", broken)
    progress = s.progress.progress()
    assert progress
    ticket = progress.find("ch01").review_return
    assert [e["problem"] for e in ticket["issues"]] == ["【設計】単位の誤り"]
    assert next_graph(s) == "plan"
