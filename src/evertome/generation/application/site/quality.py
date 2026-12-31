"""教材の観測、査読、再構築の対応を保つ。旧設計には証跡を要求しない。"""

import hashlib
import json
import re
import shutil
from pathlib import Path
from typing import Any

from evertome.common.files import read_json, write_json_atomic
from evertome.generation.application.site import stages
from evertome.generation.domain.evidence import fingerprint
from evertome.generation.domain.layout import COVER_ID, BookPaths
from evertome.generation.domain.ports import Renderer
from evertome.generation.domain.series import displayed, normalized

Data = dict[str, Any]


def cases(detail: Data, *, paper: bool = False) -> list[Data]:
    if not detail.get("quality_version"):
        return []
    return [
        dict(
            id="learn-" + section["id"].replace(".", "-") + f"-{i}",
            practice=p,
            fallback=point["fallback"],
            svg=point.get("svg"),
            figure_suffix=f"{section['id']}-{i}",
        )
        for section in detail["sections"]
        for i, point in enumerate(section["points"], 1)
        if isinstance(point, dict)
        and (p := point.get("practice"))
        and (paper or p["mode"] != "paper")
    ]


def blocked(context: Data) -> bool:
    if any(e["owner"] != "writer" for e in context.get("review_issues", [])):
        return True
    return any(
        problem.startswith(("【査読】", "【設計】", "【組立】", "教材 計画の未解決 "))
        or bool(re.search(r"教材 ch[0-9]+ (?:learn-[0-9-]+ )?【(?:設計|組立)】", problem))
        for problem in context.get("gate_problems", [])
    )


def held_chapters(design: Data, issue: Data) -> set[str]:
    """指摘が名指しする章。章がなければ担当の部、部もなければ本全体。"""
    parts = {
        part.get("part_id"): {c["chapter_id"] for c in part["chapters"]}
        for part in design.get("parts", [])
    }
    everything = set().union(*parts.values())
    named = set(re.findall(r"ch[0-9]{2}", str(issue.get("location", "")))) & everything
    return named or parts.get(issue.get("target")) or everything


def gaps(design: Data, chapter: str | None = None) -> list[str]:
    """設計に残った未解決。chapter を渡すと、その章の執筆を止めるものだけ。表紙は本全体を見る。"""
    if not any(
        c.get("quality_version") for part in design.get("parts", []) for c in part["chapters"]
    ):
        return []
    return [
        "教材 計画の未解決 "
        + str(issue.get("target", ""))
        + " "
        + (
            "旧査読の根拠は未確認。現行版を再査読"
            if issue.get("status") == "unchecked"
            else issue["problem"]
        )
        for issue in design.get("unresolved", [])
        if (chapter in (None, COVER_ID) or chapter in held_chapters(design, issue))
        and (
            "【設計】" in issue["problem"]
            or "【組立】" in issue["problem"]
            or "要件未達" in issue["problem"]
            or "未対応の操作" in issue["problem"]
            or "数列" in issue["problem"]
        )
    ]


def stamp(paths: BookPaths, chapter: str, detail: Data) -> Data:
    return dict(
        design=fingerprint(detail),
        draft=hashlib.sha256(paths.draft_path(chapter).read_bytes()).hexdigest(),
    )


def measure(
    paths: BookPaths,
    chapter: str,
    detail: Data,
    renderer: Renderer,
    *,
    release: bool = False,
    save: bool = False,
) -> list[str]:
    tests = cases(detail, paper=True)
    if not tests:
        return []
    errors = []
    if not paths.draft_path(chapter).is_file() or not paths.page_path(chapter).is_file():
        return [f"教材 {chapter} 原稿かページがなく未実測"]
    report = renderer.probe_learning(paths, chapter, tests)
    # 紙上問題だけのシミュレーションは実測・承認の証跡を作らない。
    if report.get("engine") == "substitute" and not cases(detail):
        return []
    errors.extend(report.get("errors", []))
    for case in tests:
        key = case["id"]
        steps = report.get("observations", {}).get(key, [])
        required = {"wrong", "retry", "transfer", "static"}
        if case["practice"]["mode"] == "paper":
            required = {"static", "paper"}
        if case["practice"]["mode"] == "series":
            required.update(["initial", "move", "drag", "add", "remove", "reset", "static"])
        if report.get("engine") != "chromium" or not required.issubset(x["action"] for x in steps):
            errors.append(f"{key} 操作の実測不足")
    # v1 で承認済みの操作結果の指紋に後から紙上問題を混ぜない。
    if detail.get("quality_version") == 1:
        for case in tests:
            if case["practice"]["mode"] == "paper":
                report.get("observations", {}).pop(case["id"], None)
    report.update(stamp(paths, chapter, detail))
    report.update(
        page=hashlib.sha256(paths.page_path(chapter).read_bytes()).hexdigest(), errors=errors
    )
    if release:
        errors += approval_errors(paths, chapter, detail, report)
    elif save:
        write_json_atomic(paths.write_dir / "measurements" / f"{chapter}.json", report)
    return [f"教材 {chapter} {e}" for e in errors]


def stage_pictures(paths: BookPaths, chapter: str) -> Path:
    """検査役が見る、動く図のコマの画像の置き場（読者には配らない）。"""
    return paths.write_dir / "stages" / chapter


