"""コードを変えた PR が、対応する「今を表す」文書も直しているかを確かめる（#161）。

対応は docs/README.md の鮮度の決まりと合わせる。直す必要がないときは、PR の本文に
「文書の変更なし：<理由>」を 1 行書けば通る（理由が空なら通さない）。

使い方：GITHUB_TOKEN・REPOSITORY・HEAD_BRANCH を環境変数で渡して動かす（PR の本文と変えたファイルは
API で読む）。
"""

import json
import os
import re
import sys
import urllib.request
from dataclasses import dataclass
from fnmatch import fnmatch
from typing import Any

EXEMPT_PREFIXES = ("dependabot/",)
NO_DOCS_PATTERN = re.compile(r"^\s*文書の変更なし[:：]\s*(?P<reason>\S.*)$", re.MULTILINE)
# 変えても文書の対象にしないもの
IGNORED = ("tests/*", "docs/site/data/generated.js", "uv.lock", "web/package-lock.json")

MANUAL = "src/textbook_creator/manual/*"
DESIGN = "docs/design/*"
ARCHITECTURE = "docs/architecture/*"
ADR = "docs/adr/*"
DEVELOPMENT = "docs/development/*"
SOURCE = "src/textbook_creator/*.py"


@dataclass(frozen=True)
class Rule:
    name: str
    docs: tuple[str, ...]

    def label(self) -> str:
        return "・".join(pattern.removesuffix("*") for pattern in self.docs)


SCREEN = Rule("画面", (MANUAL, DESIGN))
STRUCTURE = Rule("層の構成", (ARCHITECTURE,))
BEHAVIOR = Rule("振る舞い", (DESIGN, ARCHITECTURE, ADR, MANUAL))
DEVELOPMENT_RULES = Rule("開発の決まり", (DEVELOPMENT,))


def matches(path: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch(path, pattern) for pattern in patterns)


def rules_for(path: str, status: str) -> list[Rule]:
    """変えたファイル 1 つが求める決まり。

    status は GitHub の added・removed・renamed・modified など。
    """
    if matches(path, IGNORED) or path.startswith("docs/") or fnmatch(path, MANUAL):
        return []
    found: list[Rule] = []
    if path.startswith(("web/src/", "src/textbook_creator/entrypoints/api/")):
        found.append(SCREEN)
    if path == "pyproject.toml" or (
        fnmatch(path, SOURCE) and status in ("added", "removed", "renamed")
    ):
        found.append(STRUCTURE)
    elif fnmatch(path, SOURCE):
        found.append(BEHAVIOR)
    if path.startswith((".github/", "scripts/")):
        found.append(DEVELOPMENT_RULES)
    return found


def problems(files: list[dict[str, str]], body: str) -> list[str]:
    if NO_DOCS_PATTERN.search(body or ""):
        return []
    changed = [file["filename"] for file in files]
    needed: dict[str, tuple[Rule, list[str]]] = {}
    for file in files:
        for rule in rules_for(file["filename"], file.get("status", "modified")):
            needed.setdefault(rule.name, (rule, []))[1].append(file["filename"])
    found: list[str] = []
    for rule, sources in needed.values():
        if not any(matches(path, rule.docs) for path in changed):
            examples = "、".join(sources[:3]) + ("ほか" if len(sources) > 3 else "")
            found.append(
                f"{rule.name}を変えたのに（{examples}）、{rule.label()} のどれも直していません"
            )
    return found


def get_json(path: str, token: str) -> Any:
    request = urllib.request.Request(
        f"https://api.github.com/{path}",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def main() -> int:
    branch = os.environ["HEAD_BRANCH"]
    if branch.startswith(EXEMPT_PREFIXES):
        print(f"{branch} は対象にしません")
        return 0
    repository, token = os.environ["REPOSITORY"], os.environ["GITHUB_TOKEN"]
    owner = repository.split("/")[0]
    pulls = get_json(f"repos/{repository}/pulls?state=open&head={owner}:{branch}", token)
    if not pulls:
        print(f"{branch} の開いている PR がありません")
        return 1
    pull = pulls[0]
    files: list[dict[str, str]] = []
    page = 1
    while True:
        batch = get_json(
            f"repos/{repository}/pulls/{pull['number']}/files?per_page=100&page={page}", token
        )
        files += batch
        if len(batch) < 100:
            break
        page += 1
    found = problems(files, pull.get("body") or "")
    if found:
        print("文書の鮮度の決まり（docs/README.md）を満たしていません：")
        for problem in found:
            print(f"- {problem}")
        print("直す必要がなければ、PR の本文に「文書の変更なし：<理由>」を 1 行書いてください。")
        return 1
    print("対応する文書も直しています（または、直さない理由が書いてあります）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
