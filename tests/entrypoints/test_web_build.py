"""ビルドした画面を git に入れず、CI がビルドしたものを Release から受け取る（#495）。"""

import io
import subprocess
import tarfile
from pathlib import Path

import pytest

from evertome.entrypoints import cli
from evertome.entrypoints.web_build import (
    SOURCE_ID_FILE,
    download_url,
    ensure_web_build,
    install_web_build,
    screen_dir,
    web_source_id,
)

REPOSITORY = Path(__file__).resolve().parents[2]
STATIC = "src/evertome/entrypoints/api/static"


def build_archive(files: dict[str, str]) -> bytes:
    """CI が Release に添付するのと同じ形（static の中身を根に置いた tar.gz）。"""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for name, text in files.items():
            data = text.encode("utf-8")
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


ARCHIVE = build_archive({"index.html": "<html>new</html>", "assets/app-abc.js": "console.log(2)"})


def recording_fetch(result: bytes | None):
    asked: list[str] = []

    def fetch(url: str) -> bytes | None:
        asked.append(url)
        return result

    return fetch, asked


# ---- git に入れない ---------------------------------------------------------------


def test_built_screen_is_not_tracked_by_git():
    tracked = subprocess.run(
        ["git", "ls-files", "--", STATIC],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert tracked == ""


def test_built_screen_is_ignored_by_git():
    ignored = subprocess.run(
        ["git", "check-ignore", "-q", f"{STATIC}/index.html"], cwd=REPOSITORY, check=False
    )
    assert ignored.returncode == 0


def test_wheel_still_includes_the_built_screen():
    pyproject = (REPOSITORY / "pyproject.toml").read_text(encoding="utf-8")
    assert f'artifacts = ["{STATIC}"]' in pyproject


# ---- ソースの印と受け取り先 ---------------------------------------------------------


def test_source_id_is_the_git_tree_of_the_screen_source():
    expected = subprocess.run(
        ["git", "rev-parse", "HEAD:clients/web"],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert web_source_id(REPOSITORY) == expected


def test_source_id_is_none_outside_git(tmp_path):
    assert web_source_id(tmp_path) is None


def test_download_url_names_the_release_asset():
    assert download_url("abc123", "owner/repo") == (
        "https://github.com/owner/repo/releases/download/web-builds/web-abc123.tar.gz"
    )


# ---- 入れる -------------------------------------------------------------------------


def test_installs_when_nothing_is_built(tmp_path):
    static = tmp_path / "static"
    fetch, asked = recording_fetch(ARCHIVE)
    assert install_web_build(static, "abc123", fetch, "owner/repo") == "installed"
    assert asked == [download_url("abc123", "owner/repo")]
    assert (static / "index.html").read_text(encoding="utf-8") == "<html>new</html>"
    assert (static / "assets" / "app-abc.js").exists()
    assert (static / SOURCE_ID_FILE).read_text(encoding="utf-8") == "abc123"


def test_does_nothing_when_the_installed_build_matches(tmp_path):
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<html>old</html>", encoding="utf-8")
    (static / SOURCE_ID_FILE).write_text("abc123", encoding="utf-8")
    fetch, asked = recording_fetch(ARCHIVE)
    assert install_web_build(static, "abc123", fetch, "owner/repo") == "current"
    assert asked == []


def test_replaces_an_older_build_and_drops_its_files(tmp_path):
    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("<html>old</html>", encoding="utf-8")
    (static / "assets" / "app-old.js").write_text("old", encoding="utf-8")
    (static / SOURCE_ID_FILE).write_text("old-id", encoding="utf-8")
    fetch, _ = recording_fetch(ARCHIVE)
    assert install_web_build(static, "abc123", fetch, "owner/repo") == "installed"
    assert not (static / "assets" / "app-old.js").exists()
    assert (static / SOURCE_ID_FILE).read_text(encoding="utf-8") == "abc123"
    assert [path.name for path in tmp_path.iterdir()] == ["static"]


def test_replaces_a_build_without_a_source_id(tmp_path):
    """印のない画面は、前の作り（ビルドの置き場がサーバーの中だったころ）の残り。入れ直す。"""
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<html>left over</html>", encoding="utf-8")
    fetch, _ = recording_fetch(ARCHIVE)
    assert install_web_build(static, "abc123", fetch, "owner/repo") == "installed"
    assert (static / "index.html").read_text(encoding="utf-8") == "<html>new</html>"


def test_keeps_the_old_build_when_the_release_has_none(tmp_path):
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<html>old</html>", encoding="utf-8")
    (static / SOURCE_ID_FILE).write_text("old-id", encoding="utf-8")
    fetch, _ = recording_fetch(None)
    assert install_web_build(static, "abc123", fetch, "owner/repo") == "unavailable"
    assert (static / "index.html").read_text(encoding="utf-8") == "<html>old</html>"


def test_refuses_an_archive_without_index(tmp_path):
    static = tmp_path / "static"
    fetch, _ = recording_fetch(build_archive({"assets/app.js": "x"}))
    assert install_web_build(static, "abc123", fetch, "owner/repo") == "broken"
    assert not static.exists()


def test_refuses_paths_outside_the_folder(tmp_path):
    static = tmp_path / "static"
    fetch, _ = recording_fetch(build_archive({"index.html": "x", "../escape.txt": "x"}))
    assert install_web_build(static, "abc123", fetch, "owner/repo") == "broken"
    assert not (tmp_path / "escape.txt").exists()
    assert not static.exists()


def test_ensure_uses_a_local_build_without_downloading(tmp_path):
    """手元で npm run build した画面（clients/web/dist）があれば、それを配る（#496）。"""
    local = tmp_path / "clients" / "web" / "dist"
    local.mkdir(parents=True)
    (local / "index.html").write_text("<html>local</html>", encoding="utf-8")
    fetch, asked = recording_fetch(ARCHIVE)
    assert (
        ensure_web_build(tmp_path / "static", REPOSITORY, fetch, local_build=local) == "local-build"
    )
    assert asked == []


def test_screen_dir_prefers_the_local_build(tmp_path):
    local = tmp_path / "dist"
    installed = tmp_path / "static"
    assert screen_dir(local, installed) == installed
    local.mkdir()
    (local / "index.html").write_text("<html>", encoding="utf-8")
    assert screen_dir(local, installed) == local


def test_ensure_says_no_source_outside_git(tmp_path):
    fetch, asked = recording_fetch(ARCHIVE)
    result = ensure_web_build(tmp_path / "static", tmp_path, fetch, local_build=tmp_path / "dist")
    assert result == "no-source"
    assert asked == []


# ---- コマンド -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("result", "code"),
    [("installed", 0), ("current", 0), ("local-build", 0), ("unavailable", 1), ("broken", 1)],
)
def test_web_install_command_exit_code(monkeypatch, capsys, result, code):
    monkeypatch.setattr(cli, "ensure_web_build", lambda: result)
    assert cli.main(["web", "install"]) == code
    assert capsys.readouterr().out.strip()
