"""本のバージョンを本のフォルダの git で記録する（adapters/versioning/git_versioning.py。#86）。

本物の git と、手元に作った bare リポジトリ（GitHub の代わり）で確かめる。
"""

import json
import subprocess
from pathlib import Path

import pytest

from evertome.generation.adapters.versioning.git_versioning import GitBookVersioning, files_changed
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.versioning import (
    INITIAL_MESSAGE,
    UnknownVersionError,
    VersioningError,
    gitignore_text,
)


@pytest.fixture(autouse=True)
def git_identity(monkeypatch, tmp_path):
    """手元の git の設定に左右されないよう、全体の設定を読ませない（名前とメールもない）。"""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


def git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


@pytest.fixture
def book(tmp_path) -> Path:
    root = tmp_path / "books" / "本"
    (root / "manuscript" / "ch01").mkdir(parents=True)
    (root / "book.json").write_text('{"name": "本"}\n', encoding="utf-8")
    (root / "manuscript" / "ch01" / "draft.html").write_text("<p>一</p>\n", encoding="utf-8")
    return root


@pytest.fixture
def remote(tmp_path) -> Path:
    bare = tmp_path / "remote.git"
    git("init", "--bare", "--initial-branch=main", str(bare), cwd=tmp_path)
    return bare


def test_records_each_change_after_the_first_record(book):
    versioning = GitBookVersioning(BookPaths(book))
    assert versioning.entries() == []
    versioning.record("最初")

    (book / "manuscript" / "ch01" / "draft.html").write_text("<p>二</p>\n", encoding="utf-8")
    entry = versioning.record("ch01 を書き直す")

    assert entry is not None and entry.message == "ch01 を書き直す"
    messages = [item.message for item in versioning.entries()]
    assert messages == ["ch01 を書き直す", f"{INITIAL_MESSAGE}（最初）"]
    assert (book / ".gitignore").read_text(encoding="utf-8") == gitignore_text()


def test_nothing_changed_records_nothing_unless_allowed(book):
    versioning = GitBookVersioning(BookPaths(book))
    versioning.record("最初")
    assert versioning.record("同じ") is None
    assert versioning.record("公開する", allow_empty=True) is not None
    assert versioning.entries()[0].message == "公開する"


def test_ignored_folders_stay_out_of_the_record(book):
    for relative in ("runs/loop.log", "site/index.html", "chat/sessions/a.jsonl", ".state.lock"):
        target = book / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("x", encoding="utf-8")
    versioning = GitBookVersioning(BookPaths(book))
    versioning.record("記録する")

    tracked = git("ls-files", cwd=book).split()
    assert "book.json" in tracked and "manuscript/ch01/draft.html" in tracked
    assert not [path for path in tracked if path.startswith(("runs/", "site/", "chat/"))]
    assert ".state.lock" not in tracked


def test_verifier_workspace_leaves_the_record_but_its_output_stays(book):
    """検証役の環境と作業場所は記録に入れない。出力（verify/<章>/）は証拠なので残す（#201）。"""
    versioning = GitBookVersioning(BookPaths(book))
    versioning.record("最初")
    # 規則を足す前に記録に入ってしまったもの
    checkpoint = book / "verify" / "work" / "checkpoints" / "last.pt"
    checkpoint.parent.mkdir(parents=True)
    checkpoint.write_bytes(b"weights")
    git("add", "--force", "verify/work/checkpoints/last.pt", cwd=book)
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "前の記録", cwd=book)
    log = book / "verify" / "ch01" / "train.log"
    log.parent.mkdir(parents=True)
    log.write_text("loss 0.1\n", encoding="utf-8")
    (book / "verify" / "env" / "bin").mkdir(parents=True)
    (book / "verify" / "env" / "bin" / "python").write_text("", encoding="utf-8")
    versioning.record("検証のあと")
    tracked = git("ls-files", cwd=book).split()
    assert "verify/ch01/train.log" in tracked
    assert not [path for path in tracked if path.startswith(("verify/work/", "verify/env/"))]
    assert checkpoint.exists()  # 記録から外すだけで、ファイルは消さない


