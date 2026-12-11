"""公開のうち生成が受け持つところ（#74。docs/design/delivery.md）。

生成は「公開できる本のサイトの写し」を作って渡すだけで、どこへ出すかは配布の基盤が決める。
1. 公開用の名前・site/index.html があるかを確かめる
2. ループが動いていないことを確かめ、そのあいだに、今の道具でページと CSS を組み直し（#82）、
   公開する本をバージョンの記録に残してから（#86）、site/ を一時の場所へ写す
3. 出し終えたら、本の控えに送る（push_backup）

公開用の名前（本の設定）の決め方もここに置く。
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from textbook_creator.application.site.rebuild import rebuild_site
from textbook_creator.application.supervisor import Supervisor
from textbook_creator.application.versioning import push_quietly, record_version
from textbook_creator.common.timing import StepTimer
from textbook_creator.domain.book import Book
from textbook_creator.domain.ports import BookCatalog
from textbook_creator.domain.publishing import check_slug

NO_SLUG = "公開用の名前（URL に使う英小文字の名前）が決まっていません。先に入れてください"
NO_SITE = "書き出した本（site/index.html）がありません。章を書いて書き出してから公開してください"
REBUILD_FAILED = "ページを組み直せなかったので、公開をやめました（何も公開していません）："


class NotReadyToPublishError(Exception):
    """公開の前に分かる生成の側の問題（名前がない・site/ がない・組み直せない）。何も出さない。"""


@dataclass(frozen=True)
class PublishSource:
    """配布に渡す、本のサイトの写しの説明。紹介の項目は確定済みの要件書から取る。"""

    slug: str
    title: str
    description: str = ""
    audience: str = ""
    goals: tuple[str, ...] = ()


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
    """写す前に分かる問題を確かめる。あれば NotReadyToPublishError（何も変えない）。"""
    if not book.publish_slug:
        raise NotReadyToPublishError(NO_SLUG)
    if not (book.paths.site_dir / "index.html").is_file():
        raise NotReadyToPublishError(NO_SITE)


def snapshot_site(
    supervisor: Supervisor,
    book: Book,
    destination: Path,
    *,
    version_message: str,
    timer: StepTimer | None = None,
) -> PublishSource:
    """本のサイトを組み直して destination に写し、配布に渡す説明を返す。

    前に分かる問題は NotReadyToPublishError、ループが動いていれば BookBusyError
    （どちらも何も変えていない）。version_message は、公開する本をバージョンの記録に残すときの文。
    """
    check_ready_to_publish(book)
    timer = timer or StepTimer()
    supervisor.copy_site_while_idle(
        book,
        destination,
        prepare=lambda: prepare_snapshot(supervisor, book, version_message, timer),
        timer=timer,
    )
    requirements = supervisor.open_book(book.root).intake.latest() or {}
    return PublishSource(slug=book.publish_slug, title=book.name, **introduction(requirements))


def push_backup(supervisor: Supervisor, book: Book, timer: StepTimer | None = None) -> None:
    """公開した本のバージョンを、控えに送る（#86。送れなくても公開は失敗にしない）。"""
    with (timer or StepTimer()).step("控えに送る"):
        push_quietly(supervisor.open_book(book.root))


def prepare_snapshot(
    supervisor: Supervisor, book: Book, version_message: str, timer: StepTimer | None = None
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
            supervisor.open_book(book.root), version_message, allow_empty=True, push=False
        )


def rebuild_before_publishing(supervisor: Supervisor, book: Book) -> None:
    """今の道具でページと CSS を組み直す。CSS を作れなければ、古いままで出さずに断る。"""
    problems = rebuild_site(supervisor.open_book(book.root))
    if problems:
        raise NotReadyToPublishError(REBUILD_FAILED + "；".join(problems[:3]))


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
