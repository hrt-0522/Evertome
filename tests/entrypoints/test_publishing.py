"""テスト公開・公開・戻すの流れ（entrypoints/publishing.py。#74・#319）と、その部品。

生成の側（application/publishing.py・domain/publishing.py）と配布の側
（delivery/application/publishing.py・delivery/domain/publishing.py）を組み合わせて確かめる。

公開用リポジトリの口は作り物にして、手順（名前の検査・写しを渡す・テスト公開のものを上げる・
戻す・配布の記録）を確かめる。成果物の置き場と配布の記録は本物のファイル。
本物の git と組み合わせたテストは tests/delivery/adapters/test_git_publisher.py。
"""

import logging
import tempfile
from collections.abc import Callable
from pathlib import Path

import pytest

from textbook_creator.adapters.storage.library import Library
from textbook_creator.application.publishing import (
    NotReadyToPublishError,
    SlugTakenError,
    set_publish_slug,
)
from textbook_creator.application.supervisor import Supervisor
from textbook_creator.common.timing import StepTimer
from textbook_creator.contracts.delivery import ReleaseManifest, extract_release
from textbook_creator.delivery.adapters.release_store import FileReleaseStore, JsonlDeploymentLedger
from textbook_creator.delivery.application.deployments import Delivery
from textbook_creator.delivery.domain.deployments import (
    CannotRollBackError,
    NothingToPromoteError,
)
from textbook_creator.delivery.domain.publishing import (
    BRANCHES,
    PublishCommit,
    PublishError,
    PublishFailedError,
    PublishMetadata,
    PublishSettings,
    PublishTarget,
    book_url,
)
from textbook_creator.domain.book import Book
from textbook_creator.domain.publishing import check_slug
from textbook_creator.entrypoints.bootstrap import open_book
from textbook_creator.entrypoints.publishing import publish_book, roll_back_book


class IdleLauncher:
    """ループのプロセスを起こさない口。alive_pids に入れた本は動いていることにする。"""

    def __init__(self) -> None:
        self.running: dict[str, int] = {}

    def spawn(self, book: Book, subcommand: str, graph: str) -> int:
        raise AssertionError("公開でループを起こしてはいけない")

    def child_pid(self, book: Book) -> int | None:
        return self.running.get(book.id)

    def alive(self, pid: int) -> bool:
        return True

    def newest_code_time(self) -> float:
        return 0.0


class RecordingPublisher:
    """受け取った写しの中身を覚える口。"""

    def __init__(self, settings: PublishSettings) -> None:
        self.current = settings
        self.calls: list[dict] = []
        self.metadata: list[PublishMetadata | None] = []

    def settings(self) -> PublishSettings:
        return self.current

    def save_settings(self, settings: PublishSettings) -> None:
        self.current = settings

    def publish(
        self,
        package: Path,
        manifest: ReleaseManifest,
        target: PublishTarget,
        *,
        timer: StepTimer | None = None,
    ) -> PublishCommit:
        with tempfile.TemporaryDirectory() as temporary:
            site = Path(temporary) / "site"
            extract_release(package, site)
            files = {
                path.relative_to(site).as_posix(): path.read_bytes().decode("utf-8", "replace")
                for path in site.rglob("*")
                if path.is_file()
            }
        self.calls.append(
            {
                "files": files,
                "slug": manifest.book.slug,
                "title": manifest.book.title,
                "branch": BRANCHES[target],
            }
        )
        self.metadata.append(
            PublishMetadata(
                description=manifest.metadata.description,
                audience=manifest.metadata.audience,
                goals=manifest.metadata.goals,
            )
        )
        return PublishCommit(changed=True, commit="abc123")


SETTINGS = PublishSettings(
    repo_url="https://github.com/me/site.git", site_url="https://x.pages.dev"
)


@pytest.fixture
def library(tmp_path) -> Library:
    return Library(tmp_path / "books")


@pytest.fixture
def launcher() -> IdleLauncher:
    return IdleLauncher()


