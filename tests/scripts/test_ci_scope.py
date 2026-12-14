"""文書だけの PR かを決める検査（scripts/ci_scope.py。#235）。"""

import importlib.util
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("ci_scope", REPOSITORY / "scripts" / "ci_scope.py")
assert spec and spec.loader
ci_scope = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci_scope)


def test_docs_folder_and_markdown_are_docs_only():
    assert ci_scope.is_docs_only(["docs/design/ui.md", "docs/site/index.html", "README.md"])


def test_manual_markdown_is_docs_only():
    assert ci_scope.is_docs_only(["src/evertome/manual/index.md"])


def test_any_code_file_needs_the_heavy_jobs():
    assert not ci_scope.is_docs_only(
        ["docs/design/ui.md", "src/evertome/generation/domain/book.py"]
    )
    assert not ci_scope.is_docs_only(["LICENSE"])
    assert not ci_scope.is_docs_only(["pyproject.toml"])


def test_workflow_changes_always_need_the_heavy_jobs():
    assert not ci_scope.is_docs_only([".github/workflows/README.md"])


def test_no_changes_is_not_docs_only():
    assert not ci_scope.is_docs_only([])


def test_main_writes_full_run_for_push(monkeypatch, tmp_path):
    output = tmp_path / "out"
    monkeypatch.setenv("EVENT_NAME", "push")
    monkeypatch.setenv("BASE_REF", "origin/main")
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    assert ci_scope.main() == 0
    assert output.read_text(encoding="utf-8") == "code=true\n"


def test_main_falls_back_to_full_run_when_git_fails(monkeypatch, tmp_path):
    output = tmp_path / "out"
    monkeypatch.setenv("EVENT_NAME", "pull_request")
    monkeypatch.setenv("BASE_REF", "origin/no-such-branch")
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.chdir(tmp_path)
    assert ci_scope.main() == 0
    assert output.read_text(encoding="utf-8") == "code=true\n"
