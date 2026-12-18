"""開発用の依存を含めずに配布しても、実行に使うライブラリが入ることを確かめる。"""

import re
import tomllib
from pathlib import Path


def test_jsonschema_is_a_runtime_dependency():
    project = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text())["project"]
    assert any(re.match(r"^jsonschema\b", item) for item in project["dependencies"])
