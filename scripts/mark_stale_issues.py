"""動きのない Issue に「見直し」の印を付ける（#160）。

毎日 GitHub Actions（.github/workflows/stale-issues.yml）で動かす。自動では閉じない。

- 開いている Issue（PR は除く）のうち、STALE_DAYS 日動きのないものに「見直し」のラベルを付け、
  見直しを頼むコメントを書く
- 印を付けたあと人が動かしたら（コメント・ラベル・本文などで更新があったら）、ラベルを外す

STALE_DAYS は、閉じた Issue 42 件が作ってから閉じるまで最長 11.4 日だったこと（2026-12-08）
から 14 にした。

使い方：GITHUB_TOKEN・REPOSITORY を環境変数で渡して動かす。DRY_RUN=1 なら書き込まない。
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from typing import Any

STALE_DAYS = 14
LABEL = "見直し"
LABEL_COLOR = "fbca04"
MARKER = "<!-- stale-issue-review -->"
# 印のコメントとラベルを付けたことで変わる更新時刻を、人の動きと見なさない幅
OWN_UPDATE_SLACK = timedelta(minutes=5)


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def decide(
    issue: dict[str, Any], marked_at: datetime | None, now: datetime, stale_days: int = STALE_DAYS
) -> str | None:
    """ "mark"（印を付ける）、"unmark"（印を外す）、None（何もしない）。"""
    if "pull_request" in issue:
        return None
    labels = {label["name"] for label in issue.get("labels", [])}
    updated_at = parse_time(issue["updated_at"])
    if LABEL in labels:
        if marked_at is not None and updated_at > marked_at + OWN_UPDATE_SLACK:
            return "unmark"
        return None
    if now - updated_at >= timedelta(days=stale_days):
        return "mark"
    return None


def comment_body(stale_days: int = STALE_DAYS) -> str:
    return (
        f"{MARKER}\n{stale_days} 日動きがないので、「{LABEL}」の印を付けました。"
        "まだ要るか、中身が古くなっていないかを見てください。\n\n"
        "- 済んでいたら、どの PR やコードで済んだかを書いて閉じる\n"
        "- 要らなくなっていたら、理由を書いて閉じる\n"
        "- まだ要るなら、今の状況をひとこと書く（書き込むと次の見回りで印が外れます）\n\n"
        "自動では閉じません。"
    )


class GitHub:
    def __init__(self, repository: str, token: str, dry_run: bool) -> None:
        self.repository, self.token, self.dry_run = repository, token, dry_run

    def call(self, method: str, path: str, payload: Any = None) -> Any:
        data = None if payload is None else json.dumps(payload).encode()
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
            body = response.read()
            return json.loads(body) if body else None

    def write(self, method: str, path: str, payload: Any = None) -> None:
        if self.dry_run:
            print(f"（DRY_RUN）{method} {path}")
            return
        self.call(method, path, payload)

    def open_issues(self) -> list[dict[str, Any]]:
        issues: list[dict[str, Any]] = []
        page = 1
        while True:
            batch = self.call("GET", f"issues?state=open&per_page=100&page={page}")
            issues += batch
            if len(batch) < 100:
                return issues
            page += 1

    def marked_at(self, number: int) -> datetime | None:
        comments = self.call("GET", f"issues/{number}/comments?per_page=100")
        times = [parse_time(c["created_at"]) for c in comments if MARKER in (c.get("body") or "")]
        return max(times) if times else None

    def ensure_label(self) -> None:
        try:
            self.call("GET", f"labels/{urllib.parse.quote(LABEL)}")
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            self.write(
                "POST",
                "labels",
                {"name": LABEL, "color": LABEL_COLOR, "description": "動きがないので見直す"},
            )


def main() -> int:
    github = GitHub(
        os.environ["REPOSITORY"], os.environ["GITHUB_TOKEN"], os.environ.get("DRY_RUN") == "1"
    )
    github.ensure_label()
    now = datetime.now(UTC)
    for issue in github.open_issues():
        number = issue["number"]
        labeled = LABEL in {label["name"] for label in issue.get("labels", [])}
        marked_at = github.marked_at(number) if labeled else None
        action = decide(issue, marked_at, now)
        if action == "mark":
            github.write("POST", f"issues/{number}/comments", {"body": comment_body()})
            github.write("POST", f"issues/{number}/labels", {"labels": [LABEL]})
            print(f"#{number} に印を付けました（最後の動き：{issue['updated_at']}）")
        elif action == "unmark":
            github.write("DELETE", f"issues/{number}/labels/{urllib.parse.quote(LABEL)}")
            print(f"#{number} は動きがあったので印を外しました")
    return 0


if __name__ == "__main__":
    sys.exit(main())