@pytest.fixture
def supervisor(library, launcher) -> Supervisor:
    return Supervisor(library, launcher, open_book)


@pytest.fixture
def deliver(tmp_path) -> Callable[[RecordingPublisher], Delivery]:
    """作り物の公開用リポジトリの口に、本物の成果物の置き場と配布の記録を組み合わせる。

    置き場と記録は、テストの中で 1 か所（何度呼んでも同じ）。
    """
    root = tmp_path / "delivery"

    def make(publisher: RecordingPublisher) -> Delivery:
        return Delivery(
            publisher=publisher,
            releases=FileReleaseStore(root),
            deployments=JsonlDeploymentLedger(root),
        )

    return make


def book_with_site(library: Library, name: str = "DevOps", slug: str = "devops") -> Book:
    """設計書と 2 章の原稿があり、書き出しも済んだ本（公開は本のバージョンから作り直す。#318）。"""
    from book_fixtures import write_two_chapter_book

    book = library.create(name, simulate=True)
    write_two_chapter_book(book.root)
    site = book.paths.site_dir
    (site / "chapters").mkdir(parents=True, exist_ok=True)
    (site / "index.html").write_text("書き出し済みの目次", encoding="utf-8")
    return library.set_publish_slug(book, slug) if slug else book


# ---- 規則 ----


@pytest.mark.parametrize("slug", ["devops", "ai-ml-intro", "a", "x1"])
def test_check_slug_accepts_lowercase_letters_digits_and_hyphens(slug):
    assert check_slug(f" {slug} ") == slug


@pytest.mark.parametrize("slug", ["", "DevOps", "ai_ml", "-a", "a-", "入門", "a/b", "a" * 64])
def test_check_slug_refuses_anything_else(slug):
    with pytest.raises(ValueError, match="英小文字"):
        check_slug(slug)


def test_book_url_for_each_target():
    site = "https://my-books-x7k2.pages.dev"
    assert book_url(site, PublishTarget.PRODUCTION, "devops") == f"{site}/devops/"
    assert (
        book_url(site + "/", PublishTarget.PREVIEW, "devops")
        == "https://preview.my-books-x7k2.pages.dev/devops/"
    )
    assert book_url("", PublishTarget.PRODUCTION, "devops") is None
    # 自分のドメインでは、テスト公開の URL を決められない
    assert book_url("https://books.example.com", PublishTarget.PREVIEW, "devops") is None


# ---- 公開用の名前 ----


def test_set_publish_slug_refuses_a_slug_another_book_uses(library):
    first = library.create("一冊目")
    second = library.create("二冊目")
    set_publish_slug(library, first, "devops")
    with pytest.raises(SlugTakenError, match="一冊目"):
        set_publish_slug(library, second, "devops")
    # 同じ本に同じ名前を入れ直すのはよい
    assert set_publish_slug(library, library.get(first.id), "devops").publish_slug == "devops"


def test_set_publish_slug_refuses_a_slug_that_breaks_the_rule(library):
    book = library.create("本")
    with pytest.raises(ValueError, match="英小文字"):
        set_publish_slug(library, book, "DevOps")


# ---- 公開 ----


