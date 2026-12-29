"""外部とつながるものの約束（Protocol）。

実装は adapters/ に置き、entrypoints/bootstrap.py が差し込む。

内側（application）はここの約束だけを使い、どこにどう保存するかは知らない。
どの約束も runtime_checkable にして、adapters の実装が約束を満たすかをテストで確かめる
（確かめられるのはメソッドと属性の名前まで。引数と戻り値の型は見ない）。

- 保存：本のフォルダの状態のファイル（設計書、進み具合と周の記録、台帳、修正項目、仕上げの状態、
  要件定義とチャットの会話）。原稿・図・コード・サイト（エージェントと一緒に読み書きする作業の場所）は
  置き場の約束にせず、domain/layout.py の BookPaths で場所だけを決める
- 書き出し：ページの CSS と図の PNG
- 本の一覧（BookCatalog）と、ループのプロセスを起こす口（LoopLauncher）
- 本のバージョンの記録と、その控え（BookVersioning。#86）
- エージェントが使うアプリ専用のログイン（AgentLogin）
- 見に行ったリンクの記録（LinkVisitRepository。#168）
"""

from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from evertome.generation.domain.agent_login import LoginStatus
from evertome.generation.domain.auth import Principal, TokenSet
from evertome.generation.domain.book import Book, BookMeta, Progress
from evertome.generation.domain.config_version import ConfigSnapshot
from evertome.generation.domain.design import Outline, PartDetail
from evertome.generation.domain.jobs import Claim, Job
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.ledger import Conflict, LedgerEntry
from evertome.generation.domain.link_visits import LinkVisit
from evertome.generation.domain.models import RoleModels
from evertome.generation.domain.node_notes import Note
from evertome.generation.domain.resources import Resource
from evertome.generation.domain.revisions import RevisionItem
from evertome.generation.domain.sources import Policy
from evertome.generation.domain.versioning import BackupStatus, VersionEntry

# ---- 書き出し ----


@runtime_checkable
class Renderer(Protocol):
    def probe_learning(
        self, paths: BookPaths, chapter: str, cases: list[dict[str, Any]]
    ) -> dict[str, Any]: ...

    def probe_stages(
        self, paths: BookPaths, chapter: str, cases: list[dict[str, Any]], pictures: Path | None
    ) -> list[str]: ...

    def verify_programs(self, worker: str, examples: list[dict[str, Any]]) -> list[str]: ...

    def run_versions(  # 掲載コードを、この計算機に入っている Python で動かす（ADR 0131）
        self, versions: list[str], policy: str, examples: list[dict[str, Any]]
    ) -> list[dict[str, Any]]: ...

    def build_stylesheet(self, paths: BookPaths) -> list[str]: ...

    def render_figures(self, paths: BookPaths, sources: list[Path]) -> list[str]: ...


# ---- 計画（design/） ----


@runtime_checkable
class PlanRepository(Protocol):
    def outline(self) -> Outline | None: ...

    def save_outline(self, outline: Outline) -> None: ...

    def part(self, part_id: str) -> PartDetail | None: ...

    def save_part(self, detail: PartDetail) -> None: ...

    def save_remaining(self, requirements_version: int, parts: list[str]) -> None: ...

    def remaining(self, requirements_version: int) -> list[str] | None: ...

    def details(self) -> list[PartDetail]: ...

    def save_review(self, round_number: int, review: dict[str, Any]) -> None: ...

    def freeze(self, requirements_version: int, issues: list[dict[str, Any]]) -> Path: ...

    def write_issues(
        self, version: int, outline: Outline, issues: list[dict[str, Any]]
    ) -> None: ...

    def latest_design(self) -> dict[str, Any] | None: ...

    def save_design(
        self, requirements_version: int, outline: dict[str, Any], parts: list[dict[str, Any]]
    ) -> dict[str, Any]: ...


# ---- 実行の進み具合と周の記録（write/）、書く前の写しと差分 ----


