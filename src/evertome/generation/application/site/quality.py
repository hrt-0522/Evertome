"""教材の観測、査読、再構築の対応を保つ。旧設計には証跡を要求しない。"""

import hashlib
import json
import re
from typing import Any

from evertome.common.files import read_json, write_json_atomic
from evertome.generation.domain.evidence import fingerprint
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.ports import Renderer
from evertome.generation.domain.series import normalized

Data = dict[str, Any]


def cases(detail: Data) -> list[Data]:
    if not detail.get("quality_version"):
        return []
    return [
        dict(id="learn-" + section["id"].replace(".", "-") + f"-{i}", practice=p)
        for section in detail["sections"]
        for i, point in enumerate(section["points"], 1)
        if isinstance(point, dict) and (p := point.get("practice")) and p["mode"] != "paper"
    ]


def gaps(design: Data) -> list[str]:
    if not any(
        c.get("quality_version") for part in design.get("parts", []) for c in part["chapters"]
    ):
        return []
    return [
        "教材 計画の未解決 " + issue["problem"]
        for issue in design.get("unresolved", [])
        if "要件未達" in issue["problem"]
        or "未対応の操作" in issue["problem"]
        or "数列" in issue["problem"]
    ]


def stamp(paths: BookPaths, chapter: str, detail: Data) -> Data:
    return dict(
        design=fingerprint(detail),
        draft=hashlib.sha256(paths.draft_path(chapter).read_bytes()).hexdigest(),
    )


def measure(
    paths: BookPaths, chapter: str, detail: Data, renderer: Renderer, *, release: bool = False
) -> list[str]:
    tests = cases(detail)
    if not tests:
        return []
    errors = []
    if not paths.draft_path(chapter).is_file() or not paths.page_path(chapter).is_file():
        return [f"教材 {chapter} 原稿かページがなく未実測"]
    report = renderer.probe_learning(paths, chapter, tests)
    errors.extend(report.get("errors", []))
    for case in tests:
        key = case["id"]
        steps = report.get("observations", {}).get(key, [])
        required = {"wrong", "retry", "transfer"}
        if case["practice"]["mode"] == "series":
            required.update(["initial", "move", "drag", "add", "remove", "reset", "static"])
        if report.get("engine") != "chromium" or not required.issubset(x["action"] for x in steps):
            errors.append(f"{key} 操作の実測不足")
    report.update(stamp(paths, chapter, detail))
    report.update(
        page=hashlib.sha256(paths.page_path(chapter).read_bytes()).hexdigest(), errors=errors
    )
    if release:
        errors += approval_errors(paths, chapter, detail, report)
    else:
        write_json_atomic(paths.write_dir / "measurements" / f"{chapter}.json", report)
    return [f"教材 {chapter} {e}" for e in errors]


def approval_errors(
    paths: BookPaths, chapter: str, detail: Data, report: Data | None = None
) -> list[str]:
    if not cases(detail):
        return []
    accepted = read_json(paths.write_dir / "accepted" / f"{chapter}.json", {})
    if not accepted.get("passed") or any(
        accepted.get(k) != v for k, v in stamp(paths, chapter, detail).items()
    ):
        return ["実測と査読が未完了、または査読後に原稿・設計が変更された"]
    revision = accepted.get("revision")
    if revision and not re.fullmatch(r"r[0-9]+", revision):
        return ["査読の修正番号が不正"]
    directory = paths.revision_rounds_dir(revision) if revision else paths.rounds_dir(chapter)
    position = f"{accepted.get('attempt')}-{accepted.get('round')}"
    if not re.fullmatch(r"[0-9]+-[0-9]+", position):
        return ["査読の周の記録が不足"]
    files = directory / position
    reviews = [read_json(files / f"{key}.json", {}) for key in ("content", "citations")]
    if fingerprint(reviews) != accepted.get("reviews") or review_errors(
        chapter, cases(detail), *reviews
    ):
        return ["対応する査読記録が不足または変更された"]
    if report and fingerprint(report.get("observations")) != accepted.get("observed"):
        return ["再構築した操作結果が査読時と不一致"]
    return []


def measurements(paths: BookPaths, chapters: list[str], design: Data) -> Data:
    return {
        c["chapter_id"]: read_json(
            paths.write_dir / "measurements" / (c["chapter_id"] + ".json"), {}
        )
        for part in design.get("parts", [])
        for c in part["chapters"]
        if c["chapter_id"] in chapters and cases(c)
    }


def instructions(reports: Data) -> str:
    if not reports:
        return ""
    return """
## 操作実測と査読
各教材の実測を独立に検算し、直前の本文との対応、単位と誤解を点検。
learning_checks に章 chapter と教材 id ごとに本文の anchor、
誤答の原因 diagnosis、別条件に応用できる理由 transfer、
series では targets 順の再計算値 actual（数値2個。他は空）を返す。
操作不能・未達・不足は errors に残す。未確認事項がない場合 limitations は空文字にする。
""" + json.dumps(reports, ensure_ascii=False)


def review_errors(chapter: str, tests: list[Data], content: Data, citations: Data) -> list[str]:
    errors = []
    for review in [content, citations]:
        if (
            not review.get("passed")
            or not review.get("scope", "").strip()
            or review.get("limitations", "").strip()
        ):
            errors.append("査読に未確認の範囲または誤りがある")
    for case in tests:
        key, p = case["id"], case["practice"]
        checks = [
            c
            for c in content.get("learning_checks", [])
            if c["chapter"] == chapter and c["id"] == key
        ]
        if len(checks) != 1:
            errors.append(f"{key} の learning_checks が一意にない。実測と段落を再査読")
            continue
        check = checks[0]
        reasons = [normalized(check[k]) for k in ("diagnosis", "transfer")]
        if check["anchor"] != p["anchor"] or len(set(reasons)) < 2 or not all(reasons):
            errors.append(f"{key} の段落・誤答分析・別条件の根拠が不足")
        if p["mode"] != "series":
            continue
        actual = check["actual"]
        if len(actual) != 2 or any(
            abs(v - float(t["result"])) > 0.000001 for v, t in zip(actual, p["trials"], strict=True)
        ):
            errors.append(f"{key} の査読値と結果が不一致。実測を再計算")
    return errors


def assess(
    paths: BookPaths,
    design: Data,
    reports: Data,
    content: Data,
    citations: Data,
    problems: list[str],
    run: str,
    attempt: int,
    round_number: int,
    revision: str | None = None,
) -> Data:
    records = {}
    for part in design.get("parts", []):
        for detail in part["chapters"]:
            chapter = detail["chapter_id"]
            if chapter not in reports:
                continue
            report = reports[chapter]
            errors = review_errors(chapter, cases(detail), content, citations)
            if (
                not report
                or report.get("errors")
                or report != read_json(paths.write_dir / "measurements" / f"{chapter}.json", {})
            ):
                errors.append("実測が不完全、または査読時と異なる")
            problems.extend(f"教材 {chapter} {error}" for error in errors)
            records[chapter] = dict(
                run=run,
                attempt=attempt,
                round=round_number,
                revision=revision,
                design=report.get("design"),
                draft=report.get("draft"),
                observed=fingerprint(report.get("observations")),
                reviews=fingerprint([content, citations]),
            )
    for chapter, item in records.items():
        item["passed"] = not problems
        write_json_atomic(paths.write_dir / "accepted" / f"{chapter}.json", item)
    return dict(records=records, measurements=reports, problems=problems)