def test_preview_builds_a_release_and_production_promotes_it_without_rebuilding(
    library, supervisor, deliver
):
    book = book_with_site(library)
    publisher = RecordingPublisher(SETTINGS)
    delivery = deliver(publisher)
    result = publish_book(supervisor, delivery, book, PublishTarget.PREVIEW)
    [call] = publisher.calls
    assert {key: call[key] for key in ("slug", "title", "branch")} == {
        "slug": "devops",
        "title": "DevOps",
        "branch": "preview",
    }
    # 本のフォルダの site/ ではなく、本のバージョンから作り直したもの
    assert call["files"]["index.html"] != "書き出し済みの目次"
    assert {"chapters/ch01.html", "chapters/ch02.html", "assets/book.css"} <= set(call["files"])
    versioning = supervisor.open_book(book.root).versioning
    [recorded] = [entry.commit for entry in versioning.entries()][:1]
    assert result.to_json() == {
        "target": "preview",
        "target_label": "テスト公開",
        "branch": "preview",
        "changed": True,
        "commit": "abc123",
        "url": "https://preview.x.pages.dev/devops/",
        "release_id": result.release_id,
        "book_version": recorded,
        "action": "deploy",
    }
    assert delivery.releases.release_ids() == [result.release_id]

    # テスト公開のあとに本が変わっても、公開はテスト公開で見たものをそのまま出す
    draft = book.paths.draft_path("ch01")
    draft.write_text(draft.read_text(encoding="utf-8") + "\n\n後から足した段落", encoding="utf-8")
    entries_before = len(versioning.entries())
    production = publish_book(supervisor, delivery, book, PublishTarget.PRODUCTION)
    assert publisher.calls[-1]["branch"] == "main"
    assert publisher.calls[-1]["files"] == call["files"]
    assert (production.url, production.action) == ("https://x.pages.dev/devops/", "promote")
    assert production.release_id == result.release_id
    assert len(versioning.entries()) == entries_before  # 作り直さないので、記録も足さない
    # どのバージョンをテスト公開したかが、本のバージョンの記録に残る（中身が同じでも。#86）
    assert versioning.entries()[0].message == (
        "これまでの本をバージョンの記録に入れる（テスト公開する（公開用リポジトリの preview））"
    )
    history = delivery.deployments.history()
    assert [(item.environment, item.action, item.status) for item in history] == [
        ("preview", "deploy", "succeeded"),
        ("production", "promote", "succeeded"),
    ]
    assert all(item.release_id == result.release_id for item in history)


def test_production_needs_a_preview_first(library, supervisor, deliver):
    book = book_with_site(library)
    publisher = RecordingPublisher(SETTINGS)
    with pytest.raises(NothingToPromoteError, match="先に「テスト公開」"):
        publish_book(supervisor, deliver(publisher), book, PublishTarget.PRODUCTION)
    assert publisher.calls == []


def test_roll_back_deploys_an_earlier_release_again(library, supervisor, deliver):
    book = book_with_site(library)
    publisher = RecordingPublisher(SETTINGS)
    delivery = deliver(publisher)
    first = publish_book(supervisor, delivery, book, PublishTarget.PREVIEW)
    draft = book.paths.draft_path("ch01")
    draft.write_text(draft.read_text(encoding="utf-8") + "\n\n直した段落", encoding="utf-8")
    second = publish_book(supervisor, delivery, book, PublishTarget.PREVIEW)
    assert second.release_id != first.release_id

    result = roll_back_book(delivery, book, PublishTarget.PREVIEW, first.release_id)
    assert (result.action, result.release_id) == ("rollback", first.release_id)
    assert publisher.calls[-1]["files"] == publisher.calls[0]["files"]
    # 戻したあとの公開は、戻したリリースを上げる
    production = publish_book(supervisor, delivery, book, PublishTarget.PRODUCTION)
    assert production.release_id == first.release_id


def test_roll_back_refuses_a_release_never_deployed_to_that_target(library, supervisor, deliver):
    book = book_with_site(library)
    publisher = RecordingPublisher(SETTINGS)
    delivery = deliver(publisher)
    preview = publish_book(supervisor, delivery, book, PublishTarget.PREVIEW)
    with pytest.raises(CannotRollBackError, match="出したことがない"):
        roll_back_book(delivery, book, PublishTarget.PRODUCTION, preview.release_id)
    assert len(publisher.calls) == 1


def test_publish_logs_how_long_each_step_took(library, supervisor, deliver, caplog):
    book = book_with_site(library)
    with caplog.at_level(logging.INFO, logger="textbook_creator.entrypoints.publishing"):
        publish_book(supervisor, deliver(RecordingPublisher(SETTINGS)), book, PublishTarget.PREVIEW)
    [line] = [
        record.getMessage() for record in caplog.records if "かかった時間" in record.getMessage()
    ]
    assert line.startswith(f"{book.id}：テスト公開にかかった時間：全体 ")
    for step in (
        "見回りのロックを待つ",
        "バージョンの記録",
        "本のバージョンを取り出す",
        "サイトを作り直す",
        "リリースを作る",
        "リリースを置く",
        "控えに送る",
    ):
        assert f"{step} " in line


