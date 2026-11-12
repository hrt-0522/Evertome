import pytest

from textbook_creator.workflow.model import (
    Edge,
    Graph,
    GraphDefinitionError,
    Node,
    NoMatchingEdgeError,
    Registry,
    Role,
    select_edge,
    validate,
    validate_all,
)


def chapter_graph() -> Graph:
    """書く → 関門 →（不合格で周が残れば）書くへ戻る、の小さなグラフ。"""
    return Graph(
        name="chapter",
        version="1",
        entry="writer",
        nodes=(
            Node("writer", "agent", ("done", "error"), role="writer"),
            Node("gate", "function", ("passed", "failed"), function="gate"),
            Node("passed", "end"),
            Node("failed", "end"),
        ),
        edges=(
            Edge("writer", "done", "gate"),
            Edge("writer", "error", "failed"),
            Edge("gate", "passed", "passed"),
            Edge("gate", "failed", "writer", when="rounds_left"),
            Edge("gate", "failed", "failed"),
        ),
    )


def make_registry() -> Registry:
    registry = Registry(
        functions={"gate": lambda node_context: "passed"},
        conditions={"rounds_left": lambda context: context["round"] < 2},
    )
    registry.add_role(Role("writer", ("Read",), prompt=lambda node_context: "書く"))
    return registry


def test_valid_graph_passes():
    validate(chapter_graph(), make_registry())


def test_select_edge_follows_definition_order_and_condition():
    graph, conditions = chapter_graph(), make_registry().conditions
    assert select_edge(graph, "gate", "failed", {"round": 1}, conditions).target == "writer"
    assert select_edge(graph, "gate", "failed", {"round": 2}, conditions).target == "failed"


def test_select_edge_without_match_raises():
    with pytest.raises(NoMatchingEdgeError):
        select_edge(chapter_graph(), "gate", "unknown", {}, make_registry().conditions)


def test_all_problems_are_reported_at_once():
    graph = Graph(
        name="broken",
        version="1",
        entry="start",
        nodes=(
            Node("start", "function", ("ok", "ng"), function="missing_function"),
            Node("orphan", "agent", ("done",), role="writer"),
            Node("end", "end"),
        ),
        edges=(Edge("start", "ok", "end"), Edge("orphan", "done", "nowhere")),
    )
    with pytest.raises(GraphDefinitionError) as raised:
        validate(graph, make_registry())
    problems = "\n".join(raised.value.problems)
    assert "札 ng から出るエッジがありません" in problems
    assert "関数 missing_function が登録されていません" in problems
    assert "ないノード nowhere" in problems
    assert "orphan には入口からたどり着けません" in problems


def test_conditional_edges_need_a_fallback():
    graph = Graph(
        name="no_fallback",
        version="1",
        entry="gate",
        nodes=(
            Node("gate", "function", ("failed",), function="gate"),
            Node("end", "end"),
        ),
        edges=(Edge("gate", "failed", "end", when="rounds_left"),),
    )
    with pytest.raises(GraphDefinitionError, match="すべて条件付き"):
        validate(graph, make_registry())


def test_subgraph_outcomes_must_match_child_end_nodes():
    registry = make_registry()
    registry.add_graph(chapter_graph())
    parent = registry.add_graph(
        Graph(
            name="book",
            version="1",
            entry="attempt",
            nodes=(
                Node("attempt", "subgraph", ("passed",), subgraph="chapter"),
                Node("done", "end"),
            ),
            edges=(Edge("attempt", "passed", "done"),),
        )
    )
    with pytest.raises(GraphDefinitionError, match="一致しません"):
        validate_all(registry, parent.name)


def test_describe_exports_names_not_functions():
    registry = make_registry()
    registry.add_graph(chapter_graph())
    described = registry.describe()
    assert described["graphs"]["chapter"]["edges"][3]["when"] == "rounds_left"
    assert described["roles"]["writer"]["prompt"] == "make_registry.<locals>.<lambda>"
