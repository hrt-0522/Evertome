"""本のフォルダの変化を見分ける印（#150）。"""

import os

from evertome.generation.adapters.storage.changes import RECENT_RUNS, BookChangeProbe
from evertome.generation.domain.layout import BookPaths


def touch(path, text="x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_marks_change_only_where_files_changed(tmp_path):
    paths = BookPaths(tmp_path / "hon")
    touch(paths.meta_path, "{}")
    probe = BookChangeProbe(paths)
    before = probe.fingerprints()
    assert {"book", "loop", "intake", "chat", "revisions", "ledger", "versions"} <= before.keys()

    touch(paths.chat_dir / "conversation.jsonl", "{}\n")
    touch(paths.jobs_dir / "job-0123456789abcdef-01234567.json", "{}")
    after = probe.fingerprints()
    changed = {key for key in after if after[key] != before.get(key)}
    assert changed == {"chat", "job/job-0123456789abcdef-01234567"}


def test_only_recent_runs_are_watched(tmp_path):
    paths = BookPaths(tmp_path / "hon")
    names = [f"20261210-0000{number}-write-abcd" for number in range(RECENT_RUNS + 2)]
    for name in names:
        touch(paths.runs_dir / name / "run.json", "{}")
    touch(paths.runs_dir / "notifications.jsonl", "{}\n")
    marks = BookChangeProbe(paths).fingerprints()
    watched = sorted(key.removeprefix("run/") for key in marks if key.startswith("run/"))
    assert watched == names[-RECENT_RUNS:]
    assert marks["notifications"] != (0, 0)

    spans = paths.runs_dir / names[-1] / "spans.jsonl"
    touch(spans, "{}\n")
    os.utime(spans, ns=(1, 1))
    assert BookChangeProbe(paths).fingerprints()[f"spans/{names[-1]}"] == (1, 3)
