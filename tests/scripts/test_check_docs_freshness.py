"""PR が対応する文書も直しているかの検査（scripts/check_docs_freshness.py。#161）。"""

import importlib.util
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "check_docs_freshness", REPOSITORY / "scripts" / "check_docs_freshness.py"
)
assert spec and spec.loader
freshness = importlib.util.module_from_spec(spec)
spec.loader.exec_module(freshness)


def changed(*paths, status="modified"):
    return [{"filename": path, "status": status} for path in paths]


def test_behavior_change_without_docs_fails():
    found = freshness.problems(changed("src/evertome/generation/domain/ledger.py"), "")
    assert len(found) == 1 and found[0].startswith("振る舞い")


def test_behavior_change_with_design_doc_passes():
    files = changed("src/evertome/generation/domain/ledger.py", "docs/design/decision-ledger.md")
    assert freshness.problems(files, "") == []


def test_screen_change_needs_manual_or_design():
    assert freshness.problems(changed("clients/web/src/App.tsx"), "")
    files = changed("clients/web/src/App.tsx", "src/evertome/manual/index.md")
    assert freshness.problems(files, "") == []


def test_adding_a_module_needs_architecture():
    files = changed("src/evertome/generation/adapters/new.py", status="added") + changed(
        "docs/design/overview.md"
    )
    found = freshness.problems(files, "")
    assert len(found) == 1 and found[0].startswith("層の構成")


def test_ci_change_needs_development_docs():
    assert freshness.problems(changed(".github/workflows/ci.yml"), "")
    files = changed(".github/workflows/ci.yml", "docs/development/contributing.md")
    assert freshness.problems(files, "") == []


def test_tests_and_generated_data_are_ignored():
    files = changed("tests/domain/test_ledger.py", "docs/site/data/generated.js")
    assert freshness.problems(files, "") == []


def test_a_reason_in_the_body_lets_it_pass():
    files = changed("src/evertome/generation/domain/ledger.py")
    assert freshness.problems(files, "本文\n文書の変更なし：名前を変えただけ\n") == []


def test_an_empty_reason_does_not_count():
    files = changed("src/evertome/generation/domain/ledger.py")
    assert freshness.problems(files, "文書の変更なし：\n")
