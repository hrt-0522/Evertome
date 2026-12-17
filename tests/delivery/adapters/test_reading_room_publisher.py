"""テスト公開・公開・戻すを、GitHub の API だけで reading-room に出す（#417）。

delivery/adapters/reading_room.py。GitHub は作り物（tests/reading_room_fakes.py）にする。
Cloudflare Pages は reading-room の main（本番）と preview（テスト公開）を見て組み立てる
（reading-room の ADR 0003）ので、ここで確かめるのは GitHub に置いたものだけ。
"""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from reading_room_fakes import EMPTY_ENVIRONMENT, FakeGitHub

from evertome.contracts.delivery import (
    ReleaseBook,
    ReleaseManifest,
    ReleaseMetadata,
    build_release,
)
from evertome.delivery.adapters.reading_room import (
    HttpRequest,
    ReadingRoomPublisher,
    repository_name,
)
from evertome.delivery.domain.ports import SitePublisher
from evertome.delivery.domain.publishing import (
    PublishFailedError,
    PublishSettings,
    PublishTarget,
)

SETTINGS = PublishSettings(
    repo_url="https://github.com/hrt-0522/reading-room", site_url="https://x.pages.dev"
)
TOKEN = "gho_test"


def make_release(
    tmp_path: Path, slug: str = "devops", text: str = ""
) -> tuple[Path, ReleaseManifest]:
    site = tmp_path / f"site-{slug}{len(text)}"
    site.mkdir()
    (site / "index.html").write_text(slug + text, encoding="utf-8")
    package = tmp_path / f"{slug}{len(text)}.tar"
    manifest = build_release(
        site,
        package,
        book=ReleaseBook(id=slug, slug=slug, title="本", git_version="a5caa41"),
        metadata=ReleaseMetadata(),
        service_version="0.1.0",
        built_at=datetime(2026, 12, 12, tzinfo=UTC),
    )
    return package, manifest


def make_publisher(tmp_path: Path, github: HttpRequest) -> ReadingRoomPublisher:
    publisher = ReadingRoomPublisher(
        tmp_path / "books" / ".publish", token=lambda: TOKEN, http=github
    )
    publisher.save_settings(SETTINGS)
    return publisher


def tag(manifest: ReleaseManifest) -> str:
    return f"release-{manifest.release_id[:12]}"


def test_is_a_site_publisher(tmp_path):
    assert isinstance(make_publisher(tmp_path, FakeGitHub()), SitePublisher)


@pytest.mark.parametrize(
    "written",
    [
        "https://github.com/hrt-0522/reading-room",
        "https://github.com/hrt-0522/reading-room.git",
        "https://github.com/hrt-0522/reading-room/",
        "git@github.com:hrt-0522/reading-room.git",
        "hrt-0522/reading-room",
    ],
)
def test_repository_name_from_what_the_settings_say(written):
    assert repository_name(written) == "hrt-0522/reading-room"


@pytest.mark.parametrize("written", ["", "https://example.com/a/b", "reading-room", "/tmp/x.git"])
def test_repository_name_refuses_anything_but_github(written):
    with pytest.raises(PublishFailedError, match="GitHub"):
        repository_name(written)


def test_preview_uploads_the_release_writes_staging_and_moves_preview(tmp_path):
    github = FakeGitHub()
    package, manifest = make_release(tmp_path)
    result = make_publisher(tmp_path, github).publish(package, manifest, PublishTarget.PREVIEW)

    assert github.asset(tag(manifest), f"{manifest.release_id}.tar") == package.read_bytes()
    assert github.books("main", "staging") == {"devops": {"release_id": manifest.release_id}}
    assert github.books("main", "production") == {}
    assert "staging" in github.head_message()
    # Pages は preview のブランチでテスト公開を組み立てる
    assert github.refs["preview"] == github.refs["main"]
    assert result.changed and result.commit == github.refs["main"]
    assert set(github.tokens) == {f"Bearer {TOKEN}"}


def test_production_writes_production_and_leaves_preview_alone(tmp_path):
    github = FakeGitHub()
    publisher = make_publisher(tmp_path, github)
    package, manifest = make_release(tmp_path)
    publisher.publish(package, manifest, PublishTarget.PREVIEW)
    preview = github.refs["preview"]

    result = publisher.publish(package, manifest, PublishTarget.PRODUCTION)
    assert github.books("main", "production") == {"devops": {"release_id": manifest.release_id}}
    assert github.refs["preview"] == preview
    assert result.changed and result.commit == github.refs["main"]
    # 同じリリースは置き直さない
    uploads = [path for method, path in github.calls if "/assets" in path]
    assert len(uploads) == 1


def test_other_books_stay_in_the_desired_state(tmp_path):
    github = FakeGitHub()
    publisher = make_publisher(tmp_path, github)
    first, first_manifest = make_release(tmp_path, "devops")
    second, second_manifest = make_release(tmp_path, "llm-intro")
    publisher.publish(first, first_manifest, PublishTarget.PREVIEW)
    publisher.publish(second, second_manifest, PublishTarget.PREVIEW)
    assert set(github.books("main", "staging")) == {"devops", "llm-intro"}
    assert set(github.books("preview", "staging")) == {"devops", "llm-intro"}


@pytest.mark.parametrize(
    ("target", "environment"),
    [
        (PublishTarget.PREVIEW, "staging"),
        (PublishTarget.PRODUCTION, "production"),
    ],
)
def test_a_missing_environment_file_is_created(tmp_path, target, environment):
    github = FakeGitHub()
    del github.commits[github.refs["main"]][f"environments/{environment}.json"]
    package, manifest = make_release(tmp_path)

    make_publisher(tmp_path, github).publish(package, manifest, target)

    assert github.books("main", environment) == {"devops": {"release_id": manifest.release_id}}


