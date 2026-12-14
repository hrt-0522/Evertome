"""修正項目の読み書き（revise/items.json）。

項目の形と状態の決まりは domain/revisions.py。
規則と読み書きをつなぐのは application/records.py の Revisions。
"""

from evertome.common.files import read_json, write_json_atomic
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.revisions import RevisionItem


class RevisionFile:
    """domain/ports.py の RevisionRepository の実装。"""

    def __init__(self, paths: BookPaths) -> None:
        self.paths = paths

    def load(self) -> list[RevisionItem]:
        data = read_json(self.paths.revision_items_path) or {}
        return [RevisionItem.model_validate(item) for item in data.get("items", [])]

    def save(self, items: list[RevisionItem]) -> None:
        write_json_atomic(
            self.paths.revision_items_path, {"items": [item.model_dump() for item in items]}
        )