def test_a_failed_publish_is_recorded_and_still_logs_the_time_spent(
    library, supervisor, deliver, caplog
):
    book = book_with_site(library)

    class FailingPublisher(RecordingPublisher):
        def publish(self, *args, **kwargs) -> PublishCommit:
            raise PublishFailedError("push が失敗しました")

    delivery = deliver(FailingPublisher(SETTINGS))
    with (
        caplog.at_level(logging.INFO, logger="textbook_creator.entrypoints.publishing"),
        pytest.raises(PublishFailedError),
    ):
        publish_book(supervisor, delivery, book, PublishTarget.PREVIEW)
    assert any("テスト公開にかかった時間" in record.getMessage() for record in caplog.records)
    [failed] = delivery.deployments.history()
    assert (failed.status, failed.error) == ("failed", "push が失敗しました")
    # 失敗した 1 回は、今出ているものにならない（公開には上げられない）
    with pytest.raises(NothingToPromoteError):
        publish_book(supervisor, delivery, book, PublishTarget.PRODUCTION)


@pytest.mark.parametrize(
    ("settings", "slug", "has_site", "message"),
    [
        (PublishSettings(), "devops", True, "リポジトリの URL"),
        (SETTINGS, "", True, "公開用の名前"),
        (SETTINGS, "devops", False, "site/index.html"),
    ],
)
def test_publish_refuses_before_touching_the_repository(
    library, supervisor, deliver, settings, slug, has_site, message
):
    book = book_with_site(library, slug=slug) if has_site else library.create("本")
    if not has_site and slug:
        book = library.set_publish_slug(book, slug)
    publisher = RecordingPublisher(settings)
    delivery = deliver(publisher)
    with pytest.raises((PublishError, NotReadyToPublishError), match=message):
        publish_book(supervisor, delivery, book, PublishTarget.PREVIEW)
    assert publisher.calls == []
    assert delivery.deployments.history() == []


def test_publish_while_the_loop_runs_uses_the_last_recorded_version(
    library, supervisor, launcher, deliver
):
    """ループは止めず、待たせもしない。ループが最後に記録した本のバージョンから作る（#318）。"""
    book = book_with_site(library)
    publish_book(supervisor, deliver(RecordingPublisher(SETTINGS)), book, PublishTarget.PREVIEW)
    versioning = supervisor.open_book(book.root).versioning
    recorded = [entry.commit for entry in versioning.entries()]

    # ループが原稿を書き換えている途中（まだ記録していない）
    draft = book.paths.draft_path("ch01")
    draft.write_text(draft.read_text(encoding="utf-8") + "\n\n書きかけの段落", encoding="utf-8")
    launcher.running[book.id] = 4321
    publisher = RecordingPublisher(SETTINGS)
    publish_book(supervisor, deliver(publisher), book, PublishTarget.PREVIEW)

    assert "書きかけの段落" not in publisher.calls[0]["files"]["chapters/ch01.html"]
    assert [entry.commit for entry in versioning.entries()] == recorded  # 記録を足さない


def test_publish_while_told_to_run_does_not_record(library, supervisor, deliver):
    book = book_with_site(library)
    publish_book(supervisor, deliver(RecordingPublisher(SETTINGS)), book, PublishTarget.PREVIEW)
    versioning = supervisor.open_book(book.root).versioning
    count = len(versioning.entries())
    supervisor.save_state(book, desired="running")
    publish_book(supervisor, deliver(RecordingPublisher(SETTINGS)), book, PublishTarget.PREVIEW)
    assert len(versioning.entries()) == count


def test_publish_needs_a_recorded_version_while_the_loop_runs(
    library, supervisor, launcher, deliver
):
    book = book_with_site(library)
    launcher.running[book.id] = 4321
    publisher = RecordingPublisher(SETTINGS)
    with pytest.raises(NotReadyToPublishError, match="記録がまだありません"):
        publish_book(supervisor, deliver(publisher), book, PublishTarget.PREVIEW)
    assert publisher.calls == []


