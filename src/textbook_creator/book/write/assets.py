"""本の素材（books/<本>/assets/）。図で使うもの（AWS の公式アイコンなど）を人が置く。

素材は分野や本ごとに違うので、道具は中身を決めない。素材ごとのフォルダに README.md を置き、
何が入っていて、どう使うかを書く。執筆の指示には、フォルダの一覧と README.md を入れる。
図は ../assets/… の相対パスで読む（PNG にするときに絵として焼き込むので、ページからは読まない）。
"""

from textbook_creator.book.workspace import BookPaths

README_LIMIT = 4000  # 指示に入れる README.md の長さの上限（素材 1 つあたり）


def assets_summary(paths: BookPaths) -> str:
    """執筆に渡す、素材の一覧と使い方。素材がなければ空。"""
    if not paths.assets_dir.is_dir():
        return ""
    parts = []
    for folder in sorted(path for path in paths.assets_dir.iterdir() if path.is_dir()):
        count = sum(1 for path in folder.rglob("*") if path.is_file())
        readme = folder / "README.md"
        guide = readme.read_text(encoding="utf-8")[:README_LIMIT].strip() if readme.exists() else ""
        parts.append(
            f"### assets/{folder.name}/（ファイル {count} 個）\n\n"
            + (guide or "（README.md がない。中身は Glob で確かめる）")
        )
    return "\n\n".join(parts)
