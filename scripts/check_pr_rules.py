"""PR が Issue につながっているかを確かめる（docs/development/contributing.md 0・2・3 節。#116）。

CI の pull_request で動かす。決まった処理なので、人やエージェントの注意に頼らずプログラムで止める。

- ブランチ名が <type>/<Issue 番号>-<英語のケバブケース> の形
- 本文に Closes #番号（Fixes・Resolves も可）があり、ブランチ名の番号がその中に入っている
- その番号の Issue があり、PR ではなく、開いている
- 題が Conventional Commits の形（<type>(<scope>): <要約>）。squash のマージで main のコミットの
  題になり、道具のバージョンもこの type で決まる（#401）

dependabot の PR は対象にしない。

使い方：GITHUB_TOKEN・REPOSITORY・HEAD_BRANCH・PR_TITLE・PR_BODY を環境変数で渡して動かす。
"""

import json
import os
import re
import sys
import urllib.error
import urllib.request
from typing import Any

TYPES = ("feat", "fix", "docs", "refactor", "ci", "build", "test", "chore", "perf", "style")
BRANCH_PATTERN = re.compile(rf"^(?:{'|'.join(TYPES)})/(?P<number>\d+)-[a-z0-9]+(?:-[a-z0-9]+)*$")
CLOSING_PATTERN = re.compile(
    r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)\b", re.IGNORECASE
)
TITLE_PATTERN = re.compile(rf"^(?:{'|'.join(TYPES)})(?:\([a-z0-9-]+\))?!?: \S")
EXEMPT_PREFIXES = ("dependabot/",)


def branch_issue_number(branch: str) -> int | None:
    match = BRANCH_PATTERN.match(branch)
    return int(match["number"]) if match else None


def closing_issue_numbers(body: str) -> set[int]:
    return {int(number) for number in CLOSING_PATTERN.findall(body or "")}


def link_problems(branch: str, body: str) -> tuple[list[str], int | None]:
    """ブランチ名と本文だけで分かる問題と、確かめる Issue の番号。"""
    problems: list[str] = []
    number = branch_issue_number(branch)
    if number is None:
        problems.append(
            f"ブランチ名「{branch}」が <type>/<Issue 番号>-<英語のケバブケース> の形ではありません"
            f"（type は {'・'.join(TYPES)}。例：docs/27-issue-workflow）"
        )
    closing = closing_issue_numbers(body)
    if not closing:
        problems.append("PR の本文に Closes #番号 がありません")
    elif number is not None and number not in closing:
        listed = "・".join(f"#{value}" for value in sorted(closing))
        problems.append(
            f"ブランチ名の Issue #{number} が、本文で閉じる Issue（{listed}）に入っていません"
        )
    return problems, number


def title_problems(title: str) -> list[str]:
    if TITLE_PATTERN.match(title or ""):
        return []
    return [
        f"PR の題「{title}」が <type>(<scope>): <要約> の形ではありません"
        f"（type は {'・'.join(TYPES)}。例：docs: 決まりを直す）"
    ]


def issue_problems(number: int, issue: dict[str, Any] | None) -> list[str]:
    if issue is None:
        return [f"Issue #{number} が見つかりません"]
    if "pull_request" in issue:
        return [f"#{number} は Issue ではなく PR です"]
    if issue.get("state") != "open":
        return [f"Issue #{number} は閉じています"]
    return []


def get_json(path: str, token: str) -> Any:
    request = urllib.request.Request(
        f"https://api.github.com/{path}",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def fetch_pull_request(repository: str, branch: str, token: str) -> tuple[str, str]:
    """PR の題と本文を API で読む。

    workflow_dispatch の CI（自動マージが main を取り込んだあと。#159）には、イベントに
    題と本文がない。
    """
    owner = repository.split("/")[0]
    pulls = get_json(f"repos/{repository}/pulls?state=open&head={owner}:{branch}", token)
    if not pulls:
        return "", ""
    return pulls[0].get("title") or "", pulls[0].get("body") or ""


def fetch_issue(repository: str, number: int, token: str) -> dict[str, Any] | None:
    try:
        return get_json(f"repos/{repository}/issues/{number}", token)
    except urllib.error.HTTPError as error:
        if error.code in (404, 410):
            return None
        raise


def main() -> int:
    branch = os.environ["HEAD_BRANCH"]
    if branch.startswith(EXEMPT_PREFIXES):
        print(f"{branch} は対象にしません")
        return 0
    repository, token = os.environ["REPOSITORY"], os.environ["GITHUB_TOKEN"]
    title, body = os.environ.get("PR_TITLE", ""), os.environ.get("PR_BODY", "")
    if os.environ.get("EVENT_NAME") == "workflow_dispatch":
        title, body = fetch_pull_request(repository, branch, token)
    problems, number = link_problems(branch, body)
    problems += title_problems(title)
    if number is not None:
        issue = fetch_issue(repository, number, token)
        problems += issue_problems(number, issue)
    if problems:
        print("PR の決まり（docs/development/contributing.md 0・2・3 節）を満たしていません：")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print(f"Issue #{number} につながっています")
    return 0


if __name__ == "__main__":
    sys.exit(main())
