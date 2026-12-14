"""本ごとに「動かしたいか、止めたいか」を持ち、ループのプロセスを起こし・止め・起こし直す。

- 状態は <本>/runs/control.json に持つ（サーバーを再起動しても残る）
- running：ループのプロセスがいなければ起こす。終わっていない実行があれば daemon
  （続きから）、新しく始めるよう頼まれていれば run（新しい実行）
- restart：道具を更新したあと、動いているループをノードの切れ目で止め、新しいコードで続きから
  動かす（停止ファイルを置き、プロセスがいなくなったら daemon で起こし直す）
- graph：いま見ているグラフ。Start のときに本の状態で決めて覚えておき、そのグラフの実行だけを見る。
  実行が終わったら、計画 → 実行 → 仕上げ と Start を待たずに次のグラフを始め、覚え直す
  （修正のフェーズに入ったら止まる。#41）
- stopped：停止ファイルを置く（ループはノードの切れ目で止まる）
- idle：何もしない（実行が終わった・失敗したあと）。ただし実行が終わったあとに、素材待ちの章の
  素材が置かれたら、新しい実行を始めて後回しにした章を書く。仕上げた本で、採用した
  修正項目があれば、修正（revise）の新しい実行を始める
  （book.json の auto_revise が false の本は始めない）
本を消すときは、フォルダを消さずにごみ箱に移す（BookCatalog.move_to_trash）。動いている本は消さない。
見回り・Start・Stop・Restart・消すことは同じロック（lock）で囲み、ロックを取ったあとに本がまだ
あるかを確かめる。見回りが一覧を取ったあとに本が消えても、control.json を書いて本のフォルダを
作り直さないため。
ループのプロセスを起こす・生きているかを見る・コードの更新時刻を見るのは
LoopLauncher（domain/ports.py。本物は adapters/process）、本の一覧は BookCatalog に任せる。
ここは「いつ何をするか」だけを決める。
"""

import asyncio
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from evertome.common.files import now_iso, read_json, write_json_atomic
from evertome.common.timing import StepTimer
from evertome.generation.application.app import (
    FINISH_GRAPH,
    PHASE_LABELS,
    PLAN_GRAPH,
    REVISE_GRAPH,
    WRITE_GRAPH,
    has_revision_work,
    next_graph,
)
from evertome.generation.application.assets import waiting_chapters_ready
from evertome.generation.application.loops import RESUMABLE
from evertome.generation.application.revisions import import_set_aside_chapters
from evertome.generation.application.services import BookServices, settings_of
from evertome.generation.domain.book import Book
from evertome.generation.domain.ports import BookCatalog, LoopLauncher
from evertome.workflow.runtime.reader import shared_reader

logger = logging.getLogger(__name__)

Desired = Literal["running", "stopped", "idle"]
RESPAWN_SECONDS = 60  # 落ちたあと、起こし直すまでに空ける時間
# 止めずに続けて動かすフェーズ（ここを抜けたら修正のフェーズ。#41）
CHAINED = (PLAN_GRAPH, WRITE_GRAPH, FINISH_GRAPH)

# 本を消せないときの理由（画面にそのまま出す）
LOOP_ALIVE = "ループが動いています。Stop で止めて、止まってから消してください"
TOLD_TO_RUN = "Start で動かす指示になっています。Stop を押してから消してください"
INTAKE_THINKING = "要件定義のエージェントが考えている途中です。答え終わってから消してください"
CHAT_THINKING = "チャットのエージェントが考えている途中です。答え終わってから消してください"


class BookBusyError(Exception):
    """動いている本を、消そうとした・公開しようとした。"""


class BookMissingError(Exception):
    """もう消した本（フォルダがない）を操作しようとした。"""


