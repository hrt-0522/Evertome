"""自動マージの列を 1 本ずつ進める（.github/workflows/automerge.yml から動かす。#236）。

`automerge` のラベルが付いた PR を番号の小さい順に並べ、先頭の 1 本だけを進める。
main の取り込みと重い CI は、一度に 1 本だけ動く（マージキューの代わり。個人の非公開リポジトリでは
マージキューを使えない）。並べて進めると、1 本マージするたびに待っている PR がすべて取り込みと CI を
やり直し、n 本で n×(n+1)/2 回 CI が動く（2026-12-09 に Actions の無料の分を使い切った）。

まず列全体を見る（#250）：

- CI を通し終えて main より遅れていない PR があれば、番号に関係なくそれを先にマージする
  （番号の小さい PR が列に戻ってきても、通した CI をやり直しにしない）
- 列のどれかで重い CI（dispatch した CI）が動いていれば、新しく動かさずに待つ（重い CI は 1 本だけ）

そのうえで、先頭の PR に対して、上から順に当てはまるものを 1 つ行う：

1. CI が落ちている → 飛ばして次の PR へ（push し直せば、新しい commit で列に戻る）
2. main より遅れている → main を取り込み、CI を動かす。ここで止まる
3. CI が動いている → 終わるのを待つ。ここで止まる（終わるとまたここが動く）
4. CI が全部通っている → マージして、次の PR へ
5. CI がまだない → CI を動かす。ここで止まる

取り込めない（ぶつかる、main に .github/workflows/ の変更が入った。#166）・マージできない PR は、
`automerge` を外して理由をコメントし、次の PR へ進む。

状態はどこにも持たず、毎回 PR と CI の結果（check run）から読み直す。
どの出来事から動いても同じ答えになる。

使い方：GITHUB_TOKEN・REPOSITORY を環境変数で渡して動かす。RUN_ID（今動いている CI の run。
CI の最後のジョブから呼ばれたとき）は、動いている CI に数えない。
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Literal

LABEL = "automerge"
BASE_BRANCH = "main"
CI_WORKFLOW = "ci.yml"
# マージの前に通っていなければならない CI のジョブ（ci.yml の name）。
# 分はジョブごとに切り上げて数えるので、短い検査は 1 つのジョブにまとめてある（#407）。
# 軽い検査：ラベルの付いた PR でも push のたびに動く
LIGHT_CHECKS = ("PR の決まり・文書の鮮度",)
# 重い検査：列の先頭になってから 1 回だけ動く
HEAVY_CHECKS = (
    "Python（テスト・ruff）",
    "API の約束と画面（Spectral・壊す変更・型・ビルド）",
)
REQUIRED_CHECKS = LIGHT_CHECKS + HEAVY_CHECKS
FAILED_CONCLUSIONS = ("failure", "timed_out", "action_required", "startup_failure")
UPDATE_WAIT_SECONDS = 150

CheckState = Literal["passed", "failed", "running", "missing"]
Action = Literal["skip", "update", "wait", "merge", "dispatch"]


@dataclass(frozen=True)
class QueuedPullRequest:
    number: int
    title: str
    branch: str
    head_sha: str


def queued_pull_requests(pulls: list[dict[str, Any]]) -> list[QueuedPullRequest]:
    """列に並ぶ PR を、番号の小さい順に返す（ラベルあり・下書きでない・main へ向けたもの・
    このリポジトリのブランチから出たもの）。

    フォークから来た PR は並べない。列は書き込みの権限で main を取り込み、マージするので、
    外の人のコードを人の目を通さずに進めないため（#426）。
    """
    queued = [
        QueuedPullRequest(
            number=pull["number"],
            title=pull["title"],
            branch=pull["head"]["ref"],
            head_sha=pull["head"]["sha"],
        )
        for pull in pulls
        if LABEL in {label["name"] for label in pull.get("labels", [])}
        and not pull.get("draft")
        and pull["base"]["ref"] == BASE_BRANCH
        and from_same_repository(pull)
    ]
    return sorted(queued, key=lambda pull: pull.number)


def from_same_repository(pull: dict[str, Any]) -> bool:
    """PR のブランチが、向けた先と同じリポジトリにあるか。

    フォークが消えた PR は head.repo が None になる。これも並べない。
    """
    head_repository = pull["head"].get("repo") or {}
    return head_repository.get("full_name") == pull["base"]["repo"]["full_name"]


def check_state(check_runs: list[dict[str, Any]], ci_running: bool) -> CheckState:
    """PR の先頭の commit について、CI がどこまで済んだか。

    ジョブごとに、飛ばされた（skipped）ものを除いた一番新しい check run を見る。ラベルの付いた PR の
    CI は重いジョブを飛ばすので、同じ commit に「通った」と「飛ばした」が並ぶことがある。
    取り消された（cancelled）ものは、新しい CI に置き換えられたとみなし、ないものと同じに扱う。
    """
    if ci_running:
        return "running"
    latest: dict[str, dict[str, Any]] = {}
    for run in check_runs:
        name = run["name"]
        if name not in REQUIRED_CHECKS or run.get("conclusion") == "skipped":
            continue
        if name not in latest or run["id"] > latest[name]["id"]:
            latest[name] = run
    if any(run["status"] != "completed" for run in latest.values()):
        return "running"
    if any(run.get("conclusion") in FAILED_CONCLUSIONS for run in latest.values()):
        return "failed"
    if any(
        name not in latest or latest[name].get("conclusion") != "success"
        for name in REQUIRED_CHECKS
    ):
        return "missing"
    return "passed"


def next_action(state: CheckState, behind_by: int) -> Action:
    """先頭の PR に対してすること（このファイルの先頭の 1〜5）。"""
    if state == "failed":
        return "skip"
    if behind_by > 0:
        return "update"
    if state == "running":
        return "wait"
    if state == "passed":
        return "merge"
    return "dispatch"


@dataclass(frozen=True)
class QueueStatus:
    pull: QueuedPullRequest
    state: CheckState
    behind_by: int
    # 列が dispatch した重い CI が動いている
    heavy_running: bool


def choose(statuses: list[QueueStatus]) -> tuple[Action, QueuedPullRequest] | None:
    """列全体を見て、次にすること（このファイルの先頭の説明）。statuses は番号の順。"""
    for status in statuses:
        if status.state == "passed" and status.behind_by == 0:
            return "merge", status.pull
    for status in statuses:
        if status.heavy_running:
            return "wait", status.pull
    for status in statuses:
        action = next_action(status.state, status.behind_by)
        if action != "skip":
            return action, status.pull
    return None


class GitHub:
    def __init__(self, repository: str, token: str) -> None:
        self.repository = repository
        self.token = token

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(
            f"https://api.github.com/repos/{self.repository}/{path}",
            data=data,
            method=method,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            content = response.read()
        return json.loads(content) if content else None


def error_message(error: urllib.error.HTTPError) -> str:
    try:
        return json.loads(error.read()).get("message", str(error))
    except (ValueError, AttributeError):
        return str(error)


def running_ci_events(github: GitHub, sha: str, own_run_id: str) -> set[str]:
    """この commit で動いている CI の起こり方。

    dispatch した直後で、まだ check run がない run も数える。
    """
    runs = github.request(
        "GET", f"actions/workflows/{CI_WORKFLOW}/runs?head_sha={sha}&per_page=100"
    )
    return {
        run["event"]
        for run in runs["workflow_runs"]
        if run["status"] != "completed" and str(run["id"]) != own_run_id
    }


def drop_from_queue(github: GitHub, pull: QueuedPullRequest, reason: str) -> None:
    github.request("DELETE", f"issues/{pull.number}/labels/{LABEL}")
    github.request(
        "POST",
        f"issues/{pull.number}/comments",
        {
            "body": f"{reason}。自動マージの列から外しました（`{LABEL}` を外しました）。"
            f"直して push してから、`{LABEL}` を付け直してください"
            "（列の順に CI を動かしてマージします）。"
        },
    )
    print(f"#{pull.number} を列から外しました：{reason}")


def dispatch_ci(github: GitHub, pull: QueuedPullRequest) -> None:
    github.request("POST", f"actions/workflows/{CI_WORKFLOW}/dispatches", {"ref": pull.branch})


def update_branch(github: GitHub, pull: QueuedPullRequest, behind_by: int) -> bool:
    """main を取り込んで CI を動かす。取り込めなければ列から外して False。"""
    try:
        github.request(
            "PUT", f"pulls/{pull.number}/update-branch", {"expected_head_sha": pull.head_sha}
        )
    except urllib.error.HTTPError as error:
        message = error_message(error)
        print(message)
        # GITHUB_TOKEN は workflows の権限を持てないので、main の新しい変更に .github/workflows/ が
        # 入っていると取り込めない（#166）
        if "workflows" in message and "permission" in message:
            reason = (
                f"main より {behind_by} 個遅れていますが、main の新しい変更に .github/workflows/ の"
                "変更が入っているため、自動では取り込めません"
                "（GitHub の決まりで、自動マージの権限ではワークフローを書き換えられない）。"
                "手で main を取り込んでください"
            )
        else:
            reason = (
                f"main より {behind_by} 個遅れていますが、自動で main を取り込めませんでした"
                "（ぶつかっている可能性があります）。手で main を取り込んでください"
            )
        drop_from_queue(github, pull, reason)
        return False
    # 取り込みは後ろで進むので、PR の先頭が変わるまで待つ
    for _ in range(UPDATE_WAIT_SECONDS // 5):
        updated = github.request("GET", f"pulls/{pull.number}")["head"]["sha"]
        if updated != pull.head_sha:
            dispatch_ci(github, pull)
            print(
                f"#{pull.number} に main を取り込み（{updated}）、CI を動かしました。"
                "通ればマージします"
            )
            return True
        time.sleep(5)
    raise TimeoutError(f"#{pull.number} の取り込みが {UPDATE_WAIT_SECONDS} 秒で終わりませんでした")


def merge(github: GitHub, pull: QueuedPullRequest) -> bool:
    try:
        github.request(
            "PUT",
            f"pulls/{pull.number}/merge",
            {
                "merge_method": "squash",
                "sha": pull.head_sha,
                "commit_title": f"{pull.title} (#{pull.number})",
            },
        )
    except urllib.error.HTTPError as error:
        drop_from_queue(
            github, pull, f"CI は通りましたが、マージできませんでした（{error_message(error)}）"
        )
        return False
    try:
        github.request("DELETE", f"git/refs/heads/{pull.branch}")
    except urllib.error.HTTPError:
        print(f"ブランチを消せませんでした（{pull.branch}）")
    print(f"#{pull.number} をマージしました")
    return True


def read_status(github: GitHub, pull: QueuedPullRequest, own_run_id: str) -> QueueStatus:
    check_runs = github.request("GET", f"commits/{pull.head_sha}/check-runs?per_page=100")
    events = running_ci_events(github, pull.head_sha, own_run_id)
    state = check_state(check_runs["check_runs"], ci_running=bool(events))
    behind_by = github.request("GET", f"compare/{BASE_BRANCH}...{pull.head_sha}")["behind_by"]
    return QueueStatus(pull, state, behind_by, heavy_running="workflow_dispatch" in events)


def advance(github: GitHub, own_run_id: str) -> None:
    # マージや列から外すたびに読み直す。1 回ごとに列が 1 本減るので、本数 + 1 回で必ず終わる
    pulls = github.request("GET", f"pulls?state=open&base={BASE_BRANCH}&per_page=100")
    for _ in range(len(pulls) + 1):
        queue = queued_pull_requests(pulls)
        if not queue:
            print("列に並んでいる PR はありません")
            return
        print("列：" + " → ".join(f"#{pull.number}" for pull in queue))
        statuses = [read_status(github, pull, own_run_id) for pull in queue]
        for status in statuses:
            print(
                f"#{status.pull.number}：CI は {status.state}、main より {status.behind_by} 個遅れ"
                + ("（重い CI が動いている）" if status.heavy_running else "")
            )
        choice = choose(statuses)
        if choice is None:
            print(
                "列の PR はどれも進められません（CI が落ちているものは、push し直すと列に戻ります）"
            )
            return
        action, pull = choice
        print(f"→ #{pull.number}：{action}")
        if action == "wait":
            return
        if action == "dispatch":
            dispatch_ci(github, pull)
            print(f"#{pull.number} の CI を動かしました。通ればマージします")
            return
        if action == "update":
            behind_by = next(s.behind_by for s in statuses if s.pull == pull)
            if update_branch(github, pull, behind_by):
                return
        else:
            # マージすると main が進み、ほかの PR は遅れる。読み直して次の 1 本に進む
            merge(github, pull)
        pulls = github.request("GET", f"pulls?state=open&base={BASE_BRANCH}&per_page=100")


def main() -> int:
    github = GitHub(os.environ["REPOSITORY"], os.environ["GITHUB_TOKEN"])
    advance(github, os.environ.get("RUN_ID", ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
