"""道具（Chromium・Tailwind の CLI）が要るテストの扱い（tests/tools.py。#398）。

手元では、道具がないテストを飛ばす。CI（REQUIRE_TEST_TOOLS=1）では飛ばさずに落とす。
CI で黙って飛ぶと、書き出しや画面のテストが一度も動かないまま通ってしまうため。
"""

import pytest
import tools


def test_a_test_runs_when_every_tool_is_there():
    assert tools.outcome(missing=[], required=False) == "run"
    assert tools.outcome(missing=[], required=True) == "run"


def test_a_missing_tool_skips_the_test_on_a_developer_machine():
    assert tools.outcome(missing=["chromium"], required=False) == "skip"


def test_a_missing_tool_fails_the_test_where_tools_are_required():
    assert tools.outcome(missing=["tailwind"], required=True) == "fail"


def test_only_the_value_1_requires_the_tools():
    assert tools.tools_required({"REQUIRE_TEST_TOOLS": "1"}) is True
    assert tools.tools_required({"REQUIRE_TEST_TOOLS": "0"}) is False
    assert tools.tools_required({}) is False


def test_an_unknown_tool_name_is_a_mistake_in_the_test():
    with pytest.raises(KeyError):
        tools.missing_tools(["chrome"])


def test_the_built_screen_is_a_tool_for_screen_tests():
    """ビルドした画面は git に入れない（#495）。画面のテストは、ビルドしてあるときだけ動く。"""
    _, how = tools.TOOLS["web"]
    assert "npm run build" in how
    assert "web" in tools.missing_tools(["web"]) or tools.web_ready()