@dataclass
class BookStatus:
    desired: Desired
    alive: bool
    pid: int | None
    latest_run: dict[str, Any] | None
    graph: str  # 見ているグラフ（最後に Start したもの）
    next_graph: str  # 次に Start したら始まるグラフ
    design_version: str | None = None  # 確定したいちばん新しい設計書のバージョン（v001 など）
    # 動いているループが、起こしたあとに更新したコードより古いコードで動いているか
    code_outdated: bool = False
    restarting: bool = False  # 新しいコードで続きから動かすため、止めている途中
    message: str = ""
    message_code: str | None = None  # 画面が言い直すための code と値（#466）
    message_values: dict[str, str] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        latest = self.latest_run
        return {
            "desired": self.desired,
            "alive": self.alive,
            "pid": self.pid,
            "latest_run": None
            if latest is None
            else {
                **{
                    key: latest.get(key)
                    for key in (
                        "run_id",
                        "graph",
                        "status",
                        "started_at",
                        "updated_at",
                        "wait_until",
                        "wait_reason",
                        "wait_code",
                        "outcome",
                        "graph_label",
                        "outcome_label",
                        "error",
                    )
                },
                # #471 より前の記録には鍵がない（#481）
                "wait_values": latest.get("wait_values") or {},
            },
            "graph": self.graph,
            "graph_label": PHASE_LABELS.get(self.graph, self.graph),
            "next_graph": self.next_graph,
            "next_graph_label": PHASE_LABELS.get(self.next_graph, self.next_graph),
            "design_version": self.design_version,
            "code_outdated": self.code_outdated,
            "restarting": self.restarting,
            "message": self.message,
            "message_code": self.message_code,
            "message_values": self.message_values,
        }


# 見回りが control.json に残す知らせ（日本語の文の型）。画面は code と値から言い直す（#466）。
# phase・following はグラフの ID（文では PHASE_LABELS の名前にする）
MESSAGES: dict[str, str] = {
    "restarting": "新しいコードで続きから動かすため、ノードの切れ目で止めています",
    "assets_placed": "素材が置かれたので、後回しにした章を書く実行を始めました",
    "revisions_waiting": "採用した修正項目を直す実行を始めました",
    "new_run": "新しい実行を始めました",
    "resumed_new_code": "新しいコードで続きから動かしました",
    "resumed": "続きから動かしました",
    "phase_continues": "{phase}が終わったので、{following}を始めました",
    "phase_finished": "{phase}が終わりました",
    "phase_failed": "{phase}が失敗しました",
}


def said(code: str, **values: str) -> dict[str, Any]:
    """知らせ 1 つ：日本語の文と、その code と値（save_state に渡す）。"""
    names = {key: PHASE_LABELS.get(value, value) for key, value in values.items()}
    return {
        "message": MESSAGES[code].format(**names),
        "message_code": code,
        "message_values": values,
    }


