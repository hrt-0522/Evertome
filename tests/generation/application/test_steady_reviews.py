"""同じ所の判定を周ごとに変えず、道具が変われば設計への戻しを 1 回足す（ADR 0127）。"""

from generation.application.test_review_returns import failed_book, run

from evertome.generation.application import review_returns
from evertome.generation.application.app import next_graph
from evertome.generation.application.phases.write.simulated import chapter_in


async def test_the_next_review_sees_the_earlier_verdict(book, run_plan):
    """設計を直したあとの検査にも、前の試行で「改善」とした指摘が渡る。"""
    seen = []

    def watch(agent):
        def reviewer(options, prompt, services):
            data = agent(options, prompt, services)
            title = options.output_format["schema"]["title"]
            if title == "ContentReview" and chapter_in(prompt) == "ch01":
                seen.append(prompt)
                data["improvements"] = [dict(location="1.4", suggestion="補足が解答と重なる")]
            return data

        return reviewer

    s, _, agent = await failed_book(book, run_plan, ["【設計】手順"], wrap=watch)
    await run(book, "plan", agent)
    await run(book, "write", agent)
    assert s.progress.progress().find("ch01").status == "passed"
    first, second = seen
    assert "前の試行での判定" not in first
    assert "前の試行での判定" in second and "補足が解答と重なる" in second
    assert "初回の検査" in second


async def test_a_new_tool_allows_one_more_return(book, run_plan, monkeypatch):
    s, _, agent = await failed_book(book, run_plan, ["【設計】手順"], True)
    for _ in range(review_returns.MAX_RETURNS):
        await run(book, "plan", agent)
        await run(book, "write", agent)
    assert next_graph(s) == "finish"

    monkeypatch.setattr(review_returns, "TOOL", "直した道具")
    assert next_graph(s) == "plan"
    await run(book, "plan", agent)
    await run(book, "write", agent)
    held = s.progress.progress().find("ch01")
    assert held.status == "needs_human"
    assert next_graph(s) == "finish"  # 同じ道具では、もう戻さない
