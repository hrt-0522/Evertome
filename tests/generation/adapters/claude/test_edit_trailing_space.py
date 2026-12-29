"""Edit の書き換えで、末尾の空白やタブが消えるのを、書く前に止める（#758）。"""

import pytest
from generation.adapters.claude.test_executor import make_context, outcome, writer_role

from evertome.generation.adapters.claude.executor import AgentNodeExecutor
from evertome.generation.adapters.claude.hooks import lost_trailing_space


def edit(old, new):
    return dict(file_path="draft.html", old_string=old, new_string=new)


@pytest.mark.parametrize(
    ("old", "new", "lost"),
    [
        ("2026-12-28\t", "2026-12-29", True),  # 参考文献の表の区切り
        ("要素: ", "3 番の要素:", True),
        ("題　", "新しい題", True),
        ("2026-12-28\t補足", "2026-12-29\t補足", False),
        ("要素: ", "3 番の要素: ", False),
        ("消す段落 ", "", False),
        ("行\n", "行", False),
    ],
)
def test_only_a_lost_trailing_space_is_stopped(old, new, lost):
    assert lost_trailing_space("Edit", edit(old, new)) is lost
    first = edit("a", "b")
    assert lost_trailing_space("MultiEdit", dict(edits=[first, edit(old, new)])) is lost
    assert not lost_trailing_space("Write", dict(file_path="draft.html", content="本文"))


async def test_the_agent_is_told_how_to_retry_and_the_round_stays_valid(tmp_path):
    async def fake_session(prompt, options, log_path):
        pre = options.hooks["PreToolUse"][0].hooks[0]
        call = {"tool_name": "Edit", "tool_input": edit("12-28\t", "12-29")}
        decision = (await pre(call, "t1", None))["hookSpecificOutput"]
        assert decision["permissionDecision"] == "deny"
        assert "空白やタブのあとの文字まで含めて" in decision["permissionDecisionReason"]
        call = {"tool_name": "Edit", "tool_input": edit("12-28\t補足", "12-29\t補足")}
        assert await pre(call, "t2", None) == {}
        return outcome(log_path)

    result = await AgentNodeExecutor(tmp_path, fake_session)(
        make_context(tmp_path), writer_role(tmp_path)
    )
    assert result.outcome == "done"