def test_a_concurrent_environment_file_creation_is_retried(tmp_path):
    github = FakeGitHub()
    del github.commits[github.refs["main"]]["environments/staging.json"]
    created_elsewhere = False

    def create_elsewhere_then_reject(method, url, headers, body):
        nonlocal created_elsewhere
        if (
            method == "PUT"
            and "/contents/environments/staging.json" in url
            and not created_elsewhere
        ):
            created_elsewhere = True
            github.push_elsewhere("environments/staging.json", EMPTY_ENVIRONMENT)
            github.fail("PUT", "/contents/environments/staging.json", 422)
        return github(method, url, headers, body)

    package, manifest = make_release(tmp_path)

    make_publisher(tmp_path, create_elsewhere_then_reject).publish(
        package, manifest, PublishTarget.PREVIEW
    )

    assert github.books("main", "staging") == {"devops": {"release_id": manifest.release_id}}


def test_a_non_conflicting_422_while_creating_an_environment_is_reported(tmp_path):
    github = FakeGitHub()
    before = github.refs["main"]
    del github.commits[before]["environments/staging.json"]
    github.fail("PUT", "/contents/environments/staging.json", 422)
    package, manifest = make_release(tmp_path)

    with pytest.raises(PublishFailedError, match="PUT.*staging.json.*422.*作り物が断りました"):
        make_publisher(tmp_path, github).publish(package, manifest, PublishTarget.PREVIEW)

    assert github.refs["main"] == before
    assert "environments/staging.json" not in github.commits[before]
    assert "preview" not in github.refs


def test_same_release_again_makes_no_new_commit(tmp_path):
    github = FakeGitHub()
    publisher = make_publisher(tmp_path, github)
    package, manifest = make_release(tmp_path)
    publisher.publish(package, manifest, PublishTarget.PREVIEW)
    before = github.refs["main"]
    again = publisher.publish(package, manifest, PublishTarget.PREVIEW)
    assert github.refs["main"] == before
    assert not again.changed and again.commit == before


def test_changes_made_elsewhere_are_kept(tmp_path):
    """殻を GitHub で直したあとでも、そのコミットの上に書く。"""
    github = FakeGitHub()
    github.push_elsewhere("README.md", "殻を直した")
    package, manifest = make_release(tmp_path)
    make_publisher(tmp_path, github).publish(package, manifest, PublishTarget.PREVIEW)
    assert github.commits[github.refs["main"]]["README.md"] == "殻を直した"


def test_a_concurrent_commit_is_retried(tmp_path):
    """書く直前にほかのコミットが入ったら（409）、読み直して書き直す。"""
    github = FakeGitHub()
    github.fail("PUT", "/contents/environments/staging.json", 409)
    package, manifest = make_release(tmp_path)
    make_publisher(tmp_path, github).publish(package, manifest, PublishTarget.PREVIEW)
    assert github.books("main", "staging") == {"devops": {"release_id": manifest.release_id}}


def test_a_half_uploaded_asset_is_uploaded_again(tmp_path):
    github = FakeGitHub()
    package, manifest = make_release(tmp_path)
    publisher = make_publisher(tmp_path, github)
    github.fail("PUT", "/contents/", 500)
    with pytest.raises(PublishFailedError):
        publisher.publish(package, manifest, PublishTarget.PREVIEW)
    github.releases[tag(manifest)].assets[f"{manifest.release_id}.tar"] = b"broken"
    publisher.publish(package, manifest, PublishTarget.PREVIEW)
    assert github.asset(tag(manifest), f"{manifest.release_id}.tar") == package.read_bytes()


def test_failure_before_the_commit_leaves_the_desired_state_as_it_was(tmp_path):
    github = FakeGitHub()
    before = github.refs["main"]
    github.fail("POST", "/releases", 500)
    package, manifest = make_release(tmp_path)
    with pytest.raises(PublishFailedError, match="500"):
        make_publisher(tmp_path, github).publish(package, manifest, PublishTarget.PREVIEW)
    assert github.refs["main"] == before
    assert "preview" not in github.refs


def test_an_unauthorized_token_says_how_to_fix_it(tmp_path):
    github = FakeGitHub()
    github.fail("GET", "/releases/tags/", 401)
    package, manifest = make_release(tmp_path)
    with pytest.raises(PublishFailedError, match="gh auth login"):
        make_publisher(tmp_path, github).publish(package, manifest, PublishTarget.PREVIEW)


def test_an_environment_permission_error_is_not_treated_as_a_missing_file(tmp_path):
    github = FakeGitHub()
    before = github.refs["main"]
    github.fail("GET", "/contents/environments/staging.json", 403)
    package, manifest = make_release(tmp_path)

    with pytest.raises(PublishFailedError, match="403.*gh auth login"):
        make_publisher(tmp_path, github).publish(package, manifest, PublishTarget.PREVIEW)

    assert github.refs["main"] == before
    assert "preview" not in github.refs
    assert not any(
        method == "PUT" and path.endswith("/contents/environments/staging.json")
        for method, path in github.calls
    )


def test_without_settings_nothing_is_sent(tmp_path):
    github = FakeGitHub()
    publisher = ReadingRoomPublisher(tmp_path / "publish", token=lambda: TOKEN, http=github)
    package, manifest = make_release(tmp_path)
    with pytest.raises(PublishFailedError, match="リポジトリ"):
        publisher.publish(package, manifest, PublishTarget.PREVIEW)
    assert github.calls == []


def test_settings_round_trip(tmp_path):
    publisher = make_publisher(tmp_path, FakeGitHub())
    assert publisher.settings() == SETTINGS
