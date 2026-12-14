"""本のフォルダの中のファイルを探す（ファイルの一覧と、図の更新時刻）。

BookPaths（domain/layout.py）は場所を決めるだけにし、フォルダを読むのはここで行う（#241）。
application は domain/ports.py の BookFiles として、BookServices.files から使う。
"""

from pathlib import Path

from evertome.generation.domain.layout import BookPaths, figure_number, figure_png


class BookFileStore:
    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths

    def design_versions(self) -> list[Path]:
        """確定した設計書（design/v001.json …）。古い順。"""
        return sorted(self.paths.design_dir.glob("v[0-9][0-9][0-9].json"))

    def figure_sources(self, chapter_id: str) -> list[Path]:
        """その章の図の HTML（figures/fig-章-…html）。"""
        return sorted(self.paths.figures_dir.glob(f"fig-{figure_number(chapter_id)}-*.html"))

    def all_pages(self) -> list[str]:
        """原稿のあるページ（章・付録・表紙）の ID。"""
        manuscript_dir = self.paths.manuscript_dir
        if not manuscript_dir.exists():
            return []
        return sorted(path.name for path in manuscript_dir.iterdir() if path.is_dir())

    def session_logs(self) -> list[Path]:
        """エージェントのセッションの生ログすべて（実行・要件定義・チャット欄）。"""
        paths = self.paths
        return sorted(
            [
                *paths.runs_dir.glob("*/sessions/*.jsonl"),
                *(paths.requirements_dir / "sessions").glob("*.jsonl"),
                *(paths.chat_dir / "sessions").glob("*.jsonl"),
            ]
        )

    def chapter_materials(self, chapter_id: str) -> list[Path]:
        """その章の原稿・図・コード（検査役が見るもの。検査のあとに変わっていないかも見る）。"""
        chapter_dir = self.paths.chapter_dir(chapter_id)
        materials = sorted(path for path in chapter_dir.rglob("*") if path.is_file())
        materials += self.figure_sources(chapter_id)
        chapter_code_dir = self.paths.code_dir / chapter_id
        if chapter_code_dir.exists():
            materials += sorted(path for path in chapter_code_dir.rglob("*") if path.is_file())
        return materials

    def page_materials(self, page_ids: list[str]) -> list[Path]:
        """いくつかのページ（章・付録・表紙）の原稿・図・コード。重なりは除く。"""
        seen: dict[Path, None] = {}
        for page_id in page_ids:
            for path in self.chapter_materials(page_id):
                seen.setdefault(path, None)
        return list(seen)

    def stale_figures(self, sources: list[Path]) -> list[Path]:
        """PNG がない、または HTML か CSS のほうが新しい図。"""
        stylesheet = self.paths.stylesheet_path
        stylesheet_time = stylesheet.stat().st_mtime if stylesheet.exists() else 0.0
        stale = []
        for source in sources:
            png = figure_png(self.paths, source)
            newest_input = max(source.stat().st_mtime, stylesheet_time)
            if not png.exists() or png.stat().st_mtime < newest_input:
                stale.append(source)
        return stale
