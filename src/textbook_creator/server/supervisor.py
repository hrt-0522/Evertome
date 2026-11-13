"""本ごとに「動かしたいか、止めたいか」を持ち、ループのプロセスを起こし・止め・起こし直す。

- 状態は <本>/runs/control.json に持つ（サーバーを再起動しても残る）
- running：ループのプロセスがいなければ起こす。終わっていない実行があれば daemon
  （続きから）、新しく始めるよう頼まれていれば run（新しい実行）
- restart：道具を更新したあと、動いているループをノードの切れ目で止め、新しいコードで続きから
  動かす（停止ファイルを置き、プロセスがいなくなったら daemon で起こし直す）
- graph：Start で選んだグラフ（計画か実行）。Start のときに本の状態で決めて覚えておき、
  そのグラフの実行だけを見る（計画が終わっても、実行は次の Start まで始めない）
- stopped：停止ファイルを置く（ループはノードの切れ目で止まる）
- idle：何もしない（実行が終わった・失敗したあと）。ただし実行が終わったあとに、素材待ちの章の
  素材が置かれたら、新しい実行を始めて後回しにした章を書く。仕上げて人が完成にした本で、採用した
  修正項目があれば、修正（revise）の新しい実行を始める
  （book.json の auto_revise が false の本は始めない）
ループのプロセスは別のセッション（start_new_session）で起こすので、サーバーが落ちても動き続ける。
"""

import asyncio
import logging
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from textbook_creator.adapters.storage.library import Book, Library
from textbook_creator.application.app import (
    PHASE_LABELS,
    REVISE_GRAPH,
    WRITE_GRAPH,
    has_revision_work,
    next_graph,
)
from textbook_creator.application.assets import waiting_chapters_ready
from textbook_creator.application.loops import RESUMABLE
from textbook_creator.application.services import BookServices
from textbook_creator.common.files import now_iso, read_json, write_json_atomic
from textbook_creator.workflow.runtime.lock import process_alive
from textbook_creator.workflow.runtime.reader import RunReader

logger = logging.getLogger(__name__)

Desired = Literal["running", "stopped", "idle"]
RESPAWN_SECONDS = 60  # 落ちたあと、起こし直すまでに空ける時間
PACKAGE_DIR = Path(__file__).resolve().parents[1]  # textbook_creator のパッケージ


def newest_code_time() -> float:
    """ループが読み込むコードとテーマの、いちばん新しい更新時刻（画面の static は除く）。"""
    newest = 0.0
    for path in PACKAGE_DIR.rglob("*"):
        if "__pycache__" in path.parts or "static" in path.parts or not path.is_file():
            continue
        newest = max(newest, path.stat().st_mtime)
    return newest


CAFFEINATE = Path("/usr/bin/caffeinate")  # macOS：動いているあいだ、スリープさせない


def loop_command(book: Book, subcommand: str, graph: str) -> list[str]:
    """ループのプロセスを起こすコマンド（同じ Python で textbook_creator を動かす）。

    macOS では caffeinate を前に付け、ループが動いているあいだ Mac を眠らせない
    （電源につながっていれば -s でシステムのスリープも防ぐ）。
    """
    command = [sys.executable, "-m", "textbook_creator", "loop", "--book", str(book.root)]
    command += [subcommand, "--graph", graph]
    if CAFFEINATE.exists():
        command = [str(CAFFEINATE), "-is", *command]
    if book.simulate:
        command.append("--simulate")
    return command


@dataclass
class BookStatus:
    desired: Desired
    alive: bool
    pid: int | None
    latest_run: dict[str, Any] | None
    graph: str  # 見ているグラフ（最後に Start したもの）
    next_graph: str  # 次に Start したら始まるグラフ
    design_version: str | None = None  # 確定したいちばん新しい設計書の版（v001 など）
    # 動いているループが、起こしたあとに更新したコードより古いコードで動いているか
    code_outdated: bool = False
    restarting: bool = False  # 新しいコードで続きから動かすため、止めている途中
    message: str = ""

    def to_json(self) -> dict[str, Any]:
        latest = self.latest_run
        return {
            "desired": self.desired,
            "alive": self.alive,
            "pid": self.pid,
            "latest_run": None
            if latest is None
            else {
                key: latest.get(key)
                for key in (
                    "run_id",
                    "graph",
                    "status",
                    "started_at",
                    "updated_at",
                    "wait_until",
                    "wait_reason",
                    "outcome",
                    "graph_label",
                    "outcome_label",
                    "error",
                )
            },
            "graph": self.graph,
            "graph_label": PHASE_LABELS.get(self.graph, self.graph),
            "next_graph": self.next_graph,
            "next_graph_label": PHASE_LABELS.get(self.next_graph, self.next_graph),
            "design_version": self.design_version,
            "code_outdated": self.code_outdated,
            "restarting": self.restarting,
            "message": self.message,
        }


