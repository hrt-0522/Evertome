"""PR が文書だけを変えたかを決め、CI の重いジョブを軽くするかを GITHUB_OUTPUT に書く（#235）。

文書だけ（docs/ の下か .md のファイルだけ）の PR では、Python のジョブは tests/docs だけを回し、
API と画面のジョブは中身を飛ばして成功で終える。ジョブそのものは動かすので、自動マージ
（scripts/automerge_queue.py）が見る「全部のジョブが通った」は今のまま満たせる。

main への push と、比べる相手が分からないときは、いつも全部を回す（取りこぼさない側に倒す）。

使い方：BASE_REF（比べる main の ref。例 origin/main）と EVENT_NAME を環境変数で渡して動かす。
`code=true|false` を GITHUB_OUTPUT に書く。
"""

import os
import subprocess
import sys

DOCS_PREFIX = "docs/"
DOCS_SUFFIX = ".md"
# 文書の形でも、CI の動き方そのものを変えるので重い検査を回すもの
ALWAYS_CODE_PREFIXES = (".github/",)


def is_docs_only(paths: list[str]) -> bool:
    """変えたファイルが全部、文書（docs/ の下か .md）か。空なら文書だけとはみなさない。"""
    if not paths:
        return False
    for path in paths:
        if path.startswith(ALWAYS_CODE_PREFIXES):
            return False
        if not (path.startswith(DOCS_PREFIX) or path.endswith(DOCS_SUFFIX)):
            return False
    return True


def changed_paths(base_ref: str) -> list[str] | None:
    """base_ref から分かれたところと HEAD の差のファイル。git が答えられなければ None。"""
    completed = subprocess.run(
        ["git", "diff", "--name-only", f"{base_ref}...HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        print(completed.stderr, file=sys.stderr)
        return None
    return [line for line in completed.stdout.splitlines() if line]


def main() -> int:
    event_name = os.environ.get("EVENT_NAME", "")
    base_ref = os.environ.get("BASE_REF", "")
    code = True
    if event_name in ("pull_request", "workflow_dispatch") and base_ref:
        paths = changed_paths(base_ref)
        code = paths is None or not is_docs_only(paths)
        if paths is not None:
            print(f"変えたファイル {len(paths)} 個。文書だけ：{not code}")
    output = os.environ.get("GITHUB_OUTPUT")
    line = f"code={'true' if code else 'false'}\n"
    if output:
        with open(output, "a", encoding="utf-8") as file:
            file.write(line)
    print(line, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
