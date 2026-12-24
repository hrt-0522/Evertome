from itertools import permutations

from evertome.generation.domain.review.findings import findings
from evertome.generation.domain.review.routing import MAX_RETURNS, active, decide, restore


def test_legacy_combination_and_stored_owner():
    for labels in permutations(["【組立】", "【設計】", "【全体】"]):
        old = dict(
            problem="".join(labels) + "受け入れ条件",
            owner="assembly",
            location="1.2",
            review="content",
        )
        expanded = restore([old, old])
        assert {e["owner"] for e in expanded} == {"assembly", "outline"}
        assert restore(expanded) == expanded and "target" not in old
        assert decide(expanded, []).action == "replan"
        assert decide(expanded, [], MAX_RETURNS).action == "hold"


def test_structured_assignment_takes_priority_and_round_is_traceable():
    issue = dict(
        problem="【組立】を説明する本文",
        location="1.1",
        reason="旧",
        fix="見直す",
        assignments=[dict(owner="writer", chapter="ch01")],
    )
    current = findings({"errors": [issue]}, "content")
    assert decide(current, [issue["problem"]]).action == "rewrite"
    assert current[0]["target"] == "manuscript"
    prior = [dict(current[0], owner="assembly", target="page", source={"attempt": 1})]
    new = [dict(prior[0], reason="新")]
    saved = active(prior, new, ["ch01"], {"attempt": 2})
    assert len(saved) == 1 and saved[0]["reason"] == "新" and saved[0]["source"]["attempt"] == 2
    assert prior[0]["source"]["attempt"] == 1
    assert decide(active(saved, [], ["ch01"], {}), []).action == "hold"
