"""本 1 冊ぶんの、外から差し込むもの（保存の置き場、書き出し、要件定義とチャット欄の対話）。

entrypoints/bootstrap.py の open_book が adapters を組み立てて作る。
ノードは NodeContext.services から（services_of）受け取る。
画面のサーバーとコマンドは、組み立てたものを引数で受け取る。
"""

from collections.abc import Callable
from dataclasses import dataclass

from evertome.generation.application.records import Finishing, Ledger, Revisions
from evertome.generation.domain.book import BookMeta
from evertome.generation.domain.design import VideoBuilder
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.ports import (
    AgentDialog,
    BookFiles,
    BookMetaRepository,
    BookVersioning,
    ChangeProbe,
    ChapterRoundsRepository,
    ChatRepository,
    ConfigVersionStore,
    IntakeRepository,
    JobRepository,
    LinkVisitRepository,
    PlanRepository,
    ProgressRepository,
    Renderer,
    ResourceRepository,
    RoundsRepository,
    StateLock,
)
from evertome.workflow.model.results import NodeContext


@dataclass(frozen=True)
class BookServices:
    paths: BookPaths
    meta: BookMetaRepository  # 本の設定（book.json。#306）
    files: BookFiles  # 本のフォルダの中のファイルを探す（ファイルの一覧と図の更新時刻。#241）
    plan: PlanRepository  # 設計書（design/）
    progress: ProgressRepository  # 実行の章の進み具合（write/progress.json）
    chapter_rounds: ChapterRoundsRepository  # 実行の章ごとの周の記録と写し・差分（write/rounds/）
    intake: IntakeRepository  # 要件定義の会話・下書き・バージョン（requirements/）
    resources: ResourceRepository  # 要件定義の資料（requirements/resources/。#71）
    chat: ChatRepository  # チャット欄の会話（chat/）
    ledger: Ledger  # 決めごと台帳
    revisions: Revisions  # 修正項目
    finish: Finishing  # 仕上げの人の確認の状態と報告
    video_builder: VideoBuilder
    renderer: Renderer  # ページの CSS と図の PNG
    finish_snapshot: RoundsRepository  # 仕上げエージェントが直す前の写しと差分（finish/before）
    # 修正項目ごとの周の記録（revise/rounds/<項目>/）。写しと差分は、直すページすべてにわたる
    revision_rounds: Callable[[list[str]], RoundsRepository]
    # 状態のファイルを「読む → 変える → 書く」ときのロック
    # （ledger・revisions・finish も同じものを持つ）
    lock: StateLock
    # 要件定義とチャット欄の対話の 1 ターンを動かす口（グラフの役は workflow の実行器が動かす）
    dialog: AgentDialog
    # 本のバージョンの記録と、その控え（本のフォルダの git と、非公開の GitHub リポジトリ。#86）
    versioning: BookVersioning
    # 見に行ったリンクの記録（research/。#168）
    link_visits: LinkVisitRepository
    # 仕事（長い処理）の記録（jobs/。#149）
    jobs: JobRepository
    # 変化を見分ける印（イベントの流れの元。#150）
    changes: ChangeProbe
    # 設定のバージョンの元の JSON（books/.config-versions/。#512）
    config_versions: ConfigVersionStore
    source_problem: Callable[[str], str] | None = None


def services_of(node_context: NodeContext) -> BookServices:
    services = node_context.services
    if not isinstance(services, BookServices):
        raise TypeError(
            "NodeContext.services に BookServices がない（entrypoints/bootstrap.py で渡す）"
        )
    return services


def paths_of(node_context: NodeContext) -> BookPaths:
    """ノードが動かしている本のフォルダの場所。"""
    return services_of(node_context).paths


def settings_of(services: BookServices) -> BookMeta:
    """本の設定（book.json）。ファイルがなければ既定値（既定値は BookMeta の 1 か所だけ）。"""
    return services.meta.read() or BookMeta()
