"""控えのリポジトリを、手元のフォルダの bare リポジトリで用意する偽物（GitHub の代わり。#100）。

テストで使う。failure に文を入れると、その文で BackupRepositoryError を出す。
"""

import subprocess
from pathlib import Path

from evertome.generation.domain.versioning import BackupRepositoryError


class LocalBackupRepositories:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.failure: str | None = None

    def ensure(self, name: str) -> str:
        if self.failure is not None:
            raise BackupRepositoryError(self.failure)
        bare = self.root / f"{name}.git"
        if not bare.exists():
            self.root.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                ["git", "init", "--bare", "--quiet", "--initial-branch=main", str(bare)],
                check=True,
                capture_output=True,
            )
        return f"file://{bare}"