def test_the_same_book_version_gives_the_same_release(library, supervisor, launcher, deliver):
    """同じ本のバージョンからは、同じリリース（同じ指紋・同じ中身）ができる。"""
    book = book_with_site(library)
    first = RecordingPublisher(SETTINGS)
    one = publish_book(supervisor, deliver(first), book, PublishTarget.PREVIEW)
    launcher.running[book.id] = 4321  # 記録を足さずに、同じバージョンからもう一度作る
    second = RecordingPublisher(SETTINGS)
    two = publish_book(supervisor, deliver(second), book, PublishTarget.PREVIEW)
    assert first.calls[0]["files"] == second.calls[0]["files"]
    assert one.release_id == two.release_id


def test_publish_passes_the_introduction_from_the_committed_requirements(
    library, supervisor, deliver
):
    """確定した要件書の説明・対象者・目標を、Reading Room の紹介として渡す（#78）。"""
    book = book_with_site(library)
    open_book(book.root).intake.commit(
        {"theme": "DevOps の入門", "audience": "開発者", "goals": ["CI を組める", " "]}
    )
    publisher = RecordingPublisher(SETTINGS)
    publish_book(supervisor, deliver(publisher), book, PublishTarget.PREVIEW)
    assert publisher.metadata == [
        PublishMetadata(description="DevOps の入門", audience="開発者", goals=("CI を組める",))
    ]


def test_publish_without_committed_requirements_passes_an_empty_introduction(
    library, supervisor, deliver
):
    book = book_with_site(library)
    publisher = RecordingPublisher(SETTINGS)
    publish_book(supervisor, deliver(publisher), book, PublishTarget.PREVIEW)
    assert publisher.metadata == [PublishMetadata()]


# ---- 公開の前の組み直し（#82） ----


def book_with_design(library: Library) -> Book:
    """設計書と原稿があり、まだページを組み直していない本（古い作りの site/ だけがある）。"""
    from book_fixtures import REQUIREMENTS, write_two_chapter_book

    book = library.create("本", simulate=True)
    open_book(book.root).intake.commit(REQUIREMENTS)
    paths = write_two_chapter_book(book.root)
    draft = paths.draft_path("ch01")
    draft.write_text(
        draft.read_text(encoding="utf-8") + "<pre><code>print(1)\n</code></pre>", encoding="utf-8"
    )
    (paths.site_dir).mkdir(parents=True, exist_ok=True)
    (paths.site_dir / "index.html").write_text("古い目次", encoding="utf-8")
    return library.set_publish_slug(book, "book")


def test_publish_rebuilds_pages_and_stylesheet_with_the_current_tool(library, supervisor, deliver):
    book = book_with_design(library)
    publisher = RecordingPublisher(SETTINGS)
    publish_book(supervisor, deliver(publisher), book, PublishTarget.PREVIEW)

    files = publisher.calls[0]["files"]
    assert files["index.html"] != "古い目次"
    assert 'class="code-copy"' in files["chapters/ch01.html"]
    assert "assets/book.css" in files
    assert "assets/copy-code.js" in files


class FailingRenderer:
    def build_stylesheet(self, paths) -> list[str]:
        return ["CSS を作れなかった：壊れた設定"]

    def render_figures(self, paths, sources) -> list[str]:
        return []


def test_publish_stops_when_the_stylesheet_cannot_be_built(library, launcher, deliver):
    from dataclasses import replace

    book = book_with_design(library)
    failing = Supervisor(
        library, launcher, lambda root: replace(open_book(root), renderer=FailingRenderer())
    )
    publisher = RecordingPublisher(SETTINGS)
    with pytest.raises(NotReadyToPublishError, match="壊れた設定"):
        publish_book(failing, deliver(publisher), book, PublishTarget.PREVIEW)
    assert publisher.calls == []
