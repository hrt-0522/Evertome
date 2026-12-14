"""「章のコードとみなすファイル」は、検証役に渡す一覧と付録の一覧で同じ決まりを使う（#308）。"""

from pathlib import Path

from evertome.generation.application.phases.write import nodes
from evertome.generation.application.site import appendix
from evertome.generation.domain.layout import BookPaths


def write(path: Path, text: str = "x\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_code(root: Path) -> BookPaths:
    paths = BookPaths(root)
    code = paths.code_dir / "ch01"
    write(code / "main.py")
    write(code / ".github" / "workflows" / "ci.yml")  # 本に載せる設定の例（ドットで始まる）
    write(code / ".claude-plugin" / "plugin.json")
    write(code / "RUN_LOG.md")
    write(code / "__pycache__" / "main.cpython-312.pyc")
    write(code / "lib" / "util.pyc")
    write(code / ".DS_Store")
    write(code / ".venv" / "bin" / "python")
    write(code / ".pytest_cache" / "README.md")
    return paths


def test_verifier_and_appendix_use_the_same_rule(tmp_path):
    paths = make_code(tmp_path / "book")
    shown = [path.relative_to(paths.root).as_posix() for path in appendix.code_files(paths, "ch01")]
    checked = nodes.code_files(paths, "ch01")
    assert shown == [
        "code/ch01/.claude-plugin/plugin.json",
        "code/ch01/.github/workflows/ci.yml",
        "code/ch01/RUN_LOG.md",
        "code/ch01/main.py",
    ]
    # 検証役には、確かめ方のメモ（RUN_LOG.md）だけを外して渡す
    assert checked == [file for file in shown if not file.endswith("RUN_LOG.md")]


def test_book_folder_under_a_dot_folder_still_has_code(tmp_path):
    """本のフォルダの上にドットで始まるフォルダがあっても、コードを見落とさない。"""
    paths = make_code(tmp_path / ".hidden" / "book")
    assert nodes.code_files(paths, "ch01") == [
        "code/ch01/.claude-plugin/plugin.json",
        "code/ch01/.github/workflows/ci.yml",
        "code/ch01/main.py",
    ]
