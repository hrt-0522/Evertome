"""名前で参照されるものの実体。使う側がここに登録する。"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from textbook_creator.workflow.model.graph import Condition, Graph
from textbook_creator.workflow.model.roles import Role

FunctionNode = Callable[..., Any]
DomainView = Callable[[], dict[str, Any]]


@dataclass
class Registry:
    functions: dict[str, FunctionNode] = field(default_factory=dict)
    conditions: dict[str, Condition] = field(default_factory=dict)
    roles: dict[str, Role] = field(default_factory=dict)
    graphs: dict[str, Graph] = field(default_factory=dict)
    # 使う側の状態をダッシュボードに出す表を返す関数（{"columns": [...], "rows": [...]}）
    domain_view: DomainView | None = None

    def add_graph(self, graph: Graph) -> Graph:
        self.graphs[graph.name] = graph
        return graph

    def add_role(self, role: Role) -> Role:
        self.roles[role.name] = role
        return role

    def function(self, name: str | None = None) -> Callable[[FunctionNode], FunctionNode]:
        """関数ノードを登録するデコレーター。"""

        def register(function: FunctionNode) -> FunctionNode:
            self.functions[name or function.__name__] = function
            return function

        return register

    def condition(self, name: str | None = None) -> Callable[[Condition], Condition]:
        """エッジの条件を登録するデコレーター。"""

        def register(condition: Condition) -> Condition:
            self.conditions[name or condition.__name__] = condition
            return condition

        return register

    def describe(self) -> dict[str, Any]:
        """graph.json に書く形（全グラフと全役）。"""
        return {
            "graphs": {name: graph.to_json() for name, graph in self.graphs.items()},
            "roles": {name: role.describe() for name, role in self.roles.items()},
        }
