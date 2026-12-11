"""成果物の置き場と配布の記録を、ファイルで持つ（delivery/domain/ports.py の ReleaseStore と
DeploymentLedger。#319）。

置き場所（公開の置き場。今は books/.publish/）：
- releases/<release_id>.tar：リリースのパッケージ（約束 5）。置いたら書き換えない
- deployments.jsonl：出した 1 回を 1 行ずつ足していく。書き換えない
- .records.lock：2 つの要求が同時に書いても混ざらないためのロック（公開用リポジトリの写しの
  .lock とは別。push のあいだも記録を読めるように）
"""

import json
import shutil
from pathlib import Path

from textbook_creator.common.file_lock import FileStateLock
from textbook_creator.contracts.delivery import ReleaseManifest, read_release
from textbook_creator.delivery.domain.deployments import Deployment
from textbook_creator.delivery.domain.publishing import UnknownReleaseError

RELEASES_DIR = "releases"
LEDGER_FILE = "deployments.jsonl"
RELEASE_SUFFIX = ".tar"


class FileReleaseStore:
    def __init__(self, root: Path) -> None:
        self.directory = root / RELEASES_DIR
        self.lock = FileStateLock.for_path(root / ".records.lock")

    def put(self, package: Path) -> ReleaseManifest:
        manifest = read_release(package)
        with self.lock.hold():
            target = self.directory / f"{manifest.release_id}{RELEASE_SUFFIX}"
            if not target.exists():
                self.directory.mkdir(parents=True, exist_ok=True)
                temporary = target.with_suffix(".partial")
                shutil.copyfile(package, temporary)
                temporary.replace(target)
        return manifest

    def path(self, release_id: str) -> Path:
        target = self.directory / f"{release_id}{RELEASE_SUFFIX}"
        if not release_id.isalnum() or not target.is_file():
            raise UnknownReleaseError(f"リリース {release_id[:12]} は置き場にありません")
        return target

    def manifest(self, release_id: str) -> ReleaseManifest:
        return read_release(self.path(release_id))

    def release_ids(self) -> list[str]:
        if not self.directory.is_dir():
            return []
        return sorted(path.stem for path in self.directory.glob(f"*{RELEASE_SUFFIX}"))

    def remove(self, release_id: str) -> None:
        with self.lock.hold():
            (self.directory / f"{release_id}{RELEASE_SUFFIX}").unlink(missing_ok=True)


class JsonlDeploymentLedger:
    def __init__(self, root: Path) -> None:
        self.path = root / LEDGER_FILE
        self.lock = FileStateLock.for_path(root / ".records.lock")

    def append(self, deployment: Deployment) -> None:
        line = json.dumps(deployment.to_json(), ensure_ascii=False, separators=(",", ":"))
        with self.lock.hold():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")

    def history(self) -> list[Deployment]:
        if not self.path.is_file():
            return []
        with self.lock.hold():
            lines = self.path.read_text(encoding="utf-8").splitlines()
        return [Deployment.from_json(json.loads(line)) for line in lines if line.strip()]
