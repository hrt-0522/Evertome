"""実行器：ノードを動かし、エッジを選び、チェックポイントを書く。

1 ノード終わるたびにチェックポイントを保存するので、止まっても次のノード
（実行中だったノード）から再開できる。待ち・停止・再開は、ここだけが扱う。
"""

import asyncio
import copy
import inspect
import json
import logging
import secrets
import traceback
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from evertome.common.files import now_iso, read_json
from evertome.contracts import telemetry as semconv
from evertome.workflow.model import (
    Graph,
    Node,
    NodeContext,
    NodeResult,
    Registry,
    Role,
    as_node_result,
    select_edge,
    validate_all,
)
from evertome.workflow.model.validation import graphs_in_use
from evertome.workflow.runtime.control import StopControl
from evertome.workflow.runtime.limits import NETWORK, RateLimited, decide_wait
from evertome.workflow.runtime.lock import RunLock
from evertome.workflow.runtime.notify import FileNotifier, Notifier
from evertome.workflow.runtime.run_store import (
    GRAPH_FILE,
    Checkpoint,
    Frame,
    RunRecord,
    RunStore,
)
from evertome.workflow.runtime.settings import RunnerSettings
from evertome.workflow.tracing import Span, Tracer, context_attributes

logger = logging.getLogger(__name__)


class GraphVersionChanged(ValueError):
    """続きから動かそうとした実行と、今のコードのグラフのバージョンが違う（続きからは動かせない）。"""


class AgentExecutor(Protocol):
    """エージェントのノードを 1 回動かすもの。

    本物は evertome.generation.adapters.claude が持つ。
    """

    async def __call__(self, node_context: NodeContext, role: Role) -> NodeResult: ...

    def preflight(self, registry: Registry, graph_names: list[str]) -> list[str]: ...


STATUS_LABELS = {
    "completed": "終わりました",
    "failed": "失敗しました",
    "paused": "一時停止しました",
}


class RunStopped(Exception):
    """停止ファイルかシグナルで止まった。"""


class RunPaused(Exception):
    """利用枠の戻りが遠いので、待たずに止めた。"""


@dataclass
class RunReport:
    run_id: str
    status: str
    outcome: str | None = None
    error: str | None = None


@dataclass
class RunState:
    record: RunRecord
    checkpoint: Checkpoint
    tracer: Tracer
    root_span: Span | None = None
    frame_spans: list[Span] = field(default_factory=list)  # グラフごとのスパン
    subgraph_node_spans: list[Span] = field(default_factory=list)  # 子グラフに入ったノード


Sleep = Callable[[float], Awaitable[None]]
Clock = Callable[[], datetime]


