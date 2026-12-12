"""README の「フォルダの構成」が、今のコードのパッケージと食い違わないか（#428）。"""

import re
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
PACKAGE = REPOSITORY / "src" / "textbook_creator"


def readme_layout() -> str:
    text = (REPOSITORY / "README.md").read_text(encoding="utf-8")
    section = text.split("## フォルダの構成", 1)[1].split("\n## ", 1)[0]
    return section.split("```", 2)[1]


def test_every_top_level_package_is_in_the_readme_layout():
    packages = sorted(
        path.name for path in PACKAGE.iterdir() if path.is_dir() and not path.name.startswith("__")
    )
    named = set(re.findall(r"[├└]── ([a-z_]+)/", readme_layout()))
    assert [name for name in packages if name not in named] == []


def test_the_layout_tree_never_skips_a_level():
    # 子の行は、親の行より 1 段（4 文字）だけ深い。段を飛ばした行は罫線のずれ
    depth = 0
    for line in readme_layout().splitlines():
        match = re.match(r"^((?:│   |    )*)[├└]── ", line)
        if match is None:
            continue
        line_depth = len(match.group(1)) // 4
        assert line_depth <= depth + 1, f"罫線がずれている：{line}"
        depth = line_depth
