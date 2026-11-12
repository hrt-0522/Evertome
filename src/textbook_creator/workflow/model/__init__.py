"""グラフの模型：ノード、エッジ、役、登録簿、結果。実行の仕組みには依存しない。"""

from textbook_creator.workflow.model.graph import (
    ANY_OUTCOME,
    Condition,
    Context,
    Edge,
    Graph,
    Node,
    NoMatchingEdgeError,
    select_edge,
)
from textbook_creator.workflow.model.registry import Registry
from textbook_creator.workflow.model.results import NodeContext, NodeResult, as_node_result
from textbook_creator.workflow.model.roles import Role
from textbook_creator.workflow.model.validation import GraphDefinitionError, validate, validate_all

__all__ = [
    "ANY_OUTCOME",
    "Condition",
    "Context",
    "Edge",
    "Graph",
    "GraphDefinitionError",
    "Node",
    "NoMatchingEdgeError",
    "NodeContext",
    "NodeResult",
    "Registry",
    "Role",
    "as_node_result",
    "select_edge",
    "validate",
    "validate_all",
]