def measure_stages(
    paths: BookPaths, chapter: str, detail: Data, renderer: Renderer, *, save: bool = False
) -> list[str]:
    """動く図を狭い画面と広い画面で最後まで動かし、設計から作り直したコマと照らす。"""
    pictures = stage_pictures(paths, chapter) if save else None
    if pictures:
        shutil.rmtree(pictures, ignore_errors=True)
    tests = stages.cases(detail)
    if not tests or not paths.page_path(chapter).is_file():
        return []
    problems = renderer.probe_stages(paths, chapter, tests, pictures)
    return [f"教材 {chapter} {problem}" for problem in problems]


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
    if "review_hashes" in accepted:
        receipt = read_json(files / "quality.json", {})
        if receipt.get("records", {}).get(chapter) != accepted or receipt.get("problems"):
            return ["合格した周の実測・査読の記録が一致しない"]
        measured = receipt.get("measurements", {}).get(chapter, {})
        if (
            measured.get("engine") != "chromium"
            or measured.get("errors") != []
            or any(measured.get(k) != accepted[k] for k in ("draft", "design"))
            or fingerprint(measured.get("observations")) != accepted.get("observed")
        ):
            return ["合格した周の操作実測が不足または変更された"]
        if accepted["review_hashes"] != dict(
            content=fingerprint(reviews[0]), citations=fingerprint(reviews[1])
        ):
            return ["査読の指紋が不一致"]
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


def measured_cases(design: Data, reports: Data) -> dict[str, list[Data]]:
    return {
        ch["chapter_id"]: cases(ch)
        for part in design["parts"]
        for ch in part["chapters"]
        if ch["chapter_id"] in reports
    }


def targets(tests: list[Data]) -> str:
    return "\n".join(
        case["id"]
        + " actual: "
        + "、".join(
            f"問{i}={key}" for i, key in enumerate(case["practice"]["series"]["targets"], 1)
        )
        for case in tests
        if case["practice"]["mode"] == "series"
    )


def checks_to_return(chapters: dict[str, list[Data]]) -> str:
    """learning_checks に返す教材の一覧。直しに関係のない教材も省かせない（#773）。"""
    lines = [
        f'- chapter="{chapter}" id="{case["id"]}" anchor="{case["practice"]["anchor"]}"'
        for chapter, tests in chapters.items()
        for case in tests
    ]
    return (
        f"learning_checks に返す教材は、次の全部で {len(lines)} 件。再検査でも、直しに関係のない"
        "教材や前に合格した教材を省かない。1 件でも抜けると、この検査ははじめからやり直しになる。\n"
        + "\n".join(lines)
    )


def instructions(reports: Data, design: Data) -> str:
    if not reports:
        return ""
    chapters = measured_cases(design, reports)
    order = "\n".join(targets(tests) for tests in chapters.values())
    return f"""
## 操作実測と査読
各教材の実測を独立に検算し、直前の本文との対応、単位と誤解を点検。
{checks_to_return(chapters)}
1 件ごとに、一覧の chapter・id・anchor をそのまま写し、
誤答の原因 diagnosis、別条件に応用できる理由 transfer、
series は各試行を初期列から独立に計算し、最後に小数第7位を四捨五入。
各問の targets の指標のみ順に actual（引用符なしの数値2個。他は空）を返す。
両方の指標を各問に並べない。差分がなくても対象章全体を再検査する。
{order}
操作不能・未達・不足と、合格に必要なのに確かめられなかったことは errors に残す。
limitations は合否に使わない記録で、見ていない範囲や検査の限界だけを書く（なければ空文字）。
""" + json.dumps(reports, ensure_ascii=False)


def review_errors(chapter: str, tests: list[Data], content: Data, citations: Data) -> list[str]:
    errors = []
    for review in [content, citations]:
        # limitations は検査の限界の記録。合格に必要な未確認は errors に入る（ADR 0125）
        if not review.get("passed") or not review.get("scope", "").strip():
            errors.append("査読に誤りがあるか、検査した範囲の記録がない")
    return errors + learning_errors(chapter, tests, content)


def learning_errors(chapter: str, tests: list[Data], content: Data) -> list[str]:
    errors = []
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
            abs(v) > 1e8 or displayed(v) != displayed(float(t["result"]))
            for v, t in zip(actual, p["trials"], strict=True)
        ):
            errors.append(
                f"{key} の査読値と結果が不一致。各試行を初期列から再計算し"
                " targets 順に小数6桁で actual に記入。" + targets([case])
            )
    return errors


CITATION_SCOPE = (
    "差分がなくても章全体の根拠を再確認。合格に必要な未確認は errors に入れ、"
    "合否に関わらない検査の限界だけを limitations に残す。"
)


def evidence_hint(design: Data, reports: Data, name: str, review: Data) -> str:
    """査読の記録に足りないもの。limitations は記録で、あっても聞き直さない（ADR 0125）。"""
    if not reports or not review["passed"]:
        return ""
    if not review["scope"].strip():
        return CITATION_SCOPE
    if name == "citations":
        return ""
    return "；".join(
        error
        for chapter, tests in measured_cases(design, reports).items()
        for error in learning_errors(chapter, tests, review)
    )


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
                review_hashes=dict(content=fingerprint(content), citations=fingerprint(citations)),
            )
    for chapter, item in records.items():
        item["passed"] = not problems
        write_json_atomic(paths.write_dir / "accepted" / f"{chapter}.json", item)
    return dict(records=records, measurements=reports, problems=problems)