class Runner:
    def __init__(
        self,
        registry: Registry,
        project_root: Path,
        settings: RunnerSettings,
        agent_executor: AgentExecutor | None = None,
        sleep: Sleep = asyncio.sleep,
        clock: Clock = lambda: datetime.now(UTC),
        notifier: Notifier | None = None,
        services: Any = None,
    ) -> None:
        self.registry = registry
        self.project_root = project_root.resolve()
        self.settings = settings
        self.agent_executor = agent_executor
        self.store = RunStore(settings.runs_dir)
        self.control = StopControl(settings.stop_file)
        self.sleep = sleep
        self.clock = clock
        # 渡されなければファイルにだけ残す。macOS の通知は entrypoints/bootstrap.py が組み立てて渡す
        self.notifier = notifier or FileNotifier(settings.runs_dir / "notifications.jsonl")
        # ノードに NodeContext.services として渡すもの（中身は見ない）
        self.services = services

    # ---- 入口 ---------------------------------------------------------------

    async def start(self, graph_name: str, context: dict | None = None) -> RunReport:
        self.preflight(graph_name)
        graph = self.registry.graphs[graph_name]
        run_id = self.store.new_run_id(graph_name)
        if self.settings.prepare_run:
            self.settings.prepare_run(self.store.run_dir(run_id), False)
        started = now_iso()
        record = RunRecord(
            run_id=run_id,
            graph=graph_name,
            graph_version=graph.version,
            status="running",
            started_at=started,
            updated_at=started,
        )
        self.store.save_run(record)
        self.store.save_graph(run_id, {"entry": graph_name, **self.registry.describe()})
        checkpoint = Checkpoint(frames=[Frame(graph_name, graph.entry, dict(context or {}))])
        self.store.save_checkpoint(run_id, checkpoint)
        return await self.execute(record, checkpoint)

    async def resume(self, run_id: str) -> RunReport:
        record = self.store.load_run(run_id)
        if record.status == "completed":
            raise ValueError(f"実行 {run_id} はもう終わっています")
        saved_graphs = (read_json(self.store.run_dir(run_id) / GRAPH_FILE) or {}).get("graphs", {})
        for name in graphs_in_use(self.registry, record.graph):
            saved_version = saved_graphs.get(name, {}).get("version")
            current_version = self.registry.graphs[name].version
            if saved_version != current_version:
                raise GraphVersionChanged(
                    f"グラフ {name} のバージョンが変わっています（{saved_version} → "
                    f"{current_version}）。新しい実行として始めてください"
                )
        self.preflight(record.graph)
        if self.settings.prepare_run:
            self.settings.prepare_run(self.store.run_dir(run_id), True)
        checkpoint = self.store.load_checkpoint(run_id)
        record.status = "running"
        record.error = None
        record.wait_until = None
        record.wait_reason = None
        record.wait_code = None
        record.wait_values = {}
        record.resumed_at.append(now_iso())
        self.store.save_run(record)
        return await self.execute(record, checkpoint)

    def preflight(self, graph_name: str) -> None:
        """動かす前の検査。利用枠を使う前に、定義と設定の誤りで止める。"""
        validate_all(self.registry, graph_name)
        names = graphs_in_use(self.registry, graph_name)
        uses_agents = any(
            node.kind == "agent" for name in names for node in self.registry.graphs[name].nodes
        )
        if uses_agents and self.agent_executor is None:
            raise ValueError("エージェントのノードがあるのに、agent_executor がありません")
        if self.agent_executor is not None:
            problems = self.agent_executor.preflight(self.registry, names)
            if problems:
                raise ValueError("動かす前の検査で止めました：\n" + "\n".join(problems))

    # ---- 実行の外枠 -----------------------------------------------------------

    async def execute(self, record: RunRecord, checkpoint: Checkpoint) -> RunReport:
        run_dir = self.store.run_dir(record.run_id)
        with RunLock(self.settings.runs_dir):
            current_task = asyncio.current_task()
            if current_task is not None:
                self.control.install_signal_handlers(current_task)
            state = RunState(record, checkpoint, Tracer(run_dir, record.run_id))
            try:
                await self.loop(state)
            except (asyncio.CancelledError, RunStopped):
                self.finish(state, "stopped", span_status="interrupted")
            except RunPaused:
                self.finish(state, "paused", span_status="interrupted")
            except Exception as error:  # 定義の誤りや関数ノードの例外
                logger.exception("実行が失敗しました")
                record.error = f"{type(error).__name__}: {error}"
                state.checkpoint.current = None
                self.store.save_checkpoint(record.run_id, state.checkpoint)
                if state.root_span is not None:
                    state.root_span.add_event("exception", {"traceback": traceback.format_exc()})
                self.finish(state, "failed", span_status="error")
        return RunReport(record.run_id, record.status, record.outcome, record.error)

    def finish(self, state: RunState, status: str, span_status: str) -> None:
        record = state.record
        record.status = status  # type: ignore[assignment]
        if status in ("completed", "failed"):
            record.ended_at = now_iso()
        state.tracer.end_all_open(span_status)  # type: ignore[arg-type]
        self.store.save_run(record)
        self.write_domain(record.run_id)
        if status in ("completed", "failed", "paused"):
            detail = record.outcome or record.error or record.wait_reason or ""
            self.notifier.notify(f"{record.graph}：{STATUS_LABELS[status]}", detail, record.run_id)

    # ---- ノードを進める -------------------------------------------------------

    async def loop(self, state: RunState) -> None:
        record, checkpoint, tracer = state.record, state.checkpoint, state.tracer
        state.root_span = tracer.start_span(
            f"invoke_workflow {record.graph}",
            semconv.KIND_RUN,
            attributes={
                semconv.OPERATION_NAME: semconv.OPERATION_WORKFLOW,
                semconv.GRAPH: record.graph,
                "graphloop.run_id": record.run_id,
                "graphloop.resumed": bool(record.resumed_at),
                **self.settings.run_attributes,
            },
        )
        self.open_frame_spans(state)
        self.write_domain(record.run_id)

        while True:
            if checkpoint.step >= self.settings.max_steps:
                raise RuntimeError(f"ステップ数の上限 {self.settings.max_steps} に達しました")
            frame = checkpoint.frames[-1]
            graph = self.registry.graphs[frame.graph]
            node = graph.node(frame.node)

            if node.kind == "end":
                finished = self.leave_graph(state, node)
                if finished:
                    record.outcome = node.id
                    checkpoint.current = None
                    self.store.save_checkpoint(record.run_id, checkpoint)
                    self.finish(state, "completed", span_status="ok")
                    return
            elif node.kind == "subgraph":
                self.enter_subgraph(state, graph, node)
            else:
                node_span = self.start_node_span(state, graph, node, frame)
                result = await self.run_with_waits(state, graph, node, node_span)
                self.complete_node(state, graph, node, result, node_span)

            checkpoint.step += 1
            checkpoint.current = None
            self.store.save_checkpoint(record.run_id, checkpoint)
            self.write_domain(record.run_id)
            if self.control.stop_requested():
                raise RunStopped()

    def open_frame_spans(self, state: RunState) -> None:
        """フレームごとのグラフのスパンを開く（再開のときは積み直す）。"""
        frames = state.checkpoint.frames
        for index, frame in enumerate(frames):
            parent = state.root_span if index == 0 else state.subgraph_node_spans[index - 1]
            state.frame_spans.append(self.start_graph_span(state, frame, parent))
            if index < len(frames) - 1:
                graph = self.registry.graphs[frame.graph]
                node = graph.node(frame.node)
                state.subgraph_node_spans.append(
                    self.start_node_span(state, graph, node, frame, save=False)
                )

    def start_graph_span(self, state: RunState, frame: Frame, parent: Span | None) -> Span:
        """グラフ 1 段のスパン。仕事の単位の段（trace_id のある段）は、新しいトレースの頭にする。"""
        attributes: dict[str, Any] = {
            semconv.OPERATION_NAME: semconv.OPERATION_WORKFLOW,
            semconv.GRAPH: frame.graph,
        }
        if frame.trace_id:
            # 探せるように、単位の名前と、入ったときの文脈（章・試行など）を頭に付ける
            attributes |= {
                semconv.TRACE_UNIT: frame.graph,
                **context_attributes(frame.context, list(self.settings.trace_context_keys)),
            }
        return state.tracer.start_span(
            f"invoke_workflow {frame.graph}",
            semconv.KIND_GRAPH,
            parent=parent,
            attributes=attributes,
            new_trace=frame.trace_id or False,
        )

    def start_node_span(
        self, state: RunState, graph: Graph, node: Node, frame: Frame, save: bool = True
    ) -> Span:
        attributes = {
            semconv.GRAPH: graph.name,
            semconv.NODE: node.id,
            semconv.NODE_KIND: node.kind,
            **context_attributes(frame.context, list(self.settings.trace_context_keys)),
        }
        if node.kind == "agent":
            name, kind = f"invoke_agent {node.role}", semconv.KIND_AGENT
            attributes |= {
                semconv.OPERATION_NAME: semconv.OPERATION_AGENT,
                semconv.PROVIDER_NAME: semconv.PROVIDER_ANTHROPIC,
                semconv.AGENT_NAME: node.role,
            }
        elif node.kind == "subgraph":
            name, kind = f"subgraph {node.subgraph}", semconv.KIND_NODE
        else:
            name, kind = node.id, semconv.KIND_NODE
        span = state.tracer.start_span(
            name, kind, parent=state.frame_spans[-1], attributes=attributes
        )
        if save:
            state.checkpoint.current = {
                "graph": graph.name,
                "node": node.id,
                "span_id": span.span_id,
                "started_at": span.start_time,
            }
            self.store.save_checkpoint(state.record.run_id, state.checkpoint)
        return span

    def enter_subgraph(self, state: RunState, graph: Graph, node: Node) -> None:
        parent_frame = state.checkpoint.frames[-1]
        node_span = self.start_node_span(state, graph, node, parent_frame)
        child = self.registry.graphs[node.subgraph or ""]
        frame = Frame(
            child.name,
            child.entry,
            copy.deepcopy(parent_frame.context),
            trace_id=secrets.token_hex(16) if child.own_trace else None,
        )
        state.subgraph_node_spans.append(node_span)
        state.frame_spans.append(self.start_graph_span(state, frame, node_span))
        state.checkpoint.frames.append(frame)

    def leave_graph(self, state: RunState, end_node: Node) -> bool:
        """終わりのノードに着いた。入口のグラフなら True（実行の終わり）。"""
        checkpoint = state.checkpoint
        finished_frame = checkpoint.frames.pop()
        graph_span = state.frame_spans.pop()
        graph_span.set_attributes({semconv.OUTCOME: end_node.id})
        graph_span.end("ok")
        if not checkpoint.frames:
            return True
        parent_frame = checkpoint.frames[-1]
        parent_graph = self.registry.graphs[parent_frame.graph]
        subgraph_node = parent_graph.node(parent_frame.node)
        node_span = state.subgraph_node_spans.pop()
        exported = {
            key: finished_frame.context[key]
            for key in subgraph_node.exports
            if key in finished_frame.context
        }
        result = NodeResult(outcome=end_node.id, updates=exported)
        self.complete_node(state, parent_graph, subgraph_node, result, node_span)
        return False

    async def run_with_waits(
        self, state: RunState, graph: Graph, node: Node, node_span: Span
    ) -> NodeResult:
        consecutive = 0
        while True:
            try:
                return await self.run_node(state, graph, node, node_span)
            except RateLimited as limited:
                consecutive += 1
                await self.wait_for_limit(state, limited, consecutive, node_span)

    async def run_node(
        self, state: RunState, graph: Graph, node: Node, node_span: Span
    ) -> NodeResult:
        frame = state.checkpoint.frames[-1]
        if self.settings.before_node:
            self.settings.before_node()
        node_context = NodeContext(
            run_id=state.record.run_id,
            graph_name=graph.name,
            node_id=node.id,
            context=copy.deepcopy(frame.context),
            project_root=self.project_root,
            run_dir=self.store.run_dir(state.record.run_id),
            span=node_span,
            services=self.services,
            run_attributes=dict(self.settings.run_attributes),
        )
        if node.kind == "agent":
            assert self.agent_executor is not None
            return await self.agent_executor(node_context, self.registry.roles[node.role or ""])
        value = self.registry.functions[node.function or ""](node_context)
        if inspect.isawaitable(value):
            value = await value
        return as_node_result(value)

    async def wait_for_limit(
        self, state: RunState, limited: RateLimited, consecutive: int, node_span: Span
    ) -> None:
        record = state.record
        decision = decide_wait(self.settings.wait, limited, consecutive, self.clock())
        node_span.add_event(
            semconv.EVENT_RATE_LIMITED,
            {
                "message": str(limited),
                "limit_type": limited.limit_type or "",
                "until": decision.until.isoformat(),
                "action": decision.action,
            },
        )
        record.wait_until = decision.until.isoformat()
        record.wait_reason = decision.reason
        record.wait_code = decision.code
        record.wait_values = dict(decision.values)
        if decision.notify:
            waiting_for = "人の対応" if limited.needs_person else "利用枠の上限"
            if limited.limit_type == NETWORK:
                waiting_for = "ネットにつながらないの"
            self.notifier.notify(
                f"{record.graph}：{waiting_for}で待っています",
                f"{node_span.name} は "
                f"{decision.until.astimezone().strftime('%m/%d %H:%M')} まで待ちます"
                f"（{consecutive} 回目。{decision.reason}）",
                record.run_id,
            )
        if decision.action == "pause":
            raise RunPaused(decision.reason)

        wait_span = state.tracer.start_span(
            "wait rate_limit",
            semconv.KIND_WAIT,
            parent=node_span,
            attributes={
                semconv.WAIT_UNTIL: decision.until.isoformat(),
                semconv.WAIT_LIMIT_TYPE: limited.limit_type or "unknown",
            },
        )
        record.status = "waiting"
        self.store.save_run(record)
        while self.clock() < decision.until:
            if self.control.stop_requested():
                wait_span.end("interrupted")
                raise RunStopped()
            remaining = (decision.until - self.clock()).total_seconds()
            await self.sleep(max(0.0, min(self.settings.wait.poll_seconds, remaining)))
        wait_span.end("ok")
        record.status = "running"
        record.wait_until = None
        record.wait_reason = None
        record.wait_code = None
        record.wait_values = {}
        self.store.save_run(record)

    def complete_node(
        self,
        state: RunState,
        graph: Graph,
        node: Node,
        result: NodeResult,
        node_span: Span,
    ) -> None:
        if result.outcome not in node.outcomes:
            node_span.end("error", error_type="undeclared_outcome")
            raise ValueError(f"ノード {node.id} が宣言していない札 {result.outcome} を返しました")
        frame = state.checkpoint.frames[-1]
        frame.context.update(result.updates)
        edge = select_edge(graph, node.id, result.outcome, frame.context, self.registry.conditions)
        edge_key = f"{graph.name}:{edge.name}"
        state.checkpoint.edge_counts[edge_key] = state.checkpoint.edge_counts.get(edge_key, 0) + 1
        attributes = {
            semconv.OUTCOME: result.outcome,
            semconv.EDGE: edge.name,
            **result.attributes,
        }
        if result.note:
            attributes[semconv.NOTE] = result.note
        if result.note_code:
            attributes[semconv.NOTE_CODE] = result.note_code
            attributes[semconv.NOTE_VALUES] = json.dumps(result.note_values, ensure_ascii=False)
        node_span.set_attributes(attributes)
        node_span.add_event(
            semconv.EVENT_EDGE_TAKEN,
            {"edge": edge.name, "outcome": result.outcome, "label": edge.label},
        )
        status = "error" if result.outcome in self.settings.error_outcomes else "ok"
        node_span.end(status)  # type: ignore[arg-type]
        frame.node = edge.target

    def write_domain(self, run_id: str) -> None:
        if self.registry.domain_view is None:
            return
        try:
            self.store.save_domain(run_id, self.registry.domain_view())
        except Exception:  # 表が作れなくても実行は止めない
            logger.exception("使う側の状態の表を作れませんでした")