@runtime_checkable
class BookFiles(Protocol):
    """本のフォルダの中のファイルを探す（#241）。BookPaths は場所を決めるだけで、ここが読む。"""

    def design_versions(self) -> list[Path]: ...  # 確定した設計書。古い順

    def figure_sources(self, chapter_id: str) -> list[Path]: ...  # その章の図の HTML

    def all_pages(self) -> list[str]: ...  # 原稿のあるページの ID

    def session_logs(self) -> list[Path]: ...  # エージェントのセッションの生ログすべて

    def chapter_materials(self, chapter_id: str) -> list[Path]: ...  # 章の原稿・図・コード

    def page_materials(self, page_ids: list[str]) -> list[Path]: ...  # いくつかのページの材料

    def stale_figures(self, sources: list[Path]) -> list[Path]: ...  # PNG が古い・ない図


@runtime_checkable
class RoundsRepository(Protocol):
    """周ごとの記録と、書く前の写しと差分。実行・修正・仕上げで置き場所だけが違う。"""

    def round_dir(self, chapter_id: str, attempt: int, round_number: int) -> Path: ...

    def save_round_file(
        self, chapter_id: str, attempt: int, round_number: int, name: str, data: dict[str, Any]
    ) -> Path: ...

    def round_file(
        self, chapter_id: str, attempt: int, round_number: int, name: str
    ) -> dict[str, Any] | None: ...

    def latest_round_file(self, chapter_id: str, name: str) -> dict[str, Any] | None: ...

    def materials(self, chapter_id: str) -> list[Path]: ...

    def snapshot(self, chapter_id: str, attempt: int, round_number: int) -> None: ...

    def write_diff(self, chapter_id: str, attempt: int, round_number: int) -> tuple[Path, Note]: ...


@runtime_checkable
class ChapterRoundsRepository(RoundsRepository, Protocol):
    """実行フェーズの章ごとの周の記録と、書く前の写しと差分（write/rounds/<章>/）。"""

    def earlier_review(self, chapter_id: str, name: str) -> dict[str, Any] | None: ...

    def set_aside_rounds(self, chapter_id: str, design_version: str) -> None: ...


@runtime_checkable
class ProgressRepository(Protocol):
    """実行フェーズの章の進み具合（write/progress.json）。周の記録と写しは持たない（#137）。"""

    def progress(self) -> Progress | None: ...

    def save_progress(self, progress: Progress) -> None: ...


# ---- 決めごと台帳（write/ledger.json） ----


@runtime_checkable
class LedgerRepository(Protocol):
    def load(self) -> list[LedgerEntry]: ...

    def save(self, entries: list[LedgerEntry]) -> None: ...

    def record_conflicts(self, decided_in: str, conflicts: list[Conflict]) -> None: ...


# ---- 見に行ったリンクの記録（research/。#168） ----


@runtime_checkable
class LinkVisitRepository(Protocol):
    """エージェントが見に行ったリンク（WebFetch・WebSearch）の記録。

    元は実行の生ログ（バージョンの記録に入らない）。読んだ生ログを覚えておき、増えた分だけ読んで
    research/visits.jsonl（バージョンの記録に入る）に足す。生ログが消えても、記録は残る。
    """

    def refresh(self) -> int: ...  # 生ログの増えた分を読んで記録に足す。足した件数を返す

    def visits(self) -> list[LinkVisit]: ...  # 呼んだ時刻の順


# ---- 修正項目（revise/items.json） ----


@runtime_checkable
class RevisionRepository(Protocol):
    def load(self) -> list[RevisionItem]: ...

    def save(self, items: list[RevisionItem]) -> None: ...


# ---- 仕上げの人の確認の状態（finish/state.json）と報告（finish/report.json） ----


@runtime_checkable
class FinishRepository(Protocol):
    def state(self) -> dict[str, Any]: ...

    def save_state(self, state: dict[str, Any]) -> None: ...

    def clear_state(self) -> None: ...

    def report(self) -> dict[str, Any] | None: ...


