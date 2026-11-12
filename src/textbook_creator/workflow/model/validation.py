"""グラフの定義の検査。問題は全部集めてから 1 回だけ報告する。"""

from textbook_creator.workflow.model.graph import ANY_OUTCOME, Graph, Node
from textbook_creator.workflow.model.registry import Registry


class GraphDefinitionError(Exception):
    """定義の誤り。見つかった問題をすべて持つ。"""

    def __init__(self, graph_name: str, problems: list[str]) -> None:
        self.problems = problems
        lines = "\n".join(f"  - {problem}" for problem in problems)
        super().__init__(f"グラフ {graph_name} の定義に誤りがあります：\n{lines}")


def validate_all(registry: Registry, entry_graph: str) -> None:
    """入口のグラフと、そこから使う子グラフをすべて検査する。"""
    if entry_graph not in registry.graphs:
        raise GraphDefinitionError(entry_graph, ["グラフが登録されていません"])
    problems: list[str] = []
    for graph_name in graphs_in_use(registry, entry_graph):
        try:
            validate(registry.graphs[graph_name], registry)
        except GraphDefinitionError as error:
            problems += [f"[{graph_name}] {problem}" for problem in error.problems]
    if problems:
        raise GraphDefinitionError(entry_graph, problems)


def graphs_in_use(registry: Registry, entry_graph: str) -> list[str]:
    seen: list[str] = []
    stack = [entry_graph]
    while stack:
        name = stack.pop()
        if name in seen or name not in registry.graphs:
            continue
        seen.append(name)
        stack += [
            node.subgraph
            for node in registry.graphs[name].nodes
            if node.kind == "subgraph" and node.subgraph
        ]
    return seen


def validate(graph: Graph, registry: Registry) -> None:
    """定義を検査し、問題があれば GraphDefinitionError を投げる。"""
    problems: list[str] = []
    node_ids = [node.id for node in graph.nodes]
    known_ids = set(node_ids)

    duplicates = sorted({node_id for node_id in node_ids if node_ids.count(node_id) > 1})
    problems += [f"ノード ID {node_id} が重複しています" for node_id in duplicates]
    if graph.entry not in known_ids:
        problems.append(f"入口のノード {graph.entry} がありません")
    if not any(node.kind == "end" for node in graph.nodes):
        problems.append("終わりのノードがありません")

    for edge in graph.edges:
        for end_id in (edge.source, edge.target):
            if end_id not in known_ids:
                problems.append(f"エッジ {edge.name} が、ないノード {end_id} を指しています")
        if edge.when is not None and edge.when not in registry.conditions:
            problems.append(f"エッジ {edge.name} の条件 {edge.when} が登録されていません")

    for node in graph.nodes:
        problems += check_node(graph, node, registry)

    if graph.entry in known_ids and not duplicates:
        problems += check_reachability(graph)

    if problems:
        raise GraphDefinitionError(graph.name, problems)


def check_node(graph: Graph, node: Node, registry: Registry) -> list[str]:
    problems: list[str] = []
    outgoing = graph.edges_from(node.id)

    if node.kind == "end":
        if outgoing:
            problems.append(f"終わりのノード {node.id} からエッジが出ています")
        return problems

    if not node.outcomes:
        problems.append(f"ノード {node.id} が、返しうる結果の札を宣言していません")
    for edge in outgoing:
        if edge.on != ANY_OUTCOME and edge.on not in node.outcomes:
            problems.append(f"エッジ {edge.name} の札 {edge.on} を、{node.id} は返しません")
    for outcome in node.outcomes:
        matching = [edge for edge in outgoing if edge.on in (outcome, ANY_OUTCOME)]
        if not matching:
            problems.append(f"ノード {node.id} の札 {outcome} から出るエッジがありません")
        elif all(edge.when is not None for edge in matching):
            problems.append(
                f"ノード {node.id} の札 {outcome} のエッジがすべて条件付きです"
                "（どれにも当てはまらないと止まるので、条件なしの 1 本を最後に置く）"
            )

    if node.kind == "agent":
        problems += check_reference(node, node.role, registry.roles, "役")
    elif node.kind == "function":
        problems += check_reference(node, node.function, registry.functions, "関数")
    elif node.kind == "subgraph":
        problems += check_reference(node, node.subgraph, registry.graphs, "子グラフ")
        if node.subgraph in registry.graphs:
            child = registry.graphs[node.subgraph]
            child_ends = {child_node.id for child_node in child.nodes if child_node.kind == "end"}
            if child_ends != set(node.outcomes):
                problems.append(
                    f"ノード {node.id} の札 {sorted(node.outcomes)} が、子グラフ "
                    f"{child.name} の終わりのノード {sorted(child_ends)} と一致しません"
                )
    return problems


def check_reference(node: Node, name: str | None, registered: dict, what: str) -> list[str]:
    if name is None:
        return [f"ノード {node.id}（{node.kind}）に{what}の名前がありません"]
    if name not in registered:
        return [f"ノード {node.id} の{what} {name} が登録されていません"]
    return []


def check_reachability(graph: Graph) -> list[str]:
    """入口から全ノードに行けるか、全ノードから終わりに行けるか。"""
    forward = reachable_from(graph, graph.entry, reverse=False)
    backward: set[str] = set()
    for node in graph.nodes:
        if node.kind == "end":
            backward |= reachable_from(graph, node.id, reverse=True)

    problems = []
    for node in graph.nodes:
        if node.id not in forward:
            problems.append(f"ノード {node.id} には入口からたどり着けません")
        if node.id not in backward:
            problems.append(f"ノード {node.id} からは終わりにたどり着けません")
    return problems


def reachable_from(graph: Graph, start_id: str, reverse: bool) -> set[str]:
    visited = {start_id}
    stack = [start_id]
    while stack:
        current = stack.pop()
        for edge in graph.edges:
            here, there = (edge.target, edge.source) if reverse else (edge.source, edge.target)
            if here == current and there not in visited:
                visited.add(there)
                stack.append(there)
    return visited
