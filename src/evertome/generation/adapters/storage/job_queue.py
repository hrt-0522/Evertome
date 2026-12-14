"""仕事の列の置き場（domain/ports.py の JobQueue。#270）：books/.server/queue/ のファイル。

- pending/<仕事>.json：待っている仕事（どの本の仕事か）
- claimed/<仕事>@<ワーカー>.json：ワーカーが借りている仕事。待っているファイルの名前を変えて借りる
  （名前の付け替えは 1 つだけが勝つので、2 つのワーカーが同じ仕事を取らない）
- cancel/<仕事>：取り消しの頼み（動いている仕事は、ワーカーがこれを見て止める）
- workers/<ワーカー>.json：ワーカーが動いている印（最後に打った時刻）

置き場は本の置き場と同じ場所にあるので、同じフォルダを見るプロセスどうし（API とワーカー）は、
別のプロセスでもつながる。大きな規模では、メッセージの仲立ち（列のサービス）に替える。
"""

import os
from pathlib import Path

from evertome.common.files import read_json, write_json_atomic
from evertome.generation.domain.jobs import Claim

SEPARATOR = "@"


class FileJobQueue:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.pending_dir = root / "pending"
        self.claimed_dir = root / "claimed"
        self.cancel_dir = root / "cancel"
        self.workers_dir = root / "workers"

    def enqueue(self, book_id: str, job_id: str) -> None:
        write_json_atomic(self.pending_dir / f"{job_id}.json", {"book_id": book_id})

    def withdraw(self, job_id: str) -> bool:
        try:
            (self.pending_dir / f"{job_id}.json").unlink()
        except FileNotFoundError:
            return False
        return True

    def pending(self) -> list[Claim]:
        return [
            Claim(book_id=self.book_of(path), job_id=path.stem)
            for path in sorted(self.pending_dir.glob("*.json"))
        ]

    def claim(self, worker_id: str) -> Claim | None:
        self.claimed_dir.mkdir(parents=True, exist_ok=True)
        for path in sorted(self.pending_dir.glob("*.json")):  # 仕事の ID は受け付けた時刻の順
            book_id = self.book_of(path)
            target = self.claimed_dir / f"{path.stem}{SEPARATOR}{worker_id}.json"
            try:
                os.rename(path, target)
            except FileNotFoundError:  # ほかのワーカーが先に借りた
                continue
            return Claim(book_id=book_id, job_id=path.stem, worker_id=worker_id)
        return None

    def claims(self) -> list[Claim]:
        found = []
        for path in sorted(self.claimed_dir.glob("*.json")):
            job_id, _, worker_id = path.stem.partition(SEPARATOR)
            found.append(Claim(book_id=self.book_of(path), job_id=job_id, worker_id=worker_id))
        return found

    def release(self, job_id: str) -> None:
        for path in self.claimed_dir.glob(f"{job_id}{SEPARATOR}*.json"):
            path.unlink(missing_ok=True)
        (self.cancel_dir / job_id).unlink(missing_ok=True)

    def request_cancel(self, job_id: str) -> None:
        self.cancel_dir.mkdir(parents=True, exist_ok=True)
        (self.cancel_dir / job_id).touch()

    def cancel_requested(self, job_id: str) -> bool:
        return (self.cancel_dir / job_id).exists()

    def beat(self, worker_id: str, at: float) -> None:
        write_json_atomic(self.workers_dir / f"{worker_id}.json", {"beat_at": at})

    def alive_workers(self, now: float, lease_seconds: float) -> list[str]:
        alive = []
        for path in sorted(self.workers_dir.glob("*.json")):
            beat_at = (read_json(path, {}) or {}).get("beat_at")
            if isinstance(beat_at, int | float) and now - beat_at <= lease_seconds:
                alive.append(path.stem)
        return alive

    @staticmethod
    def book_of(path: Path) -> str:
        return str((read_json(path, {}) or {}).get("book_id", ""))