# ---- 会話（要件定義の requirements/ と、チャット欄の chat/） ----


@dataclass(frozen=True)
class RequirementsVersion:
    """確定した要件書のバージョン。"""

    number: int
    path: Path
    committed_at: str

    def to_json(self) -> dict[str, Any]:
        return {
            "number": self.number,
            "path": str(self.path),
            "committed_at": self.committed_at,
        }


@runtime_checkable
class ConversationRepository(Protocol):
    """会話・セッションの生ログ・考えている最中の印（BUSY）。"""

    dir: Path  # エージェントの作業の場所（要件定義の対話は、ここを cwd にして動かす）
    busy_path: Path

    def conversation(self) -> list[dict[str, Any]]: ...

    def append(self, role: str, **content: Any) -> dict[str, Any]: ...

    def pending_questions(self) -> list[dict[str, Any]]: ...

    def session_log_path(self) -> Path: ...

    def activity(self, limit: int = 8) -> dict[str, Any]: ...


@runtime_checkable
class IntakeRepository(ConversationRepository, Protocol):
    """要件定義：会話に加えて、下書きと確定したバージョン。"""

    def draft(self) -> dict[str, Any]: ...

    def save_draft(self, draft: dict[str, Any]) -> None: ...

    def versions(self) -> list[RequirementsVersion]: ...

    def latest(self) -> dict[str, Any] | None: ...

    def commit(self, draft: dict[str, Any]) -> RequirementsVersion: ...


@runtime_checkable
class JobRepository(Protocol):
    """本の仕事の記録（jobs/<ID>.json。#149）。"""

    def save(self, job: Job) -> None: ...

    def get(self, job_id: str) -> Job | None: ...

    def jobs(self) -> list[Job]: ...  # 新しく受け付けた順


@runtime_checkable
class JobQueue(Protocol):
    """仕事の列（#270）。API が積み、ワーカーが取り出す。取り出しは 1 つのワーカーだけが勝つ。

    ワーカーは動いているあいだ印を打つ（beat）。印が借りる期限より古いワーカーの仕事は、
    ほかのワーカーが失敗にして列から外す。
    """

    def enqueue(self, book_id: str, job_id: str) -> None: ...

    def withdraw(self, job_id: str) -> bool: ...  # まだ待っていれば列から外して True

    def pending(self) -> list[Claim]: ...  # 待っている仕事（受け付けた順）

    def claim(self, worker_id: str) -> Claim | None: ...  # いちばん古い仕事を借りる

    def claims(self) -> list[Claim]: ...  # 借りられている仕事

    def release(self, job_id: str) -> None: ...  # 終えた仕事を返す

    def request_cancel(self, job_id: str) -> None: ...

    def cancel_requested(self, job_id: str) -> bool: ...

    def beat(self, worker_id: str, at: float) -> None: ...

    def alive_workers(self, now: float, lease_seconds: float) -> list[str]: ...


# ファイルが変わったかを見分ける印（更新時刻と大きさ。いくつかのファイルをまとめたものは、その並び）
Fingerprint = tuple[int, ...]


@runtime_checkable
class ChangeProbe(Protocol):
    """本のフォルダの変化を見分ける印を集める（#150。イベントの流れの元）。

    鍵は「何が変わったか」。book・loop・intake・chat・revisions・ledger・versions・
    notifications と、run/<実行>・spans/<実行>・job/<仕事>。印が変われば、その鍵のイベントを出す。
    """

    def fingerprints(self) -> dict[str, Fingerprint]: ...


@runtime_checkable
class ResourceRepository(Protocol):
    """要件定義の資料の置き場（requirements/resources/）。置いたら、エージェントが読める形にする（#71）。"""

    def resources(self) -> list[Resource]: ...  # 名前の順

    def save(self, name: str, data: bytes) -> Resource: ...

    def remove(self, name: str) -> None: ...  # ないときは KeyError


