"""CI がビルドした画面を Release に添付する（scripts/publish_web_build.py・ci.yml。#495）。"""

import importlib.util
import io
import re
import tarfile
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "publish_web_build", REPOSITORY / "scripts" / "publish_web_build.py"
)
assert spec and spec.loader
publish = importlib.util.module_from_spec(spec)
spec.loader.exec_module(publish)
CI = (REPOSITORY / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")


def make_static(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def test_pack_puts_the_static_files_at_the_root(tmp_path):
    static = make_static(tmp_path / "static", {"index.html": "<html>", "assets/app.js": "x"})
    with tarfile.open(fileobj=io.BytesIO(publish.pack(static)), mode="r:gz") as archive:
        assert sorted(archive.getnames()) == ["assets/app.js", "index.html"]


def test_pack_leaves_out_the_source_id_marker(tmp_path):
    static = make_static(tmp_path / "static", {"index.html": "<html>", ".source-id": "abc"})
    with tarfile.open(fileobj=io.BytesIO(publish.pack(static)), mode="r:gz") as archive:
        assert archive.getnames() == ["index.html"]


def test_pack_is_the_same_bytes_for_the_same_files(tmp_path):
    """同じソースなら同じ添付になる（時刻やファイルの並びに左右されない）。"""
    first = make_static(tmp_path / "a", {"index.html": "<html>", "assets/app.js": "x"})
    second = make_static(tmp_path / "b", {"assets/app.js": "x", "index.html": "<html>"})
    assert publish.pack(first) == publish.pack(second)


def test_contents_differ_when_a_file_changes(tmp_path):
    first = publish.pack(make_static(tmp_path / "a", {"index.html": "<html>"}))
    second = publish.pack(make_static(tmp_path / "b", {"index.html": "<html>2"}))
    assert publish.contents(first) != publish.contents(second)
    assert publish.contents(first) == publish.contents(first)


def test_asset_name_uses_the_source_id():
    assert publish.asset_name("abc123") == "web-abc123.tar.gz"


def api_and_web_job() -> str:
    match = re.search(r"^  api-and-web:\n((?:(?:    .*)?\n)+)", CI, re.MULTILINE)
    assert match
    return match.group(1)


def test_ci_no_longer_compares_the_build_with_git():
    assert "がソースと合っていません" not in CI


def test_ci_publishes_the_build_to_the_release_but_not_from_forks():
    job = api_and_web_job()
    assert "scripts/publish_web_build.py" in job
    assert "github.event.pull_request.head.repo.full_name == github.repository" in job
    assert "contents: write" in job


def test_python_job_builds_the_screen_before_the_screen_tests():
    python_job = CI.split("\n  python:\n", 1)[1].split("\n  api-and-web:\n", 1)[0]
    build = python_job.index("npm run build")
    assert build < python_job.index("name: pytest")
