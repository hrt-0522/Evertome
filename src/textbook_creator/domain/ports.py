"""外部とつながるものの約束（Protocol）。実装は adapters/ に置く。"""

from pathlib import Path
from typing import Protocol

from textbook_creator.domain.layout import BookPaths


class Renderer(Protocol):
    def build_stylesheet(self, paths: BookPaths) -> list[str]: ...

    def render_figures(self, paths: BookPaths, sources: list[Path]) -> list[str]: ...
