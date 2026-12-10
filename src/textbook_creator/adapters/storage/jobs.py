"""仕事の記録の置き場（books/<本>/jobs/<ID>.json。#149）。"""

from pathlib import Path

from textbook_creator.common.files import read_json, write_json_atomic
from textbook_creator.domain.jobs import Job
from textbook_creator.domain.layout import BookPaths


class JobStore:
    def __init__(self, paths: BookPaths) -> None:
        self.dir = paths.jobs_dir

    def path(self, job_id: str) -> Path:
        return self.dir / f"{job_id}.json"

    def save(self, job: Job) -> None:
        write_json_atomic(self.path(job.id), job.to_json())

    def get(self, job_id: str) -> Job | None:
        if "/" in job_id or not job_id.startswith("job-"):
            return None
        data = read_json(self.path(job_id))
        return Job.from_json(data) if data else None

    def jobs(self) -> list[Job]:
        if not self.dir.exists():
            return []
        found = [read_json(path) for path in sorted(self.dir.glob("job-*.json"), reverse=True)]
        return [Job.from_json(data) for data in found if data]
