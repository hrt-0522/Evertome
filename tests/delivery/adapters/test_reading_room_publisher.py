"""テスト公開・公開・戻すの先を Reading Room にする（delivery/adapters/reading_room.py。#416）。

Reading Room の手元の写しは本物の git（GitHub の代わりに手元の bare リポジトリ）。
組み立てて出す reading-room deploy（reading-room #7）は、別のリポジトリの道具なので作り物にし、
渡したコマンドと、そのときの望む状態のファイルを覚える。
"""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

from textbook_creator.contracts.delivery import (
    ReleaseBook,
    ReleaseManifest,
    ReleaseMetadata,
    build_release,
)
from textbook_creator.delivery.adapters.reading_room import ReadingRoomPublisher, run_command
from textbook_creator.delivery.domain.ports import SitePublisher
from textbook_creator.delivery.domain.publishing import (
    PublishFailedError,
    PublishSettings,
    PublishTarget,
)

SETTINGS = PublishSettings(
    repo_url="https://github.com/me/site.git", site_url="https://x.pages.dev"
)
SITE_COMMIT = "f" * 40


@pytest.fixture(autouse=True)
def git_identity(monkeypatch, tmp_path):
    """手元の git の設定に左右されないよう、名前とメールを決め、全体の設定を読ませない。"""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "テスト")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.com")


def git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture
def reading_room(tmp_path) -> tuple[Path, Path]:
    """Reading Room の手元の写しと、その origin（bare）。望む状態は空で始める。"""
    origin = tmp_path / "reading-room.git"
    git("init", "--bare", "--initial-branch=main", str(origin), cwd=tmp_path)
    clone = tmp_path / "reading-room"
    git("clone", "--quiet", str(origin), str(clone), cwd=tmp_path)
    (clone / "environments").mkdir()
    for name in ("staging", "production"):
        (clone / "environments" / f"{name}.json").write_text(
            '{\n  "schema_version": "1",\n  "books": {}\n}\n', encoding="utf-8"
        )
    git("add", "--all", cwd=clone)
    git("commit", "--quiet", "-m", "始める", cwd=clone)
    git("push", "--quiet", "origin", "HEAD:main", cwd=clone)
    return clone, origin


