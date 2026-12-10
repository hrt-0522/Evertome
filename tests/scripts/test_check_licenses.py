"""依存のライセンスの検査（scripts/check_licenses.py。#276）。"""

import importlib.util
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "check_licenses", REPOSITORY / "scripts" / "check_licenses.py"
)
assert spec and spec.loader
licenses = importlib.util.module_from_spec(spec)
spec.loader.exec_module(licenses)


def test_simple_and_aliased_licenses_are_allowed():
    assert licenses.is_allowed("MIT")
    assert licenses.is_allowed("BSD 2-Clause License")
    assert licenses.is_allowed("Apache 2.0")


def test_or_needs_one_allowed_and_and_needs_all():
    assert licenses.is_allowed("GPL-3.0 OR MIT")
    assert licenses.is_allowed("(MIT AND ISC AND BSD-3-Clause)")
    assert not licenses.is_allowed("MIT AND GPL-3.0")


def test_copyleft_and_unknown_are_not_allowed():
    assert not licenses.is_allowed("GPL-3.0-only")
    assert not licenses.is_allowed("AGPL-3.0")
    assert not licenses.is_allowed("")


def test_npm_checks_only_what_goes_into_the_screen():
    lock = {
        "packages": {
            "": {"name": "textbook-creator-web", "license": "MIT"},
            "node_modules/react": {"license": "MIT"},
            "node_modules/some-dev-tool": {"license": "GPL-3.0", "dev": True},
            "node_modules/bad": {"license": "GPL-3.0"},
            "node_modules/a/node_modules/unknown": {},
        }
    }
    assert licenses.npm_problems(lock) == ["npm bad: GPL-3.0", "npm unknown: （分からない）"]


def test_the_locked_dependencies_pass():
    assert licenses.main() == 0