class Supervisor:
    def __init__(
        self,
        catalog: BookCatalog,
        launcher: LoopLauncher,
        open_book: Callable[[Path], BookServices],
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.catalog = catalog
        self.launcher = launcher
        # 本のフォルダから保存の置き場を組み立てる関数（entrypoints/bootstrap.py の open_book）
        self.open_book = open_book
        self.clock = clock
        # 見回り（イベントループ）と、画面の操作（スレッド）が同じ本を同時に触らないためのロック。
        # start が tick_book を呼ぶので、同じスレッドからは何度でも取れる RLock にする
        self.lock = threading.RLock()

    # ---- 状態のファイル --------------------------------------------------------

    @staticmethod
    def load_state(book: Book) -> dict[str, Any]:
        return read_json(book.paths.control_path) or {"desired": "idle"}

    def save_state(self, book: Book, **changes: Any) -> dict[str, Any]:
        """control.json を書き換える。message を変えるときは said() で code と値も一緒に渡す。"""
        state = {**self.load_state(book), **changes, "updated_at": now_iso()}
        write_json_atomic(book.paths.control_path, state)
        return state

    # ---- 操作 ---------------------------------------------------------------

    def start(self, book: Book, fresh: bool = False, graph: str | None = None) -> BookStatus:
        """動かしたい。fresh なら、終わっていない実行があっても新しい実行を始める。

        graph がなければ、本の状態で決める（設計書がなければ計画、あれば実行）。
        """
        with self.lock:
            self.ensure_present(book)
            return self.start_locked(book, fresh, graph)

    def start_locked(self, book: Book, fresh: bool, graph: str | None) -> BookStatus:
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
        with self.lock:
            self.ensure_present(book)
            return self.restart_locked(book)

    def restart_locked(self, book: Book) -> BookStatus:
        if self.live_pid(book) is None:
            return self.start_locked(book, fresh=False, graph=None)
        stop_file = book.paths.stop_file
        stop_file.parent.mkdir(parents=True, exist_ok=True)
        stop_file.touch()
        self.save_state(
            book,
            desired="running",
            restart=True,
            last_spawn=0,
            **said("restarting"),
        )
        return self.status(book)

    def stop(self, book: Book) -> BookStatus:
        with self.lock:
            self.ensure_present(book)
            stop_file = book.paths.stop_file
            stop_file.parent.mkdir(parents=True, exist_ok=True)
            stop_file.touch()
            self.save_state(book, desired="stopped", fresh=False, restart=False)
            return self.status(book)

    def move_to_trash(self, book: Book) -> Path:
        """本をごみ箱に移し、移した先を返す。動いている本は BookBusyError で断る。"""
        with self.lock:
            self.ensure_present(book)
            reason = self.busy_reason(book)
            if reason is not None:
                raise BookBusyError(reason)
            return self.catalog.move_to_trash(book)

    def change_id(self, book: Book, new_id: str) -> Book:
        """本の ID（フォルダ名）を移す（#207）。動いている本は BookBusyError で断る。

        見回り・Start と同じロックの中で移すので、移している途中でループが起きることはない。
        """
        with self.lock:
            self.ensure_present(book)
            reason = self.busy_reason(book)
            if reason is not None:
                raise BookBusyError(f"{reason.split('。')[0]}。止まってから移してください")
            return self.catalog.change_id(book, new_id)

    def run_while_idle(
        self, book: Book, action: Callable[[], None], timer: StepTimer | None = None
    ) -> bool:
        """ループが動いていなければ、見回りのロックの中で action を呼んで True を返す。

        動いている（または動かす指示になっている）本では、何もせずに False を返す。待たせも、
        止めもしない。公開は、そのときは最後に記録した本のバージョンから作る（#318）。
        timer があれば、ロックを待った秒数をそこに足す（#312）。
        """
        timer = timer or StepTimer()
        with timer.step("見回りのロックを待つ"):
            self.lock.acquire()
        try:
            self.ensure_present(book)
            if self.live_pid(book) is not None or self.load_state(book)["desired"] == "running":
                return False
            action()
            return True
        finally:
            self.lock.release()

    def busy_reason(self, book: Book) -> str | None:
        """本を消せない理由。消してよければ None。"""
        if self.live_pid(book) is not None:
            return LOOP_ALIVE
        if self.load_state(book)["desired"] == "running":
            return TOLD_TO_RUN
        services = self.open_book(book.root)
        if services.intake.busy_path.exists():
            return INTAKE_THINKING
        if services.chat.busy_path.exists():
            return CHAT_THINKING
        return None

    @staticmethod
    def present(book: Book) -> bool:
        return book.paths.meta_path.exists()

    def ensure_present(self, book: Book) -> None:
        if not self.present(book):
            raise BookMissingError(f"本がありません：{book.id}")

    def status(self, book: Book) -> BookStatus:
        state = self.load_state(book)
        pid = self.live_pid(book)
        services = self.open_book(book.root)
        upcoming = next_graph(services)
        graph = self.watched_graph(state, upcoming)
        return BookStatus(
            desired=state["desired"],
            alive=pid is not None,
            pid=pid,
            latest_run=self.latest_run(book.paths.runs_dir, graph),
            graph=graph,
            next_graph=upcoming,
            design_version=versions[-1].stem
            if (versions := services.files.design_versions())
            else None,
            code_outdated=pid is not None and self.started_before_code_change(book),
            restarting=pid is not None and bool(state.get("restart")),
            message=state.get("message", ""),
            message_code=state.get("message_code"),
            message_values=state.get("message_values") or {},
        )

    def started_before_code_change(self, book: Book) -> bool:
        """ループのプロセスが動き始めた時刻（LOCK を書いた時刻）より、コードが新しいか。"""
        try:
            started = (book.paths.runs_dir / "LOCK").stat().st_mtime
        except FileNotFoundError:
            return False
        return self.code_changed_since(started)

    def code_changed_since(self, moment: float) -> bool:
        """moment（時刻）より、パッケージのコードが新しいか。画面のサーバーも、自分が古いかをこれで見る。"""
        return self.launcher.newest_code_time() > moment

    @staticmethod
    def watched_graph(state: dict[str, Any], upcoming: str) -> str:
        """見るグラフ：最後に Start したもの。まだ Start していなければ、次に始まるもの。"""
        return state.get("graph") or upcoming

    # ---- 見回り ---------------------------------------------------------------

    async def run_forever(self, interval: float = 5.0) -> None:
        # 見回りはディスクを読む同期の処理なので、別のスレッドで動かす。
        # 要求を受ける流れ（イベントループ）で動かすと、そのあいだ画面の要求が待たされる（#294）
        while True:
            await asyncio.to_thread(self.tick_once)
            await asyncio.sleep(interval)

    def tick_once(self) -> None:
        self.tick_books(self.catalog.books())

    def tick_books(self, books: list[Book]) -> None:
        """一覧の本を 1 冊ずつ見回る。一覧を取ったあとに消えた本は飛ばす。"""
        for book in books:
            with self.lock:
                if not self.present(book):
                    continue
                try:
                    self.tick_book(book)
                except Exception:  # ひとつの本の誤りで、ほかの本の見回りを止めない
                    logger.exception("見回りに失敗しました：%s", book.id)

    def tick_book(self, book: Book) -> BookStatus:
        with self.lock:
            return self.tick_book_locked(book)

    def tick_book_locked(self, book: Book) -> BookStatus:
        state = self.load_state(book)
        if self.assets_placed_after_finish(book, state):
            self.start(book, fresh=True, graph=WRITE_GRAPH)
            self.save_state(book, **said("assets_placed"))
            state = self.load_state(book)
        elif self.revisions_waiting(book, state):
            self.start(book, fresh=True, graph=REVISE_GRAPH)
            self.save_state(book, **said("revisions_waiting"))
            state = self.load_state(book)
        if state["desired"] == "running" and self.live_pid(book) is None:
            book.paths.stop_file.unlink(missing_ok=True)
            graph = self.watched_graph(state, next_graph(self.open_book(book.root)))
            latest = self.latest_run(book.paths.runs_dir, graph)
            if state.get("fresh") or latest is None:
                self.spawn(book, "run", graph)
                self.save_state(book, fresh=False, restart=False, **said("new_run"))
            elif latest["status"] in RESUMABLE:
                if self.clock() - state.get("last_spawn", 0) >= RESPAWN_SECONDS:
                    self.spawn(book, "daemon", graph)
                    restarted = bool(state.get("restart"))
                    message = said("resumed_new_code" if restarted else "resumed")
                    self.save_state(book, restart=False, **message)
            else:
                upcoming = next_graph(self.open_book(book.root))
                if self.continues_to(latest, graph, upcoming):
                    self.spawn(book, "run", upcoming)
                    self.save_state(
                        book,
                        graph=upcoming,
                        fresh=False,
                        **said("phase_continues", phase=graph, following=upcoming),
                    )
                else:
                    code = "phase_finished" if latest["status"] == "completed" else "phase_failed"
                    self.save_state(book, desired="idle", **said(code, phase=graph))
        return self.status(book)

    @staticmethod
    def continues_to(latest: dict[str, Any], graph: str, upcoming: str) -> bool:
        """終わった実行のあと、Start を待たずに次のフェーズを始めるか（#41）。

        要件定義のあとは、計画 → 実行 → 仕上げ と止めずに続け、修正のフェーズに入ったら止まる
        （修正は、直す項目があるときに revisions_waiting が起こす）。失敗したときと、同じフェーズが
        続くとき（素材待ちの章が残った実行など）は止まる。
        """
        return (
            latest["status"] == "completed"
            and upcoming != graph
            and graph in CHAINED
            and upcoming in CHAINED
        )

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
        services = self.open_book(book.root)
        if not settings_of(services).auto_revise:
            return False
        if next_graph(services) != REVISE_GRAPH:
            return False  # 仕上げる前（ライフサイクル）
        # 要確認で止まった章は、ここで「章を書き直す」項目にする（1 章 1 回。#265）
        import_set_aside_chapters(services)
        if not has_revision_work(services):
            return False  # 直す項目も振り分ける候補もない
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
        pid = self.launcher.spawn(book, subcommand, graph)
        self.save_state(book, last_spawn=self.clock(), pid=pid)

    def live_pid(self, book: Book) -> int | None:
        """動いているループのプロセスの番号。自分で起こしたものか、runs/LOCK に書かれたもの。"""
        pid = self.launcher.child_pid(book)
        if pid is not None:
            return pid
        try:
            pid = int((book.paths.runs_dir / "LOCK").read_text().strip())
        except (FileNotFoundError, ValueError):
            return None
        return pid if self.launcher.alive(pid) else None

    @staticmethod
    def latest_run(runs_dir: Path, graph: str) -> dict[str, Any] | None:
        for run in shared_reader(runs_dir).list_runs():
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
