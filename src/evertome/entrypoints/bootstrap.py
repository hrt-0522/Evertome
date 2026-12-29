"""部品の組み立て。外部とつながる実装（adapters）を、内側の約束に差し込むのはここだけにする。

- エージェントを動かす口：本物は Claude Agent SDK、作り物で動かすときは adapters/fake のセッション
- 通知：ファイルに残す通知に、macOS なら通知センターを足す
- 本 1 冊ぶんの保存の置き場・書き出し・対話の口（open_book）：ノードには Runner から
  NodeContext.services として、画面のサーバーとコマンドには関数として渡す
- 見回り（make_supervisor）：本の一覧と、ループのプロセスを起こす口（adapters/process）を差し込む
- 公開（make_delivery）：本のサイトを公開用リポジトリに git で置く口・成果物の置き場・配布の
  記録（配布の基盤の delivery/adapters。#74・#319）
- 控えのリポジトリ（make_backup_repositories）：本の控えを送る非公開リポジトリを Mac の gh で
  作る口（adapters/versioning/github_repositories.py。#100）
- ログイン（make_login）：エージェントが使うアプリ専用のログイン（adapters/claude/login.py）。
  エージェントを動かす口（run_session）は、いつもこのログインで claude を起こす
"""

from dataclasses import replace
from pathlib import Path
from typing import Any

from claude_agent_sdk import ClaudeAgentOptions

from evertome.common.file_lock import FileStateLock
from evertome.delivery.adapters.reading_room import ReadingRoomPublisher
from evertome.delivery.adapters.release_store import FileReleaseStore, JsonlDeploymentLedger
from evertome.delivery.application.deployments import Delivery
from evertome.entrypoints.evaluating import Evaluations
from evertome.entrypoints.source_runtime import BookDialog, SourceRun
from evertome.evaluation.adapters.duckdb_queries import ScoreQueries
from evertome.evaluation.adapters.run_store import JsonlRunStore
from evertome.generation.adapters.auth.browser_login import make_browser_login
from evertome.generation.adapters.auth.oidc import make_verifier
from evertome.generation.adapters.claude import AgentNodeExecutor
from evertome.generation.adapters.claude.dialog import ClaudeDialog
from evertome.generation.adapters.claude.login import AppLogin
from evertome.generation.adapters.codex.executor import RoutedExecutor
from evertome.generation.adapters.fake.rendering import SimulatedRenderer
from evertome.generation.adapters.fake.session import SimulatedSession
from evertome.generation.adapters.notify import default_notifier
from evertome.generation.adapters.process.launcher import ProcessLauncher
from evertome.generation.adapters.rendering.browser import BrowserRenderer
from evertome.generation.adapters.rendering.lab_runtime import lab_file as lab_file
from evertome.generation.adapters.rendering.video import build_video
from evertome.generation.adapters.storage.audit import AuditFile
from evertome.generation.adapters.storage.book_files import BookFileStore
from evertome.generation.adapters.storage.book_meta import BookMetaFile
from evertome.generation.adapters.storage.changes import BookChangeProbe
from evertome.generation.adapters.storage.config_versions import ConfigVersionFiles
from evertome.generation.adapters.storage.conversations import ChatStore, IntakeStore
from evertome.generation.adapters.storage.finish import FinishFile
from evertome.generation.adapters.storage.job_queue import FileJobQueue
from evertome.generation.adapters.storage.jobs import JobStore
from evertome.generation.adapters.storage.ledger import LedgerFile
from evertome.generation.adapters.storage.link_visits import LinkVisitLog
from evertome.generation.adapters.storage.plan import PlanStore
from evertome.generation.adapters.storage.progress import (
    ChapterRounds,
    FinishSnapshot,
    ProgressStore,
    RevisionRounds,
)
from evertome.generation.adapters.storage.resources import ResourceStore
from evertome.generation.adapters.storage.revisions import RevisionFile
from evertome.generation.adapters.versioning.git_versioning import GitBookVersioning
from evertome.generation.adapters.versioning.github_repositories import GhBackupRepositories
from evertome.generation.application.app import make_app
from evertome.generation.application.loops import DomainApp, SimulatedRequest
from evertome.generation.application.records import Finishing, Ledger, Revisions
from evertome.generation.application.services import BookServices, settings_of
from evertome.generation.application.supervisor import Supervisor
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.models import resolve_models
from evertome.generation.domain.ports import (
    AgentLogin,
    BackupRepositories,
    BookCatalog,
    Renderer,
)
from evertome.workflow.runtime import Runner


