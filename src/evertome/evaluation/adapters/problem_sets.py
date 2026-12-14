"""道具に同梱した問題のセット（evaluation/problem_sets/<id>/v<番号>.json）を読む（#523）。

一度使ったバージョンを書き換えないよう、指紋の控え（digests.json）と照らす。控えにない・合わない
バージョンは読まない。新しいバージョンを足したら、控えにも指紋を足す（テストが確かめる）。
"""

import json
from pathlib import Path
from typing import Any

from evertome.evaluation.domain.problem_sets import (
    ProblemSet,
    ProblemSetError,
    ProblemSetMissingError,
    digest_of,
    parse_ref,
)

PACKAGED_ROOT = Path(__file__).resolve().parent.parent / "problem_sets"
DIGESTS_FILE = "digests.json"


class PackagedProblemSets:
    def __init__(self, root: Path = PACKAGED_ROOT) -> None:
        self.root = root

    def digests(self) -> dict[str, str]:
        return json.loads((self.root / DIGESTS_FILE).read_text(encoding="utf-8"))

    def list(self) -> list[ProblemSet]:
        refs = []
        for path in sorted(self.root.glob("*/v*.json")):
            refs.append(f"{path.parent.name}@{path.stem.removeprefix('v')}")
        return [self.get(ref) for ref in refs]

    def get(self, ref: str) -> ProblemSet:
        set_id, version = parse_ref(ref)
        path = self.root / set_id / f"v{version}.json"
        if not path.is_file():
            raise ProblemSetMissingError(f"問題のセットがありません：{ref}")
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        digest = digest_of(data)
        recorded = self.digests().get(ref)
        if recorded != digest:
            raise ProblemSetError(
                f"問題のセット {ref} は、控えの指紋と合いません"
                "（書き換えられたか、控えにありません）。"
                "使ったバージョンは書き換えず、新しいバージョンを足してください"
            )
        return ProblemSet(
            id=set_id,
            version=version,
            title=str(data["title"]),
            description=str(data["description"]),
            requirements=data["requirements"],
            digest=digest,
        )