@runtime_checkable
class ChatRepository(ConversationRepository, Protocol):
    """チャット欄：会話に加えて、修正項目にした案。"""

    def accepted_proposals(self) -> dict[str, str]: ...

    def find_proposal(self, proposal_id: str) -> dict[str, Any]: ...


# ---- エージェントとの対話（要件定義とチャット欄の 1 ターン） ----


@dataclass(frozen=True)
class SubAgent:
    """対話のエージェントが仕事を頼める下の役（要件定義の調査役など）。"""

    description: str
    prompt: str
    tools: list[str]
    model: str | None = None


@dataclass(frozen=True)
class DialogRequest:
    """対話の 1 ターンで、エージェントに渡すもの。どう呼ぶか（SDK の設定）は adapters が決める。

    画面の対話は人に聞き返さず、設定ファイルも読まない（adapters/claude/dialog.py で決めている）。
    """

    system_prompt: str
    allowed_tools: list[str]
    model: str | None
    max_turns: int
    cwd: Path  # 作業の場所
    output_schema: dict[str, Any]  # 構造化した出力の形（JSON Schema）
    add_dirs: list[Path] = field(default_factory=list)  # cwd のほかに読める場所
    subagents: dict[str, SubAgent] = field(default_factory=dict)
    agent_name: str = "dialog"  # トレースに出すエージェントの名前（#376）
    source_question: str = ""


@dataclass(frozen=True)
class DialogReply:
    status: str  # ok・unavailable（利用枠の上限）・error
    structured_output: Any = None
    error_message: str | None = None
    subtype: str | None = None


@runtime_checkable
class AgentDialog(Protocol):
    async def __call__(
        self, prompt: str, request: DialogRequest, log_path: Path
    ) -> DialogReply: ...


# ---- 状態のファイルを書き換えるときのロック ----


class BookMetaRepository(Protocol):
    """本の設定のファイル（book.json）の読み書き（#306）。"""

    def read(self) -> BookMeta | None:
        """今の設定。ファイルがない・空なら None（本ではない）。"""
        ...

    def update(self, **changes: Any) -> BookMeta:
        """渡した項目だけを変えて書く。「読む → 変える → 書く」を本のロックで囲む。"""
        ...


@runtime_checkable
class StateLock(Protocol):
    """本 1 冊の状態のファイルを「読む → 変える → 書く」あいだ、ほかの書き手を待たせる。

    画面のサーバーとループは別のプロセスで、どちらも同じファイルを書き換える。サーバーの中でも、
    同時に来た要求は別のスレッドで動く。どちらのあいだでも排他になること。
    同じスレッドの中では入れ子にできること（手順全体を囲み、その中でメソッドがまた囲む）。
    """

    def hold(self) -> AbstractContextManager[None]: ...


# ---- 本の一覧とループのプロセス ----


@runtime_checkable
class BookCatalog(Protocol):
    """本の一覧。並びは作った日の新しい順。books_dir は本を置くフォルダ（画面に出す）。"""

    books_dir: Path

    def books(self) -> list[Book]: ...

    def get(self, book_id: str) -> Book | None:
        """ID で本を探す。ID を移した本は、前の ID でも見つかる。"""
        ...

    def validate_sources(self, policy: Policy | None, verify_code: bool = False) -> None: ...

    def create(
        self,
        name: str,
        simulate: bool = False,
        book_id: str = "",
        experiment: bool = False,
        model_lineup: str = "production",
        model_snapshot: RoleModels | None = None,
        problem_set: str = "",
        sources: Policy | None = None,
    ) -> Book:
        """books_dir/<book_id>/ に本を作る。book_id（英語の名前）が空なら道具が付ける。

        実験の本（experiment）だけ、モデルの組み合わせ（model_lineup）と、題材の問題のセット
        （problem_set。#523）を持てる。

        規則に合わなければ ValueError、ほかの本の ID（前の ID を含む）と重なれば FileExistsError。
        """
        ...

    def change_id(self, book: Book, new_id: str) -> Book:
        """本の ID（フォルダ名）を移し、前の ID でも get で見つかるようにする（#207）。

        規則に合わなければ ValueError、ほかの本と重なれば FileExistsError。
        動いているかは見ない（application で確かめる）。
        """
        ...

    def rename(self, book: Book, name: str) -> Book:
        """画面に出す名前だけを変える。ID（フォルダ名）は変えない。空の名前は ValueError。"""
        ...

    def set_publish_slug(self, book: Book, slug: str) -> Book:
        """公開用の名前（URL のフォルダ名）を book.json に書く。

        規則やほかの本との重なりは見ない（application で確かめる）。
        """
        ...

    def move_to_trash(self, book: Book) -> Path:
        """本のフォルダを、消さずにごみ箱（books_dir/.trash/）に移し、移した先を返す。

        戻すときは、そのフォルダを books_dir に戻す。
        """
        ...


