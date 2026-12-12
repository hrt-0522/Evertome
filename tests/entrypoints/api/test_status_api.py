"""本をまたいだ状態の API（#379）：本ごとの行・待ちで絞る・あなたの番の数。"""

from textbook_creator.delivery.domain.deployments import (
    Deployment,
    DeploymentAction,
    DeploymentStatus,
)
from textbook_creator.delivery.domain.publishing import PublishTarget
from textbook_creator.entrypoints.api.routers.status import publish_facts

from .conftest import patch_settings


def test_every_book_has_a_row_and_your_turn_is_counted_over_all(client, library):
    library.create("一冊め", book_id="first-book")
    library.create("二冊め", book_id="second-book")
    board = client.get("/api/v1/status").json()
    rows = {row["book_id"]: row for row in board["items"]}
    assert set(rows) == {"first-book", "second-book"}
    first = rows["first-book"]
    assert first["title"] == "一冊め"
    assert [item["id"] for item in first["your_turn"]] == ["requirements"]
    assert [wait["kind"] for wait in first["waits"]] == ["person"]
    assert first["place"] is None and first["set_aside"] == 0
    assert board["your_turn"] == 2


def test_filter_by_wait_keeps_the_count(client, library):
    library.create("一冊め", book_id="first-book")
    board = client.get("/api/v1/status", params={"wait": "quota"}).json()
    assert board["items"] == [] and board["your_turn"] == 1
    assert client.get("/api/v1/status", params={"wait": "nothing"}).status_code == 422


def test_the_book_summary_carries_your_turn(client, library):
    library.create("一冊め", book_id="first-book")
    summary = client.get("/api/v1/books/first-book").json()
    assert [item["id"] for item in summary["your_turn"]] == ["requirements"]


def test_each_row_carries_backup_and_publish(client, library, headers):
    """控えと公開の状態を本ごとに並べる（#101）。"""
    from textbook_creator.adapters.versioning.git_versioning import GitBookVersioning
    from textbook_creator.delivery.adapters.release_store import JsonlDeploymentLedger
    from textbook_creator.delivery.domain.deployments import (
        Deployment,
        DeploymentAction,
        DeploymentStatus,
    )
    from textbook_creator.delivery.domain.publishing import PublishTarget
    from textbook_creator.domain.layout import BookPaths

    book = library.create("一冊め", book_id="first-book")
    library.create("二冊め", book_id="second-book")
    assert patch_settings(client, book.id, headers, publish_slug="hon").status_code == 200
    versioning = GitBookVersioning(BookPaths(book.root))
    published = versioning.record("公開する", push=False)
    assert published is not None
    JsonlDeploymentLedger(library.books_dir / ".publish").append(
        Deployment(
            id="d1",
            environment=PublishTarget.PRODUCTION,
            slug="hon",
            book_id=book.id,
            release_id="r" * 64,
            book_version=published.commit,
            action=DeploymentAction.DEPLOY,
            started_at="2026-12-11T00:00:00+00:00",
            finished_at="2026-12-11T00:00:01+00:00",
            status=DeploymentStatus.SUCCEEDED,
        )
    )
    versioning.record("公開したあとに直す", allow_empty=True, push=False)

    rows = {row["book_id"]: row for row in client.get("/api/v1/status").json()["items"]}
    first, second = rows["first-book"], rows["second-book"]
    assert first["publish_slug"] == "hon"
    assert first["backup"]["state"] == "none"
    production = {item["target"]: item for item in first["publish"]}["production"]
    assert (production["book_version"], production["changes_since"]) == (published.commit, 1)
    assert second["publish_slug"] is None
    assert all(item["deployed_at"] is None for item in second["publish"])


def deployment(target, version, *, slug="hon", finished="2026-12-11T00:00:01+00:00", ok=True):
    return Deployment(
        id=f"{target}-{version}",
        environment=target,
        slug=slug,
        book_id="b",
        release_id="r" * 64,
        book_version=version,
        action=DeploymentAction.DEPLOY,
        started_at="2026-12-11T00:00:00+00:00",
        finished_at=finished,
        status=DeploymentStatus.SUCCEEDED if ok else DeploymentStatus.FAILED,
    )


def test_publish_facts_show_what_is_out_and_the_changes_after_it():
    history = [
        deployment(PublishTarget.PREVIEW, "v1"),
        deployment(PublishTarget.PRODUCTION, "v1", finished="2026-12-11T09:00:00+00:00"),
        deployment(PublishTarget.PREVIEW, "v2", finished="2026-12-12T09:00:00+00:00"),
        deployment(PublishTarget.PREVIEW, "v3", ok=False),
        deployment(PublishTarget.PRODUCTION, "x", slug="other"),
    ]
    since = {"v1": 5, "v2": 1}
    targets = publish_facts(history, "hon", since.get)
    assert [
        (item["target"], item["label"], item["book_version"], item["changes_since"])
        for item in targets
    ] == [("preview", "テスト公開", "v2", 1), ("production", "公開", "v1", 5)]
    assert targets[1]["deployed_at"] == "2026-12-11T09:00:00+00:00"


def test_publish_facts_for_a_book_never_published_are_empty():
    targets = publish_facts([], "hon", lambda version: 0)
    assert [(item["deployed_at"], item["changes_since"]) for item in targets] == [
        (None, None),
        (None, None),
    ]
    assert (
        publish_facts([deployment(PublishTarget.PREVIEW, "v1")], "", {}.get)[0]["deployed_at"]
        is None
    )  # 公開用の名前がなければ出していない
