"""控えのリポジトリを GitHub に作る（adapters/versioning/github_repositories.py。#100）。

本物の gh の代わりに、呼ばれた引数を書き残して決まった答えを返す小さなスクリプトで確かめる。
"""

import json
import stat
from pathlib import Path

import pytest

from evertome.generation.adapters.versioning.github_repositories import GhBackupRepositories
from evertome.generation.domain.versioning import BackupRepositoryError

FAKE_GH = """#!/bin/sh
echo "$@" >> "{log}"
if [ "$1 $2" = "repo view" ]; then
  if [ -f "{state}" ]; then cat "{state}"; exit 0; fi
  echo "GraphQL: Could not resolve to a Repository with the name '$3'." >&2
  exit 1
fi
if [ "$1 $2" = "repo create" ]; then
  {create}
fi
exit 2
"""

CREATED = (
    'echo \'{"url": "https://github.com/someone/\'"$3"\'", "visibility": "PRIVATE"}\' > "{state}"; '
    'echo "https://github.com/someone/$3"; exit 0'
)


def make_gh(tmp_path: Path, *, existing: dict | None = None, create: str = CREATED) -> Path:
    log = tmp_path / "gh.log"
    state = tmp_path / "gh-state.json"
    if existing is not None:
        state.write_text(json.dumps(existing), encoding="utf-8")
    script = tmp_path / "gh"
    body = create.replace("{state}", str(state))
    script.write_text(
        FAKE_GH.replace("{log}", str(log)).replace("{state}", str(state)).replace("{create}", body),
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script


def calls(tmp_path: Path) -> list[str]:
    return (tmp_path / "gh.log").read_text(encoding="utf-8").splitlines()


def test_creates_a_private_repository_and_returns_its_clone_url(tmp_path):
    repositories = GhBackupRepositories(make_gh(tmp_path))
    url = repositories.ensure("book-devops")
    assert url == "https://github.com/someone/book-devops.git"
    created = [call for call in calls(tmp_path) if call.startswith("repo create")]
    assert created == ["repo create book-devops --private"]


def test_uses_a_private_repository_that_already_exists(tmp_path):
    existing = {"url": "https://github.com/someone/book-devops", "visibility": "PRIVATE"}
    repositories = GhBackupRepositories(make_gh(tmp_path, existing=existing))
    assert repositories.ensure("book-devops") == "https://github.com/someone/book-devops.git"
    assert not [call for call in calls(tmp_path) if call.startswith("repo create")]


def test_refuses_a_public_repository_with_the_same_name(tmp_path):
    existing = {"url": "https://github.com/someone/book-devops", "visibility": "PUBLIC"}
    repositories = GhBackupRepositories(make_gh(tmp_path, existing=existing))
    with pytest.raises(BackupRepositoryError, match="非公開ではありません"):
        repositories.ensure("book-devops")


def test_a_failed_creation_says_what_gh_said(tmp_path):
    gh = make_gh(tmp_path, create='echo "HTTP 401: Bad credentials" >&2; exit 1')
    with pytest.raises(BackupRepositoryError, match="Bad credentials"):
        GhBackupRepositories(gh).ensure("book-devops")


def test_says_how_to_install_gh_when_it_is_missing(tmp_path):
    repositories = GhBackupRepositories(tmp_path / "no-such-gh")
    with pytest.raises(BackupRepositoryError, match="gh"):
        repositories.ensure("book-devops")
