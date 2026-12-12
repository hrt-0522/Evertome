"""重い検査（Python・API の約束と画面）を動かす条件（.github/workflows/ci.yml。#236・#408）。"""

import re
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
CI = (REPOSITORY / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
HEAVY_JOBS = ("python", "api-and-web")


def job_condition(job_id):
    """ジョブの if:（>- で折り返したものを 1 行にする）。"""
    match = re.search(
        rf"^  {job_id}:\n(?:    .*\n)*?    if: >-\n((?:      .*\n)+)", CI, re.MULTILINE
    )
    assert match, f"ci.yml の {job_id} に if: >- がない"
    return " ".join(line.strip() for line in match.group(1).splitlines())


def test_heavy_checks_do_not_run_on_draft_pull_requests():
    """下書きの PR では重い検査を動かさない。

    下書きで作り、ラベルを付けてから準備完了にする（#408）。
    """
    for job_id in HEAVY_JOBS:
        assert "!github.event.pull_request.draft" in job_condition(job_id), job_id


def test_heavy_checks_still_run_when_a_draft_becomes_ready_without_the_label():
    for job_id in HEAVY_JOBS:
        assert '"ready_for_review"' in job_condition(job_id), job_id


def test_heavy_checks_wait_for_the_queue_on_labelled_pull_requests():
    for job_id in HEAVY_JOBS:
        assert "!contains(github.event.pull_request.labels.*.name, 'automerge')" in job_condition(
            job_id
        ), job_id
