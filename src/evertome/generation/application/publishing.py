"""公開のうち生成が受け持つところ（#74。docs/design/delivery.md）。

生成は「公開できる本のバージョン」（約束 5 のリリース）を作って渡すだけで、どこへ出すかは
配布の基盤が決める。
1. 公開用の名前・site/index.html があるかを確かめる
2. ループが動いていなければ、今の本をバージョンの記録に残す（#86）。動いていれば待たせも
   止めもせず、ループが最後に記録したバージョンを使う（#318）
3. そのバージョンを一時の場所に取り出し、今の道具でサイトをまるごと作り直して（#82）、
   リリースのパッケージにする。本のフォルダの site/ は使わない（ループが書き換えている途中を
   出さないため）
4. 出し終えたら、本の控えに送る（push_backup）

公開用の名前（本の設定）の決め方もここに置く。
"""

import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from evertome.common.timing import StepTimer
from evertome.contracts.delivery import (
    ReleaseBook,
    ReleaseError,
    ReleaseManifest,
    ReleaseMetadata,
    build_release,
)
from evertome.generation.application.site.rebuild import build_site_from_sources
from evertome.generation.application.supervisor import Supervisor
from evertome.generation.application.versioning import push_quietly, record_version
from evertome.generation.domain.book import Book
from evertome.generation.domain.ports import BookCatalog
from evertome.generation.domain.publishing import check_slug

EXPERIMENT_BOOK = (
    "実験の本（モデルを比べるための本）は公開しません。読者に出す本は、本番の本として作ってください"
)
NO_SLUG = "公開用の名前（URL に使う英小文字の名前）が決まっていません。先に入れてください"
NO_SITE = "書き出した本（site/index.html）がありません。章を書いて書き出してから公開してください"
REBUILD_FAILED = "ページを組み直せなかったので、公開をやめました（何も公開していません）："
NO_VERSION = "本のバージョンの記録がまだありません。記録できなかった理由はサーバーのログにあります"
NO_BUILT_SITE = "本のバージョンからサイトを作れませんでした（設計書か原稿がありません）"


class NotReadyToPublishError(Exception):
    """公開の前に分かる生成の側の問題（名前がない・site/ がない・組み直せない）。何も出さない。"""


class SlugTakenError(Exception):
    """公開用の名前を、ほかの本がもう使っている。"""


def check_slug_free(catalog: BookCatalog, slug: str, book_id: str = "") -> str:
    """公開用の名前を確かめ、整えたものを返す。

    規則に合わなければ ValueError、book_id 以外の本が使っていれば SlugTakenError。
    """
    slug = check_slug(slug)
    for other in catalog.books():
        if other.id != book_id and other.publish_slug == slug:
            raise SlugTakenError(
                f"公開用の名前「{slug}」は、ほかの本（{other.name}）が使っています"
            )
    return slug


def set_publish_slug(catalog: BookCatalog, book: Book, slug: str) -> Book:
    """公開用の名前を決める。規則に合わなければ ValueError、ほかの本と重なれば SlugTakenError。"""
    return catalog.set_publish_slug(book, check_slug_free(catalog, slug, book.id))


def check_ready_to_publish(book: Book) -> None:
    """写す前に分かる問題を確かめる。あれば NotReadyToPublishError（何も変えない）。

    実験の本は、テスト公開・公開・戻す・リリースを作る、のどれもしない（#522、ADR 0096）。
    """
    if book.experiment:
        raise NotReadyToPublishError(EXPERIMENT_BOOK)
    if not book.publish_slug:
        raise NotReadyToPublishError(NO_SLUG)
    if not (book.paths.site_dir / "index.html").is_file():
        raise NotReadyToPublishError(NO_SITE)


def build_release_from_version(
    supervisor: Supervisor,
    book: Book,
    destination: Path,
    *,
    version_message: str,
    service_version: str,
    built_at: datetime,
    timer: StepTimer | None = None,
) -> ReleaseManifest:
    """本のバージョンから、公開できる本のバージョン（リリース）を作って destination に書く。

    ループが動いていれば、待たせも止めもせず、最後に記録したバージョンから作る。
    前に分かる問題と、作れなかったときは NotReadyToPublishError（何も出していない）。
    version_message は、ループが止まっているときに今の本を記録する文。
    """
    check_ready_to_publish(book)
    timer = timer or StepTimer()
    services = supervisor.open_book(book.root)

    def record() -> None:
        with timer.step("バージョンの記録"):
            record_version(services, version_message, allow_empty=True, push=False)

    supervisor.run_while_idle(book, record, timer)
    commit = services.versioning.head()
    if commit is None:
        raise NotReadyToPublishError(NO_VERSION)
    with tempfile.TemporaryDirectory(prefix="evertome-release-") as temporary:
        copy_root = Path(temporary) / "book"
        with timer.step("本のバージョンを取り出す"):
            services.versioning.export(commit, copy_root)
        copy = supervisor.open_book(copy_root)
        if copy.paths.site_frozen:
            # 取り込んだ本（#242）は site/ を書き出しで変えず、ループも書き換えない。今のものを使う
            site = book.paths.site_dir
        else:
            with timer.step("サイトを作り直す"):
                problems = build_site_from_sources(copy)
            if problems:
                raise NotReadyToPublishError(REBUILD_FAILED + "；".join(problems[:3]))
            site = copy.paths.site_dir
        if not (site / "index.html").is_file():
            raise NotReadyToPublishError(NO_BUILT_SITE)
        with timer.step("リリースを作る"):
            try:
                return build_release(
                    site,
                    destination,
                    book=ReleaseBook(
                        id=book.id, slug=book.publish_slug, title=book.name, git_version=commit
                    ),
                    metadata=ReleaseMetadata(**introduction(copy.intake.latest() or {})),
                    service_version=service_version,
                    built_at=built_at,
                )
            except ReleaseError as error:
                raise NotReadyToPublishError(str(error)) from error


# 出るまでの時間を測るとき、本のバージョンの記録を新しい順に探す件数の上限
RECORDED_AT_SEARCH_LIMIT = 500


def version_recorded_at(supervisor: Supervisor, book: Book, commit: str) -> str | None:
    """本のバージョン commit を記録した時刻（ISO 8601）。新しい方から探し、なければ None。"""
    versioning = supervisor.open_book(book.root).versioning
    after: str | None = None
    searched = 0
    while searched < RECORDED_AT_SEARCH_LIMIT:
        entries = versioning.entries(limit=100, after=after)
        for entry in entries:
            if entry.commit == commit:
                return entry.recorded_at
        if len(entries) < 100:
            return None
        searched += len(entries)
        after = entries[-1].commit
    return None


def push_backup(supervisor: Supervisor, book: Book, timer: StepTimer | None = None) -> None:
    """公開した本のバージョンを、控えに送る（#86。送れなくても公開は失敗にしない）。"""
    with (timer or StepTimer()).step("控えに送る"):
        push_quietly(supervisor.open_book(book.root))


def introduction(fields: dict[str, Any]) -> dict[str, Any]:
    """確定済みの要件書から、本の紹介の項目（説明・読者・目標）を取り出す。"""
    description = fields.get("description", fields.get("theme"))
    audience = fields.get("audience")
    goals = fields.get("goals")
    return {
        "description": description.strip() if isinstance(description, str) else "",
        "audience": audience.strip() if isinstance(audience, str) else "",
        "goals": tuple(goal.strip() for goal in goals if isinstance(goal, str) and goal.strip())
        if isinstance(goals, (list, tuple))
        else (),
    }
