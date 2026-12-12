"""配布の手順：置く・出す・上げる・戻す・消す・記録を読む（delivery/application/deployments.py。
#319）。

公開用リポジトリの口は作り物、成果物の置き場と配布の記録は本物のファイル
（delivery/adapters/release_store.py）。
"""

import tempfile
from datetime import UTC, datetime
from pathlib import Path

import pytest

from textbook_creator.common.timing import StepTimer
from textbook_creator.contracts.delivery import (
    ReleaseBook,
    ReleaseManifest,
    ReleaseMetadata,
    build_release,
    extract_release,
)
from textbook_creator.delivery.adapters.release_store import FileReleaseStore, JsonlDeploymentLedger
from textbook_creator.delivery.application.deployments import (
    Delivery,
    deployments_view,
    promote,
    roll_back,
    store_and_deploy,
)
from textbook_creator.delivery.domain.deployments import CannotRollBackError, NothingToPromoteError
from textbook_creator.delivery.domain.publishing import (
    BRANCHES,
    PublishCommit,
    PublishError,
    PublishSettings,
    PublishTarget,
    UnknownReleaseError,
)

SETTINGS = PublishSettings(
    repo_url="https://github.com/me/site.git", site_url="https://x.pages.dev"
)


class RecordingPublisher:
    def __init__(self, settings: PublishSettings = SETTINGS) -> None:
        self.current = settings
        self.calls: list[tuple[str, str, dict[str, str]]] = []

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
                path.relative_to(site).as_posix(): path.read_text(encoding="utf-8")
                for path in site.rglob("*")
                if path.is_file()
            }
        self.calls.append((BRANCHES[target], manifest.book.slug, files))
        return PublishCommit(changed=True, commit=f"c{len(self.calls)}")


@pytest.fixture
def publisher() -> RecordingPublisher:
    return RecordingPublisher()


@pytest.fixture
def delivery(tmp_path, publisher) -> Delivery:
    root = tmp_path / "publish"
    return Delivery(
        publisher=publisher,
        releases=FileReleaseStore(root),
        deployments=JsonlDeploymentLedger(root),
    )


def package(tmp_path: Path, text: str, slug: str = "devops") -> Path:
    """index.html が text のリリースのパッケージを作る。"""
    site = tmp_path / f"site-{slug}-{abs(hash(text))}"
    site.mkdir()
    (site / "index.html").write_text(text, encoding="utf-8")
    destination = site.with_suffix(".tar")
    build_release(
        site,
        destination,
        book=ReleaseBook(id=slug, slug=slug, title="DevOps", git_version="abc1234"),
        metadata=ReleaseMetadata(description="", audience="", goals=()),
        service_version="0.1.0",
        built_at=datetime(2026, 12, 11, tzinfo=UTC),
    )
    return destination


def test_deploy_stores_the_release_and_records_it(tmp_path, delivery, publisher):
    result = store_and_deploy(delivery, package(tmp_path, "一"), PublishTarget.PREVIEW)
    assert delivery.releases.release_ids() == [result.release_id]
    assert publisher.calls == [("preview", "devops", {"index.html": "一"})]
    [record] = delivery.deployments.history()
    assert (record.release_id, record.action, record.status, record.site_commit) == (
        result.release_id,
        "deploy",
        "succeeded",
        "c1",
    )


def test_promote_puts_the_preview_release_on_main_as_it_is(tmp_path, delivery, publisher):
    preview = store_and_deploy(delivery, package(tmp_path, "一"), PublishTarget.PREVIEW)
    result = promote(delivery, "devops")
    assert (result.branch, result.action, result.release_id) == (
        "main",
        "promote",
        preview.release_id,
    )
    assert publisher.calls[-1] == ("main", "devops", {"index.html": "一"})


def test_promote_without_a_preview_is_refused(delivery, publisher):
    with pytest.raises(NothingToPromoteError):
        promote(delivery, "devops")
    assert publisher.calls == []


def test_nothing_is_deployed_without_the_settings(tmp_path, delivery, publisher):
    publisher.current = PublishSettings()
    with pytest.raises(PublishError, match="リポジトリの URL"):
        store_and_deploy(delivery, package(tmp_path, "一"), PublishTarget.PREVIEW)
    assert delivery.deployments.history() == []


def test_roll_back_and_what_the_view_offers(tmp_path, delivery, publisher):
    first = store_and_deploy(delivery, package(tmp_path, "一"), PublishTarget.PREVIEW)
    second = store_and_deploy(delivery, package(tmp_path, "二"), PublishTarget.PREVIEW)
    view = deployments_view(delivery, "devops")
    preview = next(item for item in view["environments"] if item["target"] == "preview")
    assert preview["current"]["release_id"] == second.release_id
    assert [item["release_id"] for item in preview["rollback_candidates"]] == [first.release_id]

    roll_back(delivery, "devops", PublishTarget.PREVIEW, first.release_id)
    assert publisher.calls[-1] == ("preview", "devops", {"index.html": "一"})
    view = deployments_view(delivery, "devops")
    preview = next(item for item in view["environments"] if item["target"] == "preview")
    assert preview["current"]["action"] == "rollback"
    assert [item["release_id"] for item in preview["rollback_candidates"]] == [second.release_id]
    assert [item["action"] for item in view["history"]] == ["rollback", "deploy", "deploy"]
    production = next(item for item in view["environments"] if item["target"] == "production")
    assert production == {"target": "production", "current": None, "rollback_candidates": []}


def test_old_releases_are_removed_but_what_is_live_stays(tmp_path, delivery, monkeypatch):
    monkeypatch.setattr("textbook_creator.delivery.domain.deployments.KEEP_RELEASES", 2)
    from textbook_creator.delivery.domain import deployments

    monkeypatch.setattr(
        "textbook_creator.delivery.application.deployments.releases_to_keep",
        lambda history: deployments.releases_to_keep(history, keep=2),
    )
    first = store_and_deploy(delivery, package(tmp_path, "一"), PublishTarget.PREVIEW)
    promote(delivery, "devops")
    for text in ("二", "三", "四"):
        store_and_deploy(delivery, package(tmp_path, text), PublishTarget.PREVIEW)
    kept = delivery.releases.release_ids()
    assert len(kept) == 3 and first.release_id in kept  # 公開に出ている一は残る
    with pytest.raises(CannotRollBackError, match="もう残っていない"):
        roll_back(delivery, "devops", PublishTarget.PREVIEW, removed(delivery, kept))


def removed(delivery: Delivery, kept: list[str]) -> str:
    """前にテスト公開に出したが、置き場から消えたリリース。"""
    return next(
        item.release_id for item in delivery.deployments.history() if item.release_id not in kept
    )


def test_the_store_refuses_unknown_or_odd_release_ids(tmp_path):
    store = FileReleaseStore(tmp_path)
    for release_id in ("0" * 64, "../x", ""):
        with pytest.raises(UnknownReleaseError):
            store.path(release_id)


def test_putting_the_same_release_twice_keeps_one_file(tmp_path, delivery):
    tar = package(tmp_path, "一")
    one = delivery.releases.put(tar)
    two = delivery.releases.put(tar)
    assert one.release_id == two.release_id
    assert delivery.releases.release_ids() == [one.release_id]
