"""依存のライセンスが、許す一覧に入っているかを確かめる（#276）。

- Python：uv.lock のとおりに入れた環境の全部の配布物（importlib.metadata で読む。道具は除く）
- 画面：clients/web/package-lock.json の、ビルドした画面に入る依存（dev でないもの）

許す一覧から外れたものがあれば、名前とライセンスを出して 1 で終わる。ライセンスが分からないものも
落とす（黙って通さない）。例外は理由と一緒に EXCEPTIONS に書く。一覧と注意は
docs/development/dependencies.md にある。

使い方：uv run python scripts/check_licenses.py
"""

import json
import re
import sys
from importlib.metadata import Distribution, distributions
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
PACKAGE_LOCK = REPOSITORY / "clients" / "web" / "package-lock.json"
OWN_PACKAGES = {"evertome", "evertome-web"}

ALLOWED = {
    "MIT",
    "MIT-0",
    "0BSD",
    "BSD",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "Apache-2.0",
    "ISC",
    "PSF-2.0",
    "Python-2.0",
    "MPL-2.0",
    "OFL-1.1",
    "CC0-1.0",
    "Unlicense",
    "BlueOak-1.0.0",
}
# 名前 → 理由。許す一覧から外れても使ってよいと決めたもの
EXCEPTIONS: dict[str, str] = {
    # LICENSE のファイルは MIT だが、メタデータに書いていない。中の axe-core は MPL-2.0。
    # 開発だけで使い（画面のテストの axe.min.js）、配布物に入らない（#370）
    "axe-playwright-python": "MIT（メタデータなし）。開発の画面のテストだけで使う",
    # mermaid（ユーザーガイドの図。#487）が使う色の計算。LICENSE のファイルは MIT だが、
    # package.json に license を書いていない
    "khroma": "MIT（メタデータなし）。mermaid が使う",
}

# メタデータの書き方の揺れを、SPDX の名前にそろえる
ALIASES = {
    "MIT License": "MIT",
    "MIT license": "MIT",  # rfc3339-validator（#415）
    "BSD License": "BSD",
    "BSD 2-Clause License": "BSD-2-Clause",
    "BSD 3-Clause License": "BSD-3-Clause",
    "Apache 2.0": "Apache-2.0",
    "Apache License 2.0": "Apache-2.0",
    "Apache Software License": "Apache-2.0",
    "Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0",
    "Python Software Foundation License": "PSF-2.0",
    "ISC License (ISCL)": "ISC",
}
CLASSIFIER_PREFIX = "License :: "


def normalize(name: str) -> str:
    name = name.strip().strip("()")
    return ALIASES.get(name, name)


def is_allowed(expression: str) -> bool:
    """SPDX の式（AND・OR と括弧）が許す一覧で満たせるか。OR はどれか 1 つ、AND は全部。"""
    expression = expression.strip()
    if not expression:
        return False
    alternatives = re.split(r"\s+OR\s+", expression.replace("(", " ").replace(")", " "))
    return any(
        all(normalize(part) in ALLOWED for part in re.split(r"\s+AND\s+", alternative.strip()))
        for alternative in alternatives
    )


def python_license(distribution: Distribution) -> str:
    """配布物のライセンス。License-Expression → 短い License → 分類の順に見る。"""
    metadata = distribution.metadata
    expression = metadata.get("License-Expression")
    if expression:
        return expression
    license_field = (metadata.get("License") or "").strip()
    if license_field and "\n" not in license_field and len(license_field) <= 40:
        return license_field
    classifiers = [
        normalize(classifier.split("::")[-1])
        for classifier in metadata.get_all("Classifier") or []
        if classifier.startswith(CLASSIFIER_PREFIX)
    ]
    return " OR ".join(classifiers)


def python_problems() -> list[str]:
    problems = []
    for distribution in distributions():
        name = distribution.metadata["Name"]
        if name.lower() in OWN_PACKAGES or name in EXCEPTIONS:
            continue
        license_expression = python_license(distribution)
        if not is_allowed(license_expression):
            problems.append(f"Python {name}: {license_expression or '（分からない）'}")
    return problems


def npm_problems(lock: dict) -> list[str]:
    problems = []
    for path, package in lock.get("packages", {}).items():
        if not path or package.get("dev") or package.get("devOptional"):
            continue
        name = path.rsplit("node_modules/", 1)[-1]
        if name in OWN_PACKAGES or name in EXCEPTIONS:
            continue
        license_expression = package.get("license") or ""
        if not is_allowed(license_expression):
            problems.append(f"npm {name}: {license_expression or '（分からない）'}")
    return problems


def main() -> int:
    lock = json.loads(PACKAGE_LOCK.read_text(encoding="utf-8"))
    problems = sorted(python_problems()) + sorted(npm_problems(lock))
    if problems:
        print("許す一覧にないライセンスの依存があります（docs/development/dependencies.md）：")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print("依存のライセンスは、どれも許す一覧に入っています")
    return 0


if __name__ == "__main__":
    sys.exit(main())