class BookRenderer:
    """本ごとに、本物か作り物の書き出しを選ぶ。作り物の本（book.json の simulate）は道具を使わない。

    呼ばれるたびに book.json を読む
    （実行の途中で作り物かどうかが変わっても、次の書き出しから従う）。
    """

    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths
        self._browsers: dict[bool, Renderer] = {}

    def chosen(self) -> Renderer:
        meta = BookMetaFile(self.paths.meta_path).read()
        if meta and meta.simulate:
            return SimulatedRenderer()
        offline = bool(meta and meta.sources is not None)
        if offline not in self._browsers:
            self._browsers[offline] = BrowserRenderer(offline=offline)
        return self._browsers[offline]

    def probe_learning(
        self, paths: BookPaths, chapter: str, cases: list[dict[str, Any]]
    ) -> dict[str, Any]:
        return self.chosen().probe_learning(paths, chapter, cases)

    def probe_stages(
        self, paths: BookPaths, chapter: str, cases: list[dict[str, Any]], pictures: Path | None
    ) -> list[str]:
        return self.chosen().probe_stages(paths, chapter, cases, pictures)

    def verify_programs(self, worker: str, examples: list[dict[str, Any]]) -> list[str]:
        return self.chosen().verify_programs(worker, examples)

    def run_versions(
        self, versions: list[str], policy: str, examples: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        return self.chosen().run_versions(versions, policy, examples)

    def build_stylesheet(self, paths: BookPaths) -> list[str]:
        return self.chosen().build_stylesheet(paths)

    def render_figures(self, paths: BookPaths, sources: list[Path]) -> list[str]:
        return self.chosen().render_figures(paths, sources)


def open_book(root: Path) -> BookServices:
    """本のフォルダ 1 つぶんの保存の置き場と書き出しを組み立てる。

    book.json の site_frozen（書き出しの置き場が変わる）は、ここで 1 回だけ読んで BookPaths に渡す。
    application は BookPaths を作り直さず services.paths を使う（#242）。
    """
    meta = BookMetaFile(BookPaths(root).meta_path)
    current = meta.read()
    paths = BookPaths(root, site_frozen=bool(current and current.site_frozen))
    progress = ProgressStore(paths)
    # 台帳・修正項目・仕上げの状態・book.json は、同じ 1 つのロックで書き換える
    # （同じ本ならプロセスの中で共有）
    lock = FileStateLock.for_path(paths.state_lock_path)
    return BookServices(
        paths=paths,
        meta=BookMetaFile(paths.meta_path, lock),
        files=BookFileStore(paths),
        plan=PlanStore(paths),
        progress=progress,
        chapter_rounds=ChapterRounds(paths),
        intake=IntakeStore(paths.requirements_dir),
        resources=ResourceStore(paths.requirements_dir),
        chat=ChatStore(paths),
        ledger=Ledger(LedgerFile(paths), lock),
        revisions=Revisions(RevisionFile(paths), lock),
        finish=Finishing(FinishFile(paths), progress, lock),
        video_builder=build_video,
        renderer=BookRenderer(paths),
        finish_snapshot=FinishSnapshot(paths),
        revision_rounds=lambda pages: RevisionRounds(paths, pages),
        lock=lock,
        dialog=BookDialog(paths),
        versioning=GitBookVersioning(paths),
        link_visits=LinkVisitLog(paths),
        jobs=JobStore(paths),
        changes=BookChangeProbe(paths),
        # 本をまたいで共有（books/.config-versions/。#512）
        config_versions=ConfigVersionFiles(root.parent / ".config-versions"),
    )


def make_access(books_dir: Path) -> dict[str, Any]:
    """アクセストークンを確かめる口・書き換える操作の記録・外から開いた画面のログイン
    （create_app の verifier・audit・browser_login。#151・#283）。

    提供元の設定はアプリのデータの場所の identity-provider.json か環境変数
    （adapters/auth/oidc.py）。"""
    return {
        "verifier": make_verifier(),
        "audit": AuditFile(books_dir),
        "browser_login": make_browser_login(),
    }


def make_job_queue(books_dir: Path) -> FileJobQueue:
    """仕事の列（books/.server/queue/。#270）。画面のサーバーとワーカーが同じ置き場を見る。"""
    return FileJobQueue(books_dir / ".server" / "queue")


def make_supervisor(catalog: BookCatalog) -> Supervisor:
    """本の一覧を見回り、ループのプロセスを起こす見回り役を組み立てる。"""
    return Supervisor(catalog, ProcessLauncher(), open_book)


def make_evaluations(books_dir: Path) -> Evaluations:
    """評価の基盤の部品：採点の記録の置き場と、LLM の採点役が使う Claude（#346）。

    置き場所は books/.evaluations/（本としては出ない）。LLM の採点役は、アプリのログイン
    （本番と同じサブスク）で動く。
    """
    root = books_dir / ".evaluations"
    return Evaluations(
        store=JsonlRunStore(root),
        logs_dir=root / "logs",
        dialog=ClaudeDialog(),
        trends=ScoreQueries(root),
    )


def make_delivery(books_dir: Path) -> Delivery:
    """配布の基盤の部品：Reading Room に出す口・成果物の置き場・配布の記録（#319・#417）。

    Evertome 側の置き場所は books/.publish/（本としては出ない）：公開の設定・リリース・配布の記録。
    Reading Room には GitHub の API だけで出す（手元の写しは使わない。ADR 0106）。
    """
    root = books_dir / ".publish"
    releases = FileReleaseStore(root)
    return Delivery(
        publisher=ReadingRoomPublisher(root),
        releases=releases,
        deployments=JsonlDeploymentLedger(root),
    )


def make_backup_repositories() -> BackupRepositories:
    """本の控えを送る非公開リポジトリを、Mac の gh（GitHub CLI）で作る口（#100）。"""
    return GhBackupRepositories()


def make_login() -> AgentLogin:
    """エージェントが使うアプリ専用のログイン（置き場所は adapters/claude/login.py）。"""
    return AppLogin()


def book_app(root: Path, graph: str | None = None) -> DomainApp:
    """本のフォルダ 1 つぶんのループ（graph を渡さなければ、次に動かすグラフ）。"""
    services = open_book(root.resolve())
    meta = services.meta.read()
    if meta and meta.sources is not None:
        meta.check_source_model()
    return make_app(services, graph)


def make_runner(app: DomainApp, simulate: bool = False, simulate_step: float = 0.4) -> Runner:
    services = open_book(app.project_root.resolve())
    sources = SourceRun(services, app.simulation_responder if simulate else None)
    sources.check()
    registry = app.build_registry()
    settings = app.settings
    if settings.notification_title is None:
        settings = replace(settings, notification_title=app.name)
    # ノードが前に BookPaths(node_context.project_root) で作っていたのと同じく、解決したパスで開く
    settings = replace(settings, prepare_run=sources.prepare, before_node=sources.check)
    if sources.initial is not None:
        if simulate and app.simulation_responder is None:
            raise ValueError("情報源を限定した模擬実行には模擬応答が必要です")
        services = replace(services, source_problem=sources.problem)
        executor = sources
    elif simulate:
        responder = app.simulation_responder

        def respond(options: ClaudeAgentOptions, prompt: str) -> Any:
            # 作り物の役には、SDK の設定のうち出力の形と作業の場所だけを渡す
            assert responder is not None
            request = SimulatedRequest(output_format=options.output_format, cwd=options.cwd)
            return responder(request, prompt, services)

        session = SimulatedSession(respond if responder else None, simulate_step)
        executor = AgentNodeExecutor(app.project_root, session_runner=session)
    else:
        executor = AgentNodeExecutor(app.project_root)
        overrides = dict(resolve_models(settings_of(services)).overrides)
        if overrides:
            executor = RoutedExecutor(executor, overrides)
    notifier = default_notifier(settings.runs_dir, settings.notification_title or app.name)
    return Runner(
        registry,
        app.project_root,
        settings,
        agent_executor=executor,
        notifier=notifier,
        services=services,
    )
