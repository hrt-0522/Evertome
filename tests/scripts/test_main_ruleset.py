"""main を守るルールセット（infra/github/main-ruleset.json）と、CI が出す印が合っているか（#403）。

ルールセットは GitHub に API で当てる（docs/operations/github.md）。ここでは、当てる中身が
「PR と重い CI を通らない変更は main に入らない」を満たし、CI がその印を本当に出すかを確かめる。
"""

import json
import re
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
RULESET = json.loads((REPOSITORY / "infra" / "github" / "main-ruleset.json").read_text())
CI = (REPOSITORY / ".github" / "workflows" / "ci.yml").read_text()
# GitHub Actions（GITHUB_TOKEN）の GitHub App の ID。ほかの誰かが同じ名前の印を出しても数えない
GITHUB_ACTIONS_APP_ID = 15368


def rule(rule_type):
    (found,) = [entry for entry in RULESET["rules"] if entry["type"] == rule_type]
    return found


def required_context():
    (check,) = rule("required_status_checks")["parameters"]["required_status_checks"]
    return check


def job_block(job_id):
    """ci.yml の jobs: の下の 1 つのジョブの中身（字下げで切り出す）。"""
    match = re.search(rf"^  {job_id}:\n((?:(?:    .*)?\n)+)", CI, re.MULTILINE)
    assert match, f"ci.yml に {job_id} のジョブがない"
    return match.group(1)


def test_the_ruleset_protects_the_default_branch_and_no_one_bypasses_it():
    assert RULESET["target"] == "branch"
    assert RULESET["enforcement"] == "active"
    assert RULESET["conditions"]["ref_name"]["include"] == ["~DEFAULT_BRANCH"]
    assert RULESET["bypass_actors"] == []


def test_the_ruleset_forbids_deleting_and_rewriting_main():
    rule("deletion")
    rule("non_fast_forward")
    rule("required_linear_history")


def test_changes_reach_main_only_through_a_squashed_pull_request():
    assert rule("pull_request")["parameters"]["allowed_merge_methods"] == ["squash"]


def test_the_full_ci_must_pass_on_an_up_to_date_branch():
    parameters = rule("required_status_checks")["parameters"]
    assert parameters["strict_required_status_checks_policy"] is True
    assert required_context()["integration_id"] == GITHUB_ACTIONS_APP_ID


def test_ci_reports_the_required_context_only_after_every_heavy_job_passed():
    block = job_block("full-ci-status")
    assert f"context={required_context()['context']}" in block
    assert "statuses: write" in block
    # 飛ばした（skipped）ジョブは通ったと数えない。ラベル付きの PR の軽い CI では、印を出さない
    for job_id in ("pr-rules", "docs-freshness", "python", "api", "web"):
        assert f"needs.{job_id}.result == 'success'" in block


def test_ci_reports_on_the_pull_requests_head_not_on_the_merge_commit():
    assert "github.event.pull_request.head.sha || github.sha" in job_block("full-ci-status")


def test_the_queue_merges_only_after_the_context_is_reported():
    needs = re.search(r"needs: \[(.*)\]", job_block("automerge"))
    assert needs and "full-ci-status" in needs.group(1)
