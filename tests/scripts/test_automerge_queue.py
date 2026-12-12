"""自動マージの列の決め方（scripts/automerge_queue.py。#236）。"""

import importlib.util
import re
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "automerge_queue", REPOSITORY / "scripts" / "automerge_queue.py"
)
assert spec and spec.loader
queue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(queue)


GITHUB_REPOSITORY = "hrt-0522/Textbook-Creator"


def pull(number, labels=("automerge",), draft=False, base="main", head_repo=GITHUB_REPOSITORY):
    return {
        "number": number,
        "title": f"PR {number}",
        "head": {
            "ref": f"docs/{number}-x",
            "sha": f"sha{number}",
            "repo": None if head_repo is None else {"full_name": head_repo},
        },
        "base": {"ref": base, "repo": {"full_name": GITHUB_REPOSITORY}},
        "draft": draft,
        "labels": [{"name": name} for name in labels],
    }


def check(name, conclusion: str | None = "success", status="completed", run_id=1):
    return {"id": run_id, "name": name, "status": status, "conclusion": conclusion}


def all_passed(run_id=1):
    return [check(name, run_id=run_id) for name in queue.REQUIRED_CHECKS]


def test_the_queue_is_labelled_ready_pull_requests_oldest_first():
    pulls = [
        pull(12),
        pull(3),
        pull(7, labels=()),
        pull(5, draft=True),
        pull(9, base="release"),
        pull(4, labels=("question", "automerge")),
    ]
    assert [entry.number for entry in queue.queued_pull_requests(pulls)] == [3, 4, 12]


def test_pull_requests_from_forks_never_join_the_queue():
    # 公開リポジトリでは、外の人のフォークから PR が来る。ラベルが付いていても、
    # 書き込みの権限を持つ列からは進めない（#426）。フォークが消えた PR（repo が None）も同じ
    pulls = [pull(2), pull(3, head_repo="someone/Textbook-Creator"), pull(4, head_repo=None)]
    assert [entry.number for entry in queue.queued_pull_requests(pulls)] == [2]


def test_all_required_checks_passing_is_passed():
    assert queue.check_state(all_passed(), ci_running=False) == "passed"


def test_a_running_ci_run_is_running_even_before_check_runs_exist():
    assert queue.check_state([], ci_running=True) == "running"