def test_does_not_touch_the_tool_repository_around_the_book(tmp_path, book):
    """本のフォルダは道具のリポジトリの中にある。道具のリポジトリには何も記録しない。"""
    git("init", "--quiet", "--initial-branch=main", str(tmp_path), cwd=tmp_path)
    GitBookVersioning(BookPaths(book)).record("記録する")
    assert (book / ".git").is_dir()
    assert (
        subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", "HEAD"], cwd=tmp_path, capture_output=True
        ).returncode
        != 0
    )


def test_records_changed_file_count(book):
    versioning = GitBookVersioning(BookPaths(book))
    versioning.record("最初")
    (book / "manuscript" / "ch01" / "draft.html").write_text("<p>三</p>\n", encoding="utf-8")
    (book / "manuscript" / "ch01" / "references.tsv").write_text("a\n", encoding="utf-8")
    entry = versioning.record("2 つ変える")
    assert entry is not None and entry.files_changed == 2


def test_changed_file_counts_are_counted_once_per_record(book):
    """記録は変わらないので、数えた数を残して次からは数え直さない（#204）。"""
    versioning = GitBookVersioning(BookPaths(book))
    versioning.record("最初")
    (book / "manuscript" / "ch01" / "draft.html").write_text("<p>二</p>\n", encoding="utf-8")
    entry = versioning.record("1 つ変える")
    assert entry is not None and entry.files_changed == 1
    counts = book / ".git" / "textbook-creator-file-counts.json"
    assert json.loads(counts.read_text(encoding="utf-8"))[entry.commit] == 1
    # 残した数を書き換えると、一覧はその数を出す（git で数え直していない）
    counts.write_text(json.dumps({entry.commit: 7}), encoding="utf-8")
    newest, first = versioning.entries()
    assert newest.files_changed == 7
    assert first.files_changed >= 2  # 残っていない記録は数えて足す


def test_set_remote_pushes_and_later_records_follow(book, remote):
    versioning = GitBookVersioning(BookPaths(book))
    versioning.record("最初")

    status = versioning.set_remote(f"file://{remote}")
    assert status.last_error is None and status.unpushed == 0
    assert status.pushed_commit == git("rev-parse", "main", cwd=remote).strip()

    (book / "book.json").write_text('{"name": "本 2"}\n', encoding="utf-8")
    entry = versioning.record("名前を変える")
    assert entry is not None
    assert git("rev-parse", "main", cwd=remote).strip() == entry.commit


def test_push_failure_is_kept_without_stopping_the_record(book, tmp_path):
    versioning = GitBookVersioning(BookPaths(book))
    status = versioning.set_remote(f"file://{tmp_path / 'missing.git'}")
    assert status.last_error and "git push" in status.last_error
    assert status.unpushed >= 1

    (book / "book.json").write_text("{}\n", encoding="utf-8")
    assert versioning.record("送れなくても記録する") is not None
    assert versioning.backup_status().unpushed >= 2


def test_removing_the_remote_keeps_the_record(book, remote):
    versioning = GitBookVersioning(BookPaths(book))
    versioning.set_remote(f"file://{remote}")
    status = versioning.set_remote("")
    assert status.remote_url == "" and status.unpushed == 0
    assert versioning.entries()


def test_rejects_a_remote_that_is_not_a_url(book):
    with pytest.raises(ValueError):
        GitBookVersioning(BookPaths(book)).set_remote("not a url")


def test_git_errors_are_versioning_errors(book):
    versioning = GitBookVersioning(BookPaths(book))
    with pytest.raises(VersioningError, match="git log"):
        versioning.git("log", "--no-such-option")


