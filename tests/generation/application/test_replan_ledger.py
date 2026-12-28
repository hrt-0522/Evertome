"""再計画で、問いや図の文に残った台帳で使わない言い方を、レビューの前に見つける。"""

from evertome.generation.domain.ledger import LedgerCandidate

from .test_review_returns import failed_book, run

AVOIDED = "償却 O(1)"


def planner(agent, log, leave_in):
    """細分化の役が、leave_in 回目までの答えに使わない言い方を残す。"""

    def respond(options, prompt, services):
        data = agent(options, prompt, services)
        if options.output_format["schema"]["title"] == "PartDetail":
            log.append(prompt)
            if len(log) <= leave_in:
                chapter = next(c for c in data["chapters"] if c["chapter_id"] == "ch01")
                points = chapter["sections"][0]["points"]
                points[0]["topic"] += f"。append() は{AVOIDED}"
        return data

    return respond


async def book_with_rule(book, run_plan):
    s, _, agent = await failed_book(book, run_plan, ["【設計】単位"])
    s.ledger.merge(
        "appB",
        [
            LedgerCandidate(
                kind="表記", subject="償却", value="O(1)（償却）", avoid=[AVOIDED], basis="付録"
            )
        ],
    )
    return s, agent


async def test_avoided_wording_in_the_plan_goes_back_before_the_review(book, run_plan):
    s, agent = await book_with_rule(book, run_plan)
    log = []
    assert (await run(book, "plan", planner(agent, log, leave_in=1))).outcome == "planned"
    assert len(log) == 2 and f"「{AVOIDED}」" in log[1] and "O(1)（償却）" in log[1]
    assert AVOIDED not in str(s.plan.latest_design()["parts"])


async def test_clean_wording_needs_no_extra_round(book, run_plan):
    _, agent = await book_with_rule(book, run_plan)
    log = []
    assert (await run(book, "plan", planner(agent, log, leave_in=0))).outcome == "planned"
    assert len(log) == 1