def ci_job_names() -> list[str]:
    """ci.yml の検査のジョブの name（jobs の下の 1 段目）。列を進める・知らせるジョブは除く。"""
    text = (REPOSITORY / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    names = re.findall(r"^    name: (.+)$", text, flags=re.MULTILINE)
    not_checks = ("自動マージ", "CI の結果を")
    return [name for name in names if not name.startswith(not_checks)]


def test_required_checks_are_the_jobs_of_the_ci():
    """列がマージの前に待つジョブと、ci.yml のジョブが食い違わない（名前を変えたら両方直す）。"""
    assert sorted(queue.REQUIRED_CHECKS) == sorted(ci_job_names())


def test_light_and_heavy_checks_are_one_job_each_side():
    """分はジョブごとに切り上げて数えるので、短い検査はまとめる（#407）。Python は分けたまま。"""
    assert len(queue.LIGHT_CHECKS) == 1
    assert len(queue.HEAVY_CHECKS) == 2
    assert queue.REQUIRED_CHECKS == queue.LIGHT_CHECKS + queue.HEAVY_CHECKS


def test_light_checks_only_is_missing():
    # ラベルの付いた PR の CI は重いジョブを飛ばす
    runs = [check(name) for name in queue.LIGHT_CHECKS]
    runs += [check(name, conclusion="skipped") for name in queue.HEAVY_CHECKS]
    assert queue.check_state(runs, ci_running=False) == "missing"


def test_a_later_skipped_run_does_not_hide_an_earlier_pass():
    runs = all_passed(run_id=1)
    runs += [check(name, conclusion="skipped", run_id=2) for name in queue.HEAVY_CHECKS]
    assert queue.check_state(runs, ci_running=False) == "passed"


def test_the_latest_run_of_each_check_decides():
    runs = all_passed(run_id=1) + [check("Python（テスト・ruff）", conclusion="failure", run_id=2)]
    assert queue.check_state(runs, ci_running=False) == "failed"
    runs.append(check("Python（テスト・ruff）", run_id=3))
    assert queue.check_state(runs, ci_running=False) == "passed"


def test_a_cancelled_run_counts_as_not_run():
    runs = all_passed()[:-1] + [check(queue.REQUIRED_CHECKS[-1], conclusion="cancelled")]
    assert queue.check_state(runs, ci_running=False) == "missing"


def test_an_in_progress_check_is_running():
    runs = all_passed()[:-1] + [
        check(queue.REQUIRED_CHECKS[-1], conclusion=None, status="in_progress")
    ]
    assert queue.check_state(runs, ci_running=False) == "running"


def test_other_check_names_are_ignored():
    runs = all_passed() + [check("merge", conclusion="failure", run_id=9)]
    assert queue.check_state(runs, ci_running=False) == "passed"


def test_a_failed_pull_request_is_skipped_even_when_behind():
    assert queue.next_action("failed", behind_by=3) == "skip"


def test_a_behind_pull_request_takes_in_main_first():
    assert queue.next_action("passed", behind_by=1) == "update"
    assert queue.next_action("running", behind_by=1) == "update"
    assert queue.next_action("missing", behind_by=1) == "update"


def test_an_up_to_date_pull_request_waits_merges_or_runs_ci():
    assert queue.next_action("running", behind_by=0) == "wait"
    assert queue.next_action("passed", behind_by=0) == "merge"
    assert queue.next_action("missing", behind_by=0) == "dispatch"


class FakeGitHub:
    """API の代わり。PR ごとの CI の状態と遅れを持ち、呼ばれた操作を記録する。"""

    def __init__(self, pulls, checks, behind):
        self.pulls = pulls
        self.checks = checks
        self.behind = behind
        self.calls = []

    def request(self, method, path, body=None):
        self.calls.append((method, path))
        if path.startswith("pulls?"):
            return self.pulls
        if path.startswith("commits/"):
            return {"check_runs": self.checks[path.split("/")[1]]}
        if path.startswith("actions/workflows/ci.yml/runs"):
            return {"workflow_runs": []}
        if path.startswith("compare/"):
            return {"behind_by": self.behind[path.split("...")[1]]}
        if path.endswith("/merge"):
            number = int(path.split("/")[1])
            self.pulls = [entry for entry in self.pulls if entry["number"] != number]
            for entry in self.behind:
                self.behind[entry] += 1
            return {}
        if path.startswith("pulls/") and path.endswith("/update-branch"):
            return {}
        if method == "GET" and path.startswith("pulls/"):
            return {"head": {"sha": "updated"}}
        return None


def test_advance_merges_the_head_then_takes_in_main_for_the_next_one_only():
    github = FakeGitHub(
        pulls=[pull(2), pull(1), pull(3)],
        checks={"sha1": all_passed(), "sha2": all_passed(), "sha3": all_passed()},
        behind={"sha1": 0, "sha2": 0, "sha3": 0},
    )
    queue.advance(github, own_run_id="")
    writes = [call for call in github.calls if call[0] != "GET"]
    assert writes == [
        ("PUT", "pulls/1/merge"),
        ("DELETE", "git/refs/heads/docs/1-x"),
        ("PUT", "pulls/2/update-branch"),
        ("POST", "actions/workflows/ci.yml/dispatches"),
    ]


def test_advance_skips_a_failed_pull_request_and_runs_ci_for_the_next():
    failed = all_passed()[:-1] + [check(queue.REQUIRED_CHECKS[-1], conclusion="failure")]
    github = FakeGitHub(
        pulls=[pull(1), pull(2)],
        checks={"sha1": failed, "sha2": [check(queue.REQUIRED_CHECKS[0])]},
        behind={"sha1": 2, "sha2": 0},
    )
    queue.advance(github, own_run_id="")
    writes = [call for call in github.calls if call[0] != "GET"]
    assert writes == [("POST", "actions/workflows/ci.yml/dispatches")]


def permission_blocks(path):
    """ワークフローの permissions: の中身を、出てくる順に返す（字下げで読む）。"""
    lines = (REPOSITORY / path).read_text().splitlines()
    blocks = []
    for index, line in enumerate(lines):
        if line.strip() != "permissions:":
            continue
        indent = len(line) - len(line.lstrip())
        block = {}
        for inner in lines[index + 1 :]:
            if inner.strip().startswith("#") or not inner.strip():
                continue
            if len(inner) - len(inner.lstrip()) <= indent:
                break
            key, _, value = inner.strip().partition(":")
            block[key] = value.strip()
        blocks.append(block)
    return blocks


# 列を進めるのに要る権限。ないと API が 403 を返し、列が止まる（#243）
NEEDED_PERMISSIONS = {
    "contents": "write",
    "pull-requests": "write",
    "issues": "write",
    "actions": "write",
    "checks": "read",
}


def test_the_automerge_workflow_can_read_and_write_what_the_queue_uses():
    (block,) = permission_blocks(".github/workflows/automerge.yml")
    assert NEEDED_PERMISSIONS.items() <= block.items()


def test_the_ci_job_that_calls_automerge_passes_the_same_permissions():
    # 呼ぶ側が渡さない権限は、呼ばれる側でも使えない
    blocks = permission_blocks(".github/workflows/ci.yml")
    assert any(NEEDED_PERMISSIONS.items() <= block.items() for block in blocks)


def status(number, state, behind_by=0, heavy_running=False):
    entry = queue.queued_pull_requests([pull(number)])[0]
    return queue.QueueStatus(entry, state, behind_by, heavy_running)


def chosen(statuses):
    choice = queue.choose(statuses)
    return choice and (choice[0], choice[1].number)


def test_a_ready_pull_request_is_merged_before_the_head_is_worked_on():
    # 番号の小さい PR が列に戻ってきても、CI を通し終えた PR を先にマージする（やり直しを出さない）
    assert chosen([status(212, "missing"), status(216, "passed")]) == ("merge", 216)


def test_no_second_heavy_ci_starts_while_one_is_running():
    # 2026-12-10：#216 の CI 中に #212 が列に戻り、重い CI が 2 本並んだ
    statuses = [status(212, "missing"), status(216, "running", heavy_running=True)]
    assert chosen(statuses) == ("wait", 216)


def test_otherwise_the_head_is_worked_on_in_order():
    statuses = [
        status(1, "failed", behind_by=2),
        status(2, "missing", behind_by=1),
        status(3, "missing"),
    ]
    assert chosen(statuses) == ("update", 2)


def test_nothing_to_do_when_every_pull_request_failed():
    assert queue.choose([status(1, "failed"), status(2, "failed")]) is None
