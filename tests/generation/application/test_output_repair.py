"""役の出力が形の検査で落ちたとき、理由と前回の出力から直せること。"""

import ast
import inspect
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, cast

import pytest
from pydantic import BaseModel, ValidationError, model_validator

from evertome.generation.application.agents import receives
from evertome.generation.application.validation import FIXES, diagnostics, retry_hint
from evertome.generation.domain import design, series
from evertome.generation.domain.design import Diagram, Outline, PartDetail
from evertome.generation.domain.stage import spec
from evertome.workflow import NodeContext, NodeResult


def context(tmp_path: Path, **values: Any) -> NodeContext:
    node = SimpleNamespace(run_id="r1", node_id="detail", run_dir=tmp_path, context=values)
    return cast(NodeContext, node)


def reasons(module: ModuleType) -> list[list[str]]:
    """raise ValueError(...) の、値を差し込まない部分。"""
    found = []
    for node in ast.walk(ast.parse(inspect.getsource(module))):
        if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call):
            found.append(
                [
                    part.value
                    for part in ast.walk(node.exc)
                    if isinstance(part, ast.Constant) and isinstance(part.value, str)
                ]
            )
    return found


@pytest.mark.parametrize("module", [design, series, spec])
def test_every_reason_reaches_the_role_with_a_fix(module):
    missing = [
        parts for parts in reasons(module) if not any(key in p for key in FIXES for p in parts)
    ]
    assert reasons(module) and missing == []


@pytest.mark.parametrize(
    "text",
    ["mid = (lo + hi) // 2 を求める", "nums[mid] < target：右半分", "lo > hi：見つからない"],
)
def test_diagram_text_may_compare_and_divide(text):
    assert Diagram(labels=[text, "次へ"], description=text).labels[0] == text


@pytest.mark.parametrize(
    "text",
    [
        "<b>太字",
        "</text>",
        '<img src="x">',
        "<!-- 注",
        "https://example.com",
        "//example.com/a",
        "javascript:alert(1)",
        "data:text/html,x",
        "二行\n目",
        "あ" * 181,
    ],
)
def test_diagram_text_refuses_markup_and_addresses(text):
    with pytest.raises(ValidationError) as error:
        Diagram(labels=[text, "次へ"], description="説明")
    assert "平文" in diagnostics(error.value, Diagram)


class Answer(BaseModel):
    title: str

    @model_validator(mode="after")
    def reject(self) -> "Answer":
        if self.title == "悪い":
            raise ValueError("悪い")
        return self


def test_previous_output_is_handed_back_until_accepted(tmp_path):
    @receives(Answer, keep_rejected=True)
    def handle(node_context: NodeContext, output: Answer) -> NodeResult:
        return NodeResult("done")

    failed = handle(context(tmp_path), {"title": "悪い"})
    assert failed.outcome == "error"
    assert "悪い" not in str(failed.updates)
    again = context(tmp_path, **failed.updates)
    hint = retry_hint(again)
    assert '"title": "悪い"' in hint and "指摘の所だけ" in hint
    accepted = handle(again, {"title": "よい"})
    assert accepted.updates["output_failure"] is None


def test_other_roles_only_get_the_reason(tmp_path):
    @receives(Answer)
    def handle(node_context: NodeContext, output: Answer) -> NodeResult:
        return NodeResult("done")

    failed = handle(context(tmp_path), {"title": "悪い"})
    hint = retry_hint(context(tmp_path, **failed.updates))
    assert hint and "悪い" not in hint


def test_planners_keep_what_they_wrote(tmp_path):
    from evertome.generation.application.phases.plan import roles

    for handler, model in ((roles.handle_outline, Outline), (roles.handle_detail, PartDetail)):
        failed = handler(context(tmp_path), {"title": "書きかけの計画"})
        hint = retry_hint(context(tmp_path, **failed.updates))
        assert "書きかけの計画" in hint, model