@runtime_checkable
class LoopLauncher(Protocol):
    """本ごとのループのプロセスを起こし、生きているかを見る。

    起こしたプロセスは、起こした側（画面のサーバー）が落ちても動き続けること。
    """

    def spawn(self, book: Book, subcommand: str, graph: str) -> int:
        """ループを起こし、プロセスの番号を返す。

        subcommand は run（新しい実行）か daemon（続き）。
        """
        ...

    def child_pid(self, book: Book) -> int | None:
        """この口が起こしたその本のプロセスが動いていれば、その番号。終わっていれば忘れて None。"""
        ...

    def alive(self, pid: int) -> bool:
        """番号のプロセスが動いているか（ほかの口が起こしたものも含む）。"""
        ...

    def newest_code_time(self) -> float:
        """ループが読み込むコードの、いちばん新しい更新時刻（UNIX 時刻）。"""
        ...


# ---- バージョンの記録（#86） ----


@runtime_checkable
class BookVersioning(Protocol):
    """本 1 冊のバージョンの記録（本のフォルダの git）と、その控え（非公開の GitHub リポジトリ）。

    画面のサーバーとループの両方が記録するので、記録のあいだはほかの書き手を待たせること。
    """

    def record(
        self, message: str, *, allow_empty: bool = False, push: bool = True
    ) -> VersionEntry | None:
        """本のフォルダの今の中身を記録し、控えの先があれば送る。

        記録がまだなければ、今の中身をまるごと 1 件目として記録する（メッセージに区切りを添える）。
        変わったところがなければ記録せず None（allow_empty なら、中身が同じでも区切りとして残す）。
        push が False なら、控えには次の記録か push のときに送る。
        記録に失敗したら VersioningError。控えを送れなかったときは止めず、backup_status に残す。
        """
        ...

    def entries(self, limit: int = 50, after: str | None = None) -> list[VersionEntry]:
        """新しい順の記録。記録がまだなければ空。

        after（記録の commit）を渡せば、その記録より古いものから返す（一覧を区切って読む）。
        after がこの本の記録になければ UnknownVersionError。
        """
        ...

    def head(self) -> str | None:
        """いちばん新しい記録の commit。記録がまだなければ None。"""
        ...

    def export(self, commit: str, destination: Path) -> None:
        """記録 commit の中身を destination に取り出す（本のフォルダも記録も変えない）。

        記録にない commit は UnknownVersionError。
        """
        ...

    def read_file(self, commit: str, relative_path: str) -> bytes | None:
        """記録 commit にあるファイルの中身（本のフォルダからの道。約束 4）。

        そのバージョンにファイルがなければ None。記録にない commit は UnknownVersionError。
        """
        ...

    def list_files(self, commit: str, directory: str) -> list[str]:
        """記録 commit で directory の下にあるファイルの道（本のフォルダから。並びは名前順）。

        記録にない commit は UnknownVersionError。
        """
        ...

    def parent_of(self, commit: str) -> str | None:
        """記録 commit のひとつ前の記録。いちばん初めの記録なら None（#239）。

        記録にない commit は UnknownVersionError。
        """
        ...

    def changed_paths(self, commit: str) -> list[str]:
        """記録 commit で、ひとつ前の記録から変わったファイルの道（名前順。#239）。

        いちばん初めの記録なら、記録した全部のファイル。記録にない commit は UnknownVersionError。
        """
        ...

    def records_since(self, commit: str) -> int | None:
        """記録 commit より新しい記録の数（公開したあとに直した数。#101）。

        差分は計算せず記録を数えるだけなので軽い。記録にない commit なら None。
        """
        ...

    def backup_status(self) -> BackupStatus: ...

    def set_remote(self, url: str) -> BackupStatus:
        """控えを送る先を決めて、すぐに送る。空なら送るのをやめる（記録は残る）。"""
        ...

    def push(self) -> BackupStatus:
        """まだ送っていない記録を控えに送る（失敗は backup_status の last_error に残る）。"""
        ...


