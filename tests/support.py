"""テストで共通に使う、小さな本の形のグラフ、偽物のエージェントと時計。"""

from datetime import UTC, datetime, timedelta

from textbook_creator.workflow.model import Edge, Graph, Node, NodeResult, Registry, Role
from textbook_creator.workflow.runtime import RateLimited


class FakeAgent:
    """台本どおりの札を返すエージェント。RateLimited を投げることもできる。"""

    def __init__(self, script: dict[str, list]) -> None:
        self.script = {role: list(steps) for role, steps in script.items()}
        self.calls: list[tuple[str, dict]] = []

    async def __call__(self, node_context, role: Role) -> NodeResult:
        self.calls.append((role.name, dict(node_context.context)))
        step = self.script[role.name].pop(0)
        if isinstance(step, Exception):
            raise step
        return step if isinstance(step, NodeResult) else NodeResult(outcome=step)

    def preflight(self, registry, graph_names) -> list[str]:
        return []


class FakeClock:
    def __init__(self) -> None:
        self.now = datetime(2026, 11, 7, 1, 0, tzinfo=UTC)
        self.slept: list[float] = []

    def __call__(self) -> datetime:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += timedelta(seconds=seconds)


def book_registry() -> Registry:
    """本（章を選ぶ → 章の試行 → 記録）と章（書く → 関門 → 周が残れば戻る）。"""
    registry = Registry()
    chapters = {"todo": ["ch01", "ch02"], "done": []}

    @registry.function()
    def pick_chapter(node_context):
        if not chapters["todo"]:
            return "none_left"
        return NodeResult("found", updates={"chapter_id": chapters["todo"][0]})

    @registry.function()
    def record_result(node_context):
        chapter = chapters["todo"].pop(0)
        chapters["done"].append((chapter, node_context.context.get("gate_note")))
        return "recorded"

    @registry.function()
    def prepare_round(node_context):
        return NodeResult("ready", updates={"round": node_context.context.get("round", 0) + 1})

    gate_script: list[str] = []
    registry.gate_script = gate_script  # テストから札を差し込む

    @registry.function()
    def gate(node_context):
        outcome = gate_script.pop(0) if gate_script else "passed"
        return NodeResult(
            outcome, updates={"gate_note": f"{outcome}@{node_context.context['round']}"}
        )

    @registry.condition()
    def rounds_left(context):
        return context["round"] < 2

    registry.add_role(Role("writer", ("Read",), prompt=lambda node_context: "書く"))
    registry.add_graph(
        Graph(
            name="chapter",
            version="1",
            entry="prepare_round",
            own_trace=True,  # 章の 1 試行を 1 つのトレースにする（#348）
            nodes=(
                Node("prepare_round", "function", ("ready",), function="prepare_round"),
                Node("writer", "agent", ("done", "error"), role="writer"),
                Node("gate", "function", ("passed", "failed"), function="gate"),
                Node("passed", "end"),
                Node("failed", "end"),
            ),
            edges=(
                Edge("prepare_round", "ready", "writer"),
                Edge("writer", "done", "gate"),
                Edge("writer", "error", "failed"),
                Edge("gate", "passed", "passed"),
                Edge("gate", "failed", "prepare_round", when="rounds_left"),
                Edge("gate", "failed", "failed"),
            ),
        )
    )
    registry.add_graph(
        Graph(
            name="book",
            version="1",
            entry="pick_chapter",
            nodes=(
                Node(
                    "pick_chapter",
                    "function",
                    ("found", "none_left"),
                    function="pick_chapter",
                ),
                Node(
                    "chapter_attempt",
                    "subgraph",
                    ("passed", "failed"),
                    subgraph="chapter",
                    exports=("gate_note",),
                ),
                Node("record_result", "function", ("recorded",), function="record_result"),
                Node("completed", "end"),
            ),
            edges=(
                Edge("pick_chapter", "found", "chapter_attempt"),
                Edge("pick_chapter", "none_left", "completed"),
                Edge("chapter_attempt", "*", "record_result"),
                Edge("record_result", "recorded", "pick_chapter"),
            ),
        )
    )
    registry.domain_view = lambda: {
        "columns": ["chapter", "note"],
        "rows": [list(item) for item in chapters["done"]],
    }
    registry.chapters = chapters
    return registry


def rate_limited(
    resets_in_seconds: int | None, now: datetime, limit_type: str = "five_hour"
) -> RateLimited:
    resets_at = None if resets_in_seconds is None else int(now.timestamp()) + resets_in_seconds
    return RateLimited("limit", resets_at=resets_at, limit_type=limit_type)
