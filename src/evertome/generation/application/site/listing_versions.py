"""要件書にある Python のバージョンで掲載コードを動かし、結果を検査役に渡す（ADR 0131）。

読者の画面と同じ環境での検査は listings.verify が受け持つ。ここでは、この計算機に入っている
Python で同じコードを動かす。記録は道具だけが書き、エージェントは読むだけにする。
"""

import hashlib
import re
from pathlib import Path
from typing import Any, Protocol

from evertome.common.files import now_iso, read_json, write_json_atomic
from evertome.generation.application.site import lab_policy
from evertome.generation.domain.design import Listing
from evertome.generation.domain.layout import BookPaths

VERSION = re.compile(r"(?<![\w.])3\.\d{1,2}(?:\.\d{1,2})?(?![\w.])")
# 「3.13 以降の書き方は使わない」のような、動かす相手ではないバージョンを書いた所
CLAUSE = re.compile(r"[。、，,；;（）()\n]")
UNUSED = re.compile(r"使わない|扱わない|使えない|対象外|除く|除き|非対応")
POLICY = Path(lab_policy.__file__)


class VersionRunner(Protocol):
    def run_versions(
        self, versions: list[str], policy: str, examples: list[dict[str, Any]]
    ) -> list[dict[str, Any]]: ...


def wanted(requirements: dict[str, Any]) -> list[str]:
    """要件書の「扱う製品・バージョン」にある Python のバージョン（書いてある順、重なりなし）。"""
    found = [
        version
        for platform in requirements.get("platforms") or []
        if "python" in str(platform).lower()
        for clause in CLAUSE.split(str(platform))
        if not UNUSED.search(clause)
        for version in VERSION.findall(clause)
    ]
    # 3.15 と 3.15.3 は同じ Python なので、細かく書いたほうだけを動かす
    return [
        version
        for version in dict.fromkeys(found)
        if not any(other.startswith(version + ".") for other in found)
    ]


def record_path(paths: BookPaths, chapter: str) -> Path:
    return paths.write_dir / "listing_runs" / f"{chapter}.json"


def stamp(paths: BookPaths, chapter: str, file: str) -> str:
    path = paths.code_dir / chapter / file
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""


def runnable(paths: BookPaths, chapter: str, specs: list[Listing]) -> tuple[list[dict], list[str]]:
    """そのまま動かせる例と、NumPy などが要るので動かさない例の名前。"""
    examples, skipped = [], []
    for spec in specs:
        source = (paths.code_dir / chapter / spec.file).read_text(encoding="utf-8")
        _, packages, _ = lab_policy.inspect_source(source)
        if packages:
            skipped.append(spec.file)
        else:
            examples.append(dict(file=spec.file, source=source, mock=spec.mock))
    return examples, skipped


def verify(
    paths: BookPaths,
    chapter: str,
    detail: dict[str, Any],
    requirements: dict[str, Any],
    runner: VersionRunner,
    *,
    save: bool = False,
) -> list[str]:
    """掲載コードを要件書のバージョンごとに動かして記録し、設計の出力と違うものを返す。

    listings.expand が本文・コードファイル・構文の制限を確かめたあとに呼ぶ。記録を書く・消すのは
    正式な検査（save）だけ。章コマンドはエージェントが動かすので、write/ の中を変えない。
    """
    target = record_path(paths, chapter)
    if save:
        target.unlink(missing_ok=True)
    specs = [
        spec
        for item in detail.get("listings") or []
        if (spec := Listing.model_validate(item)).file.endswith(".py") and not spec.fallback
    ]
    versions = wanted(requirements)
    if not versions or not specs:
        return []
    examples, skipped = runnable(paths, chapter, specs)
    expected = {spec.file: spec.stdout for spec in specs}
    records = runner.run_versions(versions, POLICY.read_text(encoding="utf-8"), examples)
    problems = []
    for record in records:
        for run in record["runs"]:
            same = run["stdout"].rstrip("\n") == expected[run["file"]].rstrip("\n")
            run["ok"] = same and not run["error"]
            if not run["ok"]:
                actual = run["error"] or f"実測 {run['stdout'][:600]}"
                problems.append(
                    f"教材 {chapter} {run['file']} を Python {record['actual']} で動かすと、"
                    f"設計の出力と一致しない。{actual}"
                )
    if save and records:
        files = {file: stamp(paths, chapter, file) for file in expected}
        write_json_atomic(
            target, dict(at=now_iso(), versions=records, skipped=skipped, files=files)
        )
    return problems


def chapter_lines(paths: BookPaths, chapter: str) -> list[str]:
    record = read_json(record_path(paths, chapter), {})
    if not record:
        return []
    current = {f for f, digest in record["files"].items() if stamp(paths, chapter, f) == digest}
    lines = [f"### {chapter}（動かした時刻 {record['at']}）"]
    for version in record["versions"]:
        if not version["actual"]:
            lines.append(
                f"- Python {version['wanted']}：この計算機に入っていないので動かしていない"
            )
            continue
        runs = [run for run in version["runs"] if run["file"] in current]
        same = [run["file"] for run in runs if run["ok"]]
        lines.append(f"- Python {version['actual']}（要件書の {version['wanted']}）")
        if same:
            count = f"{len(same)} 本" + ("すべて" if len(same) == len(runs) else "")
            lines.append(f"  - {count}、期待した出力と一致（{'、'.join(same)}）")
        lines += [
            f"  - 一致しない：{run['file']}（{run['error'] or '出力が違う'}）"
            for run in runs
            if not run["ok"]
        ]
    if record["skipped"]:
        lines.append(
            f"- NumPy か Matplotlib が要るので動かしていない例：{'、'.join(record['skipped'])}"
        )
    return lines


def section(paths: BookPaths, chapters: list[str]) -> str:
    """検査役に見せる、道具が動かした記録。記録がなければ空。"""
    lines = [line for chapter in chapters for line in chapter_lines(paths, chapter)]
    if not lines:
        return ""
    return "\n".join(
        [
            "",
            "",
            "## 道具が動かした記録",
            "掲載コードの全文を、道具が次の Python で実際に動かし、"
            "標準出力を設計の期待出力と比べた。"
            "設計・台帳・修正項目・要件書が「このバージョンで動かして確かめる」と求めているときは、"
            "この記録を実行の記録として扱う。"
            "RUN_LOG.md に写しがないことや「未実行」とあることは誤りにしない。"
            "動かしていないと書いてある所まで、確かめたとはみなさない。",
            *lines,
        ]
    )
