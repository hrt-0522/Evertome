"""設定のバージョンの元の JSON を、本の置き場の隣に残す（books/.config-versions/<指紋>.json）。

本をまたいで同じ設定なら同じファイル 1 つ（#512、ADR 0097）。書き換えない。
"""

import json
import re
from pathlib import Path

from evertome.common.files import write_json_atomic
from evertome.generation.domain.config_version import VERSION_LENGTH, ConfigSnapshot

VERSION_PATTERN = re.compile(rf"[0-9a-f]{{{VERSION_LENGTH}}}")


class ConfigVersionFiles:
    def __init__(self, root: Path) -> None:
        self.root = root

    def path_for(self, version: str) -> Path:
        if not VERSION_PATTERN.fullmatch(version):
            raise ValueError(f"設定のバージョンの形ではありません：{version}")
        return self.root / f"{version}.json"

    def keep(self, snapshot: ConfigSnapshot) -> None:
        path = self.path_for(snapshot.version)
        if path.exists():
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        write_json_atomic(path, snapshot.document())

    def read(self, version: str) -> ConfigSnapshot | None:
        path = self.path_for(version)
        if not path.exists():
            return None
        return ConfigSnapshot.from_document(json.loads(path.read_text(encoding="utf-8")))