class FakeDeploy:
    """reading-room deploy の作り物（git は本物を動かす）。呼ばれたときの望む状態を覚える。"""

    def __init__(self, *, fail: str = "", changed: bool = True) -> None:
        self.fail = fail
        self.changed = changed
        self.calls: list[dict] = []

    def __call__(self, command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
        if command[0] != "uv":
            return run_command(command, cwd)  # git は本物

        def option(name: str) -> str:
            return command[command.index(name) + 1]

        books = json.loads(Path(option("--environment")).read_text(encoding="utf-8"))["books"]
        self.calls.append({"command": command, "cwd": cwd, "books": books})
        if self.fail:
            return subprocess.CompletedProcess(command, 1, "", self.fail)
        answer = {"branch": option("--branch"), "changed": self.changed, "commit": SITE_COMMIT}
        return subprocess.CompletedProcess(
            command, 0, "組み立て中\n" + json.dumps(answer) + "\n", ""
        )


def make_release(tmp_path: Path, slug: str = "devops") -> tuple[Path, ReleaseManifest]:
    site = tmp_path / f"site-{slug}"
    site.mkdir()
    (site / "index.html").write_text(slug, encoding="utf-8")
    package = tmp_path / f"{slug}.tar"
    manifest = build_release(
        site,
        package,
        book=ReleaseBook(id=slug, slug=slug, title="本", git_version="a5caa41"),
        metadata=ReleaseMetadata(),
        service_version="0.1.0",
        built_at=datetime(2026, 12, 12, tzinfo=UTC),
    )
    return package, manifest


def make_publisher(tmp_path, reading_room, deploy) -> ReadingRoomPublisher:
    clone, _ = reading_room
    publisher = ReadingRoomPublisher(
        tmp_path / "books" / ".publish", clone, tmp_path / "releases", run=deploy
    )
    publisher.save_settings(SETTINGS)
    return publisher


def environment_on_origin(origin: Path, name: str) -> dict:
    return json.loads(git("show", f"main:environments/{name}.json", cwd=origin))["books"]


def test_is_a_site_publisher(tmp_path, reading_room):
    assert isinstance(make_publisher(tmp_path, reading_room, FakeDeploy()), SitePublisher)


def test_preview_writes_staging_deploys_and_records(tmp_path, reading_room):
    clone, origin = reading_room
    deploy = FakeDeploy()
    package, manifest = make_release(tmp_path)
    result = make_publisher(tmp_path, reading_room, deploy).publish(
        package, manifest, PublishTarget.PREVIEW
    )
    assert result.changed and result.commit == SITE_COMMIT
    call = deploy.calls[0]
    assert call["books"] == {"devops": {"release_id": manifest.release_id}}
    assert call["cwd"] == clone
    command = call["command"]
    assert command[command.index("--branch") + 1] == "preview"
    assert command[command.index("--site-repo") + 1] == SETTINGS.repo_url
    assert command[command.index("--releases") + 1] == str(tmp_path / "releases")
    assert "--json" in command
    assert environment_on_origin(origin, "staging") == {
        "devops": {"release_id": manifest.release_id}
    }
    assert environment_on_origin(origin, "production") == {}
    assert "staging" in git("log", "-1", "--format=%s", "main", cwd=origin)


def test_production_writes_production_and_goes_to_main(tmp_path, reading_room):
    _, origin = reading_room
    deploy = FakeDeploy()
    package, manifest = make_release(tmp_path)
    make_publisher(tmp_path, reading_room, deploy).publish(
        package, manifest, PublishTarget.PRODUCTION
    )
    command = deploy.calls[0]["command"]
    assert command[command.index("--branch") + 1] == "main"
    assert environment_on_origin(origin, "production") == {
        "devops": {"release_id": manifest.release_id}
    }


def test_other_books_stay_in_the_desired_state(tmp_path, reading_room):
    _, origin = reading_room
    publisher = make_publisher(tmp_path, reading_room, FakeDeploy())
    first, first_manifest = make_release(tmp_path, "devops")
    second, second_manifest = make_release(tmp_path, "llm-intro")
    publisher.publish(first, first_manifest, PublishTarget.PREVIEW)
    publisher.publish(second, second_manifest, PublishTarget.PREVIEW)
    assert set(environment_on_origin(origin, "staging")) == {"devops", "llm-intro"}


def test_failed_deploy_leaves_the_desired_state_as_it_was(tmp_path, reading_room):
    clone, origin = reading_room
    before = git("rev-parse", "main", cwd=origin)
    package, manifest = make_release(tmp_path)
    publisher = make_publisher(
        tmp_path, reading_room, FakeDeploy(fail="出せませんでした：devops が")
    )
    with pytest.raises(PublishFailedError, match="出せませんでした"):
        publisher.publish(package, manifest, PublishTarget.PREVIEW)
    assert git("rev-parse", "main", cwd=origin) == before
    staging = json.loads((clone / "environments" / "staging.json").read_text(encoding="utf-8"))
    assert staging["books"] == {}


def test_same_release_again_makes_no_new_record(tmp_path, reading_room):
    _, origin = reading_room
    publisher = make_publisher(tmp_path, reading_room, FakeDeploy())
    package, manifest = make_release(tmp_path)
    publisher.publish(package, manifest, PublishTarget.PREVIEW)
    before = git("rev-parse", "main", cwd=origin)
    publisher.publish(package, manifest, PublishTarget.PREVIEW)
    assert git("rev-parse", "main", cwd=origin) == before


def test_picks_up_changes_pushed_elsewhere(tmp_path, reading_room):
    """Reading Room の殻を GitHub で直したあとでも、最新に合わせてから書き換える。"""
    clone, origin = reading_room
    other = tmp_path / "other"
    git("clone", "--quiet", str(origin), str(other), cwd=tmp_path)
    (other / "README.md").write_text("殻を直した", encoding="utf-8")
    git("add", "--all", cwd=other)
    git("commit", "--quiet", "-m", "殻", cwd=other)
    git("push", "--quiet", "origin", "HEAD:main", cwd=other)
    package, manifest = make_release(tmp_path)
    make_publisher(tmp_path, reading_room, FakeDeploy()).publish(
        package, manifest, PublishTarget.PREVIEW
    )
    assert (clone / "README.md").read_text(encoding="utf-8") == "殻を直した"
    assert "README.md" in git("ls-tree", "--name-only", "main", cwd=origin)


def test_missing_reading_room_is_explained(tmp_path):
    publisher = ReadingRoomPublisher(
        tmp_path / "publish", tmp_path / "nowhere", tmp_path / "releases", run=FakeDeploy()
    )
    publisher.save_settings(SETTINGS)
    package, manifest = make_release(tmp_path)
    with pytest.raises(PublishFailedError, match="Reading Room"):
        publisher.publish(package, manifest, PublishTarget.PREVIEW)


def test_settings_round_trip(tmp_path, reading_room):
    publisher = make_publisher(tmp_path, reading_room, FakeDeploy())
    assert publisher.settings() == SETTINGS
