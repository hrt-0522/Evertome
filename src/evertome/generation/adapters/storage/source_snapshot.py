"""再開時も最初の許可を上限にする。"""

from pathlib import Path

from evertome.common.file_lock import FileStateLock
from evertome.common.files import write_json_atomic
from evertome.generation.domain.sources import Policy


def snapshot(run: Path, policy: Policy) -> Policy:
    path = run / "sources.json"
    with FileStateLock.for_path(run / ".sources.lock").hold():
        if not path.exists():
            write_json_atomic(path, policy.model_dump(mode="json"))
        return Policy.model_validate_json(path.read_bytes())
