"""本のサイトの公開（#74）の手順。規則は domain/publishing.py、git での置き方は adapters/publish。

公開ボタン（テスト公開・公開）を押したときだけ動く。ループの変更を自動では出さない。
1. 設定（公開用リポジトリの URL）・公開用の名前・site/index.html があるかを確かめる
2. ループが動いていないことを確かめ、そのあいだに、今の道具でページと CSS を組み直してから
   site/ を一時の場所へ写す（道具を直したら、出来上がった本にも次の公開で反映される。#82）
3. 写しを公開用リポジトリの、公開の先のブランチに置いてもらう（SitePublisher）
4. 公開する本をバージョンの記録に残し（2 の中で）、控えに送る（#86）
"""

import logging
import tempfile
from pathlib import Path
from typing import Any

from textbook_creator.application.etags import StaleError, etag_of_json
from textbook_creator.application.site.rebuild import rebuild_site
from textbook_creator.application.supervisor import Supervisor
from textbook_creator.application.versioning import publish_message, push_quietly, record_version
from textbook_creator.common.timing import StepTimer
from textbook_creator.domain.book import Book
from textbook_creator.domain.ports import BookCatalog, SitePublisher
from textbook_creator.domain.publishing import (
    BRANCHES,
    TARGET_LABELS,
    PublishError,
    PublishMetadata,
    PublishResult,
    PublishSettings,
    PublishTarget,
    book_url,
    check_slug,
)

NO_REPOSITORY = (
    "公開用リポジトリの URL が設定されていません。成果物のページの「公開の設定」で入れてください"
)
NO_SLUG = "公開用の名前（URL に使う英小文字の名前）が決まっていません。先に入れてください"
NO_SITE = "書き出した本（site/index.html）がありません。章を書いて書き出してから公開してください"
logger = logging.getLogger(__name__)

REBUILD_FAILED = "ページを組み直せなかったので、公開をやめました（何も公開していません）："


class StalePublishSettingsError(StaleError):
    """渡された印が今の公開の設定と合わない（読んだあとに、ほかで変えられた）。"""


def publish_settings_etag(settings: PublishSettings) -> str:
    """公開の設定の印（HTTP の ETag の形）。"""
    return etag_of_json(settings.to_json())


def publish_settings_view(publisher: SitePublisher) -> dict[str, Any]:
    """公開の設定（全部の本で共通）と、その印。"""
    settings = publisher.settings()
    return {**settings.to_json(), "etag": publish_settings_etag(settings)}


def save_publish_settings(
    publisher: SitePublisher, settings: PublishSettings, expected_etag: str
) -> dict[str, Any]:
    """公開の設定を置き換える。印が合わなければ StalePublishSettingsError（何も変えない）。"""
    if expected_etag != publish_settings_etag(publisher.settings()):
        raise StalePublishSettingsError(
            "公開の設定は、読んだあとにほかで変えられました。読み直してから変えてください"
        )
    publisher.save_settings(
        PublishSettings(repo_url=settings.repo_url.strip(), site_url=settings.site_url.strip())
    )
    return publish_settings_view(publisher)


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


def publish_book(
    supervisor: Supervisor, publisher: SitePublisher, book: Book, target: PublishTarget
) -> PublishResult:
    """本のサイトを、公開の先のブランチに置く。

    前に分かる問題は PublishError、ループが動いていれば BookBusyError（どちらも何も変えていない）。
    git が失敗したら PublishFailedError。
    """
    settings = publisher.settings()
    if not settings.repo_url:
        raise PublishError(NO_REPOSITORY)
    if not book.publish_slug:
        raise PublishError(NO_SLUG)
    if not (book.paths.site_dir / "index.html").is_file():
        raise PublishError(NO_SITE)
    branch = BRANCHES[target]
    timer = StepTimer()
    try:
        with tempfile.TemporaryDirectory(prefix="textbook-publish-") as temporary:
            snapshot = Path(temporary) / "site"
            supervisor.copy_site_while_idle(
                book,
                snapshot,
                prepare=lambda: prepare_publishing(supervisor, book, target, timer),
                timer=timer,
            )
            requirements = supervisor.open_book(book.root).intake.latest() or {}
            commit = publisher.publish(
                snapshot,
                book.publish_slug,
                book.name,
                branch,
                metadata=PublishMetadata.from_fields(requirements),
                timer=timer,
            )
        with timer.step("控えに送る"):
            push_quietly(supervisor.open_book(book.root))
    finally:
        logger.info("%s：%sにかかった時間：%s", book.id, TARGET_LABELS[target], timer.summary())
    return PublishResult(
        target=target,
        branch=branch,
        changed=commit.changed,
        commit=commit.commit,
        url=book_url(settings.site_url, target, book.publish_slug),
    )


def prepare_publishing(
    supervisor: Supervisor, book: Book, target: PublishTarget, timer: StepTimer | None = None
) -> None:
    """ループが止まっているあいだに、ページを組み直し、公開する本をバージョンの記録に残す（#86）。

    どのバージョンを公開したかが分かるよう、中身が同じでも区切りとして残す。
    """
    timer = timer or StepTimer()
    with timer.step("ページと CSS の組み直し"):
        rebuild_before_publishing(supervisor, book)
    # 控えに送るのは、見回りのロックを放してから（送るのに時間がかかっても、ループを待たせない）
    with timer.step("バージョンの記録"):
        record_version(
            supervisor.open_book(book.root),
            publish_message(TARGET_LABELS[target], BRANCHES[target]),
            allow_empty=True,
            push=False,
        )


def rebuild_before_publishing(supervisor: Supervisor, book: Book) -> None:
    """今の道具でページと CSS を組み直す。CSS を作れなければ、古いままで出さずに PublishError。"""
    problems = rebuild_site(supervisor.open_book(book.root))
    if problems:
        raise PublishError(REBUILD_FAILED + "；".join(problems[:3]))