class Supervisor:
    def __init__(
        self,
        library: Library,
        open_book: Callable[[Path], BookServices],
        clock=time.time,
    ) -> None:
        self.library = library
        # 本のフォルダから保存の置き場を組み立てる関数（entrypoints/bootstrap.py の open_book）
        self.open_book = open_book
        self.clock = clock
        self.processes: dict[str, subprocess.Popen] = {}

    # ---- 状態のファイル --------------------------------------------------------

    @staticmethod
    def load_state(book: Book) -> dict[str, Any]:
        return read_json(book.paths.control_path) or {"desired": "idle"}

    def save_state(self, book: Book, **changes: Any) -> dict[str, Any]:
        state = {**self.load_state(book), **changes, "updated_at": now_iso()}
        write_json_atomic(book.paths.control_path, state)
        return state

    # ---- 操作 ---------------------------------------------------------------

    def start(self, book: Book, fresh: bool = False, graph: str | None = None) -> BookStatus:
        """動かしたい。fresh なら、終わっていない実行があっても新しい実行を始める。

        graph がなければ、本の状態で決める（設計書がなければ計画、あれば実行）。
        """
        graph = graph or next_graph(self.open_book(book.root))
        stop_file = book.paths.stop_file
        if fresh and self.live_pid(book) is not None:
            # 動いている実行をノードの切れ目で止めてから、新しい実行を始める
            stop_file.parent.mkdir(parents=True, exist_ok=True)
            stop_file.touch()
        elif not fresh:
            stop_file.unlink(missing_ok=True)  # 止める途中なら、止めるのを取り消す
            latest = self.latest_run(book.paths.runs_dir, graph)
            if latest is not None and latest["status"] == "completed":
                fresh = True  # 終わった実行に続きはない。新しい実行を始める
        # 起こし直しの途中だったなら、その印も消す
        self.save_state(
            book, desired="running", fresh=fresh, last_spawn=0, graph=graph, restart=False
        )
        return self.tick_book(book)

    def restart(self, book: Book) -> BookStatus:
        """新しいコードで続きから動かす。動いていればノードの切れ目で止め、止まったら起こし直す。"""
        if self.live_pid(book) is None:
            return self.start(book)
        stop_file = book.paths.stop_file
        stop_file.parent.mkdir(parents=True, exist_ok=True)
        stop_file.touch()
        self.save_state(
            book,
            desired="running",
            restart=True,
            last_spawn=0,
            message="新しいコードで続きから動かすため、ノードの切れ目で止めています",
        )
        return self.status(book)

    def stop(self, book: Book) -> BookStatus:
        stop_file = book.paths.stop_file
        stop_file.parent.mkdir(parents=True, exist_ok=True)
        stop_file.touch()
        self.save_state(book, desired="stopped", fresh=False, restart=False)
        return self.status(book)

    def status(self, book: Book) -> BookStatus:
        state = self.load_state(book)
        pid = self.live_pid(book)
        upcoming = next_graph(self.open_book(book.root))
        graph = self.watched_graph(state, upcoming)
        return BookStatus(
            desired=state["desired"],
            alive=pid is not None,
            pid=pid,
            latest_run=self.latest_run(book.paths.runs_dir, graph),
            graph=graph,
            next_graph=upcoming,
            design_version=versions[-1].stem
            if (versions := book.paths.design_versions())
            else None,
            code_outdated=pid is not None and self.started_before_code_change(book),
            restarting=pid is not None and bool(state.get("restart")),
            message=state.get("message", ""),
        )

    @staticmethod
    def started_before_code_change(book: Book) -> bool:
        """ループのプロセスが動き始めた時刻（LOCK を書いた時刻）より、コードが新しいか。"""
        try:
            started = (book.paths.runs_dir / "LOCK").stat().st_mtime
        except FileNotFoundError:
            return False
        return newest_code_time() > started

    @staticmethod
    def watched_graph(state: dict[str, Any], upcoming: str) -> str:
        """見るグラフ：最後に Start したもの。まだ Start していなければ、次に始まるもの。"""
        return state.get("graph") or upcoming

    # ---- 見回り ---------------------------------------------------------------

    async def run_forever(self, interval: float = 5.0) -> None:
        while True:
            for book in self.library.books():
                try:
                    self.tick_book(book)
                except Exception:  # ひとつの本の誤りで、ほかの本の見回りを止めない
                    logger.exception("見回りに失敗しました：%s", book.id)
            await asyncio.sleep(interval)

    def tick_book(self, book: Book) -> BookStatus:
        self.reap(book)
        state = self.load_state(book)
        if self.assets_placed_after_finish(book, state):
            self.start(book, fresh=True, graph=WRITE_GRAPH)
            self.save_state(
                book, message="素材が置かれたので、後回しにした章を書く実行を始めました"
            )
            state = self.load_state(book)
        elif self.revisions_waiting(book, state):
            self.start(book, fresh=True, graph=REVISE_GRAPH)
            self.save_state(book, message="採用した修正項目を直す実行を始めました")
            state = self.load_state(book)
        if state["desired"] == "running" and self.live_pid(book) is None:
            book.paths.stop_file.unlink(missing_ok=True)
            graph = self.watched_graph(state, next_graph(self.open_book(book.root)))
            latest = self.latest_run(book.paths.runs_dir, graph)
            if state.get("fresh") or latest is None:
                self.spawn(book, "run", graph)
                self.save_state(book, fresh=False, restart=False, message="新しい実行を始めました")
            elif latest["status"] in RESUMABLE:
                if self.clock() - state.get("last_spawn", 0) >= RESPAWN_SECONDS:
                    self.spawn(book, "daemon", graph)
                    restarted = bool(state.get("restart"))
                    message = (
                        "新しいコードで続きから動かしました"
                        if restarted
                        else "続きから動かしました"
                    )
                    self.save_state(book, restart=False, message=message)
            else:
                label = "終わりました" if latest["status"] == "completed" else "失敗しました"
                phase = PHASE_LABELS.get(graph, graph)
                self.save_state(book, desired="idle", message=f"{phase}が{label}")
        return self.status(book)

    def assets_placed_after_finish(self, book: Book, state: dict[str, Any]) -> bool:
        """実行が終わって何もしていないときに、素材待ちの章の素材が置かれたか。"""
        if state["desired"] != "idle" or state.get("graph") != WRITE_GRAPH:
            return False
        if self.live_pid(book) is not None:
            return False
        latest = self.latest_run(book.paths.runs_dir, WRITE_GRAPH)
        if latest is None or latest["status"] != "completed":
            return False
        return bool(waiting_chapters_ready(self.open_book(book.root)))

    def revisions_waiting(self, book: Book, state: dict[str, Any]) -> bool:
        """何もしていないときに、自動で直す項目があるか。

        前の修正の実行が失敗していたら、そのあとに項目が採用されるまで起こさない
        （同じ失敗を繰り返して利用枠を使い続けないため）。
        """
        if state["desired"] != "idle" or self.live_pid(book) is not None:
            return False
        if not (read_json(book.paths.meta_path) or {}).get("auto_revise", True):
            return False
        services = self.open_book(book.root)
        if next_graph(services) != REVISE_GRAPH or not has_revision_work(services):
            return False  # 完成にする前（ライフサイクル）か、直す項目も振り分ける候補もない
        latest = self.latest_run(book.paths.runs_dir, REVISE_GRAPH)
        if latest is None or latest["status"] == "completed":
            return True
        if latest["status"] in RESUMABLE:
            return False  # 止めた・待っている実行は、人の Start か見回りの続きに任せる
        store = self.open_book(book.root).revisions
        waiting = [item for item in store.items() if item.status == "accepted"] + store.unjudged()
        newest = max((item.updated_at for item in waiting), default="")
        return newest > str(latest.get("started_at", ""))

    def spawn(self, book: Book, subcommand: str, graph: str) -> None:
        runs_dir = book.paths.runs_dir
        runs_dir.mkdir(parents=True, exist_ok=True)
        log = (runs_dir / "loop.log").open("a", encoding="utf-8")
        log.write(f"\n===== {now_iso()} {subcommand} {graph} =====\n")
        log.flush()
        process = subprocess.Popen(
            loop_command(book, subcommand, graph),
            cwd=book.root,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        self.processes[book.id] = process
        self.save_state(book, last_spawn=self.clock(), pid=process.pid)
        logger.info("%s：%s を起こしました（プロセス %s）", book.id, subcommand, process.pid)

    def reap(self, book: Book) -> None:
        process = self.processes.get(book.id)
        if process is not None and process.poll() is not None:
            del self.processes[book.id]

    def live_pid(self, book: Book) -> int | None:
        process = self.processes.get(book.id)
        if process is not None and process.poll() is None:
            return process.pid
        try:
            pid = int((book.paths.runs_dir / "LOCK").read_text().strip())
        except (FileNotFoundError, ValueError):
            return None
        return pid if process_alive(pid) else None

    @staticmethod
    def latest_run(runs_dir: Path, graph: str) -> dict[str, Any] | None:
        for run in RunReader(runs_dir).list_runs():
            if run.get("graph") == graph:
                return {**run, **graph_labels(runs_dir / run["run_id"], run)}
        return None


def graph_labels(run_dir: Path, run: dict[str, Any]) -> dict[str, str]:
    """画面に出す名前：グラフの名前と、終わったノード（end）の名前。"""
    definition = read_json(run_dir / "graph.json") or {}
    graph = definition.get("graphs", {}).get(run.get("graph"), {})
    labels = {node["id"]: node.get("label") for node in graph.get("nodes", [])}
    outcome = run.get("outcome")
    return {
        "graph_label": graph.get("label") or run.get("graph", ""),
        "outcome_label": (labels.get(outcome) or outcome or "") if outcome else "",
    }
