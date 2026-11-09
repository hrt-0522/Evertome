"""本の素材（books/<本>/assets/）。図で使うもの（AWS の公式アイコンなど）を人が置く。

計画が設計書に「要る素材」（入手先と、人がやる手順）を書き、画面の「あなたがやること」に出す。
素材が置かれるまで、その素材を使う章は書かずに後回しにする（似たものを描いて代えない）。

素材は分野や本ごとに違うので、道具は中身を決めない。素材ごとのフォルダに README.md を置き、
何が入っていて、どう使うかを書く。執筆の指示には、フォルダの一覧と README.md を入れる。
図は ../assets/… の相対パスで読む（PNG にするときに絵として焼き込むので、ページからは読まない）。
"""

from typing import Any

from textbook_creator.book.plan.design import RequiredAsset
from textbook_creator.book.plan.store import PlanStore
from textbook_creator.book.workspace import BookPaths
from textbook_creator.book.write.store import WriteStore

README_LIMIT = 4000  # 指示に入れる README.md の長さの上限（素材 1 つあたり）


def assets_summary(paths: BookPaths, design: dict[str, Any] | None = None) -> str:
    """執筆に渡す、素材の一覧と使い方。素材がなければ空。

    設計書が求める素材は、何に使い、どの章で使うかも添える（README.md がなくても分かるように）。
    """
    if not paths.assets_dir.is_dir():
        return ""
    needed = {asset.id: asset for asset in required_assets(design)}
    parts = []
    for folder in sorted(path for path in paths.assets_dir.iterdir() if path.is_dir()):
        count = sum(1 for path in folder.rglob("*") if path.is_file())
        lines = [f"### assets/{folder.name}/（ファイル {count} 個）"]
        asset = needed.get(folder.name)
        if asset is not None:
            lines.append(
                f"設計書が求める素材：{asset.title}。{asset.purpose}"
                f"（使う章：{'、'.join(asset.chapters)}。入手先：{asset.source}）"
            )
        readme = folder / "README.md"
        guide = readme.read_text(encoding="utf-8")[:README_LIMIT].strip() if readme.exists() else ""
        lines.append(guide or "（README.md がない。中身は Glob で確かめる）")
        parts.append("\n\n".join(lines))
    return "\n\n".join(parts)


# ---- 設計書が求める素材（人が入手して置く） ----------------------------------------


def required_assets(design: dict[str, Any] | None) -> list[RequiredAsset]:
    """設計書に書かれた、人が置く素材。"""
    if not design:
        return []
    return [
        RequiredAsset.model_validate(asset)
        for asset in design["outline"].get("required_assets", [])
    ]


def placed_files(paths: BookPaths, asset: RequiredAsset) -> int:
    """素材のフォルダに、確かめるファイルの形に合うファイルがいくつあるか。"""
    folder = paths.assets_dir / asset.id
    if not folder.is_dir():
        return 0
    return sum(1 for path in folder.glob(asset.files) if path.is_file())


def missing_assets(
    paths: BookPaths, design: dict[str, Any], chapter_id: str
) -> list[RequiredAsset]:
    """その章が使う素材のうち、まだ置かれていないもの。"""
    return [
        asset
        for asset in required_assets(design)
        if chapter_id in asset.chapters and placed_files(paths, asset) == 0
    ]


def asset_tasks(paths: BookPaths) -> list[dict[str, Any]]:
    """画面の「あなたがやること」に出す、置く素材と置いたかどうか。"""
    design = PlanStore(paths).latest_design()
    tasks = []
    for asset in required_assets(design):
        count = placed_files(paths, asset)
        tasks.append(
            {
                **asset.model_dump(),
                "folder": str(paths.assets_dir / asset.id),
                "placed": count > 0,
                "placed_files": count,
            }
        )
    return tasks


def waiting_chapters_ready(paths: BookPaths) -> list[str]:
    """素材待ちだった章のうち、素材がすべて置かれた章（ループを起こし直せば書ける）。"""
    progress = WriteStore(paths).progress()
    design = PlanStore(paths).latest_design()
    if progress is None or design is None:
        return []
    return [
        chapter.id
        for chapter in progress.chapters
        if chapter.status == "todo"
        and chapter.waiting_for
        and not missing_assets(paths, design, chapter.id)
    ]