@runtime_checkable
class BackupRepositories(Protocol):
    """本の控えを送る、非公開の GitHub リポジトリを用意する（#100）。"""

    def ensure(self, name: str) -> str:
        """name の非公開リポジトリがなければ作り、控えの先にする URL（.git で終わる）を返す。

        同じ名前の非公開リポジトリがすでにあれば、作らずにそれを使う。
        作れないとき、または同じ名前の公開リポジトリがあるときは BackupRepositoryError。
        """
        ...


# ---- エージェントのログイン ----


@runtime_checkable
class TokenVerifier(Protocol):
    """アクセストークンを確かめる口（#151。ADR 0044）。確かめられなければ InvalidTokenError。"""

    def verify(self, token: str) -> Principal: ...

    def metadata(self) -> dict[str, Any]:
        """資源のメタデータ（RFC 9728）に載せる、提供元のこと（未設定なら空）。"""
        ...


@runtime_checkable
class BrowserLogin(Protocol):
    """外から開いた画面のログイン（認可コード＋PKCE をサーバーが行う BFF。#283、ADR 0044）。

    提供元とのやり取りがうまくいかなければ LoginFailedError。"""

    def authorization_url(self, redirect_uri: str, state: str, code_verifier: str) -> str: ...

    def exchange(self, code: str, redirect_uri: str, code_verifier: str) -> TokenSet: ...

    def refresh(self, refresh_token: str) -> TokenSet: ...

    def logout_url(self, return_to: str) -> str: ...


@runtime_checkable
class AuditLog(Protocol):
    """書き換える操作の記録（だれが・いつ・何をしたか。#151）。"""

    def append(self, record: dict[str, Any]) -> None: ...


class ConfigVersionStore(Protocol):
    """設定のバージョンの元の JSON の置き場（バージョンごとに一度だけ残す。#512）。"""

    def keep(self, snapshot: ConfigSnapshot) -> None:
        """まだなければ残す。同じバージョンがあれば何もしない（中身は指紋で決まっているので）。"""
        ...

    def read(self, version: str) -> ConfigSnapshot | None: ...


@runtime_checkable
class AgentLogin(Protocol):
    """エージェントが使う、アプリ専用のログイン（ターミナルの claude とは分ける）。

    長期トークン（claude setup-token で作るサブスクリプションのもの）を保存し、エージェントを
    起こすときだけ渡す。トークンの値は画面に返さない。
    """

    def status(self) -> LoginStatus: ...

    def save_token(self, token: str) -> LoginStatus:
        """値を確かめて保存する（使えない値は domain/agent_login.py の LoginTokenError）。"""
        ...

    def clear(self) -> LoginStatus: ...

    async def verify(self) -> LoginStatus:
        """保存したトークンで、ごく短い問い合わせを 1 回して、使えるかを確かめる。"""
        ...