def test_files_changed_reads_shortstat():
    assert files_changed(" 3 files changed, 10 insertions(+)") == 3
    assert files_changed(" 1 file changed, 1 deletion(-)") == 1
    assert files_changed("") == 0


def test_first_record_without_start_keeps_the_whole_book_with_the_reason(book):
    entry = GitBookVersioning(BookPaths(book)).record("ch01 を書く")
    assert entry is not None and entry.message == f"{INITIAL_MESSAGE}（ch01 を書く）"


def test_export_takes_out_a_recorded_version_without_touching_the_book(book, tmp_path):
    """記録した中身だけを取り出す。記録したあとの変更も、記録に入れないものも入らない（#318）。"""
    versioning = GitBookVersioning(BookPaths(book))
    (book / "manuscript").mkdir(exist_ok=True)
    (book / "manuscript" / "ch01.md").write_text("記録した本文", encoding="utf-8")
    entry = versioning.record("記録する")
    assert entry is not None
    (book / "manuscript" / "ch01.md").write_text("記録していない本文", encoding="utf-8")
    (book / "site").mkdir(exist_ok=True)
    (book / "site" / "index.html").write_text("書き出し", encoding="utf-8")

    target = tmp_path / "copy"
    versioning.export(entry.commit, target)

    assert (target / "manuscript" / "ch01.md").read_text(encoding="utf-8") == "記録した本文"
    assert not (target / "site").exists()
    assert (book / "manuscript" / "ch01.md").read_text(encoding="utf-8") == "記録していない本文"
    assert versioning.head() == entry.commit


def test_export_refuses_an_unknown_version_and_a_non_empty_target(book, tmp_path):
    versioning = GitBookVersioning(BookPaths(book))
    entry = versioning.record("記録する")
    assert entry is not None
    with pytest.raises(UnknownVersionError):
        versioning.export("0" * 40, tmp_path / "copy")
    with pytest.raises(UnknownVersionError):
        versioning.export("not-a-commit", tmp_path / "copy")
    (tmp_path / "full").mkdir()
    (tmp_path / "full" / "old.txt").write_text("old", encoding="utf-8")
    with pytest.raises(VersioningError, match="空ではありません"):
        versioning.export(entry.commit, tmp_path / "full")


def test_records_since_counts_the_records_after_a_version(book):
    """公開した版より新しい記録の数（#101）。差分は計算せず、記録を数えるだけ。"""
    versioning = GitBookVersioning(BookPaths(book))
    published = versioning.record("公開する")
    assert published is not None
    assert versioning.records_since(published.commit) == 0
    (book / "book.json").write_text('{"name": "本 2"}\n', encoding="utf-8")
    versioning.record("名前を変える")
    versioning.record("区切り", allow_empty=True)
    assert versioning.records_since(published.commit) == 2


def test_records_since_an_unknown_version_is_none(book):
    versioning = GitBookVersioning(BookPaths(book))
    assert versioning.records_since("a" * 40) is None  # 記録がまだない
    versioning.record("最初")
    assert versioning.records_since("b" * 40) is None  # この本の記録にない


def test_parent_and_changed_paths_of_a_record(book):
    """記録 1 件の、ひとつ前の記録と、変わったファイル（#239）。"""
    versioning = GitBookVersioning(BookPaths(book))
    first = versioning.record("最初")
    assert first is not None
    assert versioning.parent_of(first.commit) is None
    assert "manuscript/ch01/draft.html" in versioning.changed_paths(first.commit)
    (book / "manuscript" / "ch01" / "draft.html").write_text("<p>二</p>\n", encoding="utf-8")
    second = versioning.record("ch01 を直す")
    assert second is not None
    assert versioning.parent_of(second.commit) == first.commit
    assert versioning.changed_paths(second.commit) == ["manuscript/ch01/draft.html"]
    with pytest.raises(UnknownVersionError):
        versioning.changed_paths("c" * 40)
