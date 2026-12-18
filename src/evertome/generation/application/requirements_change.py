"""要件書の変更の影響を見積もり、人が「一部を直す」か「計画からやり直す」かを選ぶ。

#62（#47 の D1）。

設計書がある本で要件書の新しいバージョンを確定すると、すぐ計画に戻らず、見積もり役が
前のバージョン（設計書を作ったバージョン）と新しいバージョンを比べて影響を見積もる。
人が選ぶまで、Start は要件の変更がないときと同じフェーズを動かす（修正のフェーズなら修正を続ける）。

記録は requirements/changes/vNNN.json（NNN は新しいバージョンの番号）。この仕組みより前に
確定したバージョンには記録がないので、今までどおり計画からやり直す。
"""

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from evertome.common.files import now_iso, read_json, write_json_atomic
from evertome.generation.application.services import BookServices
from evertome.generation.domain.design import chapter_numbers
from evertome.generation.domain.models import PRODUCTION
from evertome.generation.domain.ports import DialogRequest

READ_TOOLS = ["Read", "Glob", "Grep"]
MAX_TURNS = 40
# 人が選べること。partial は設計書の一部を直し、章の書き直しを修正項目にする（partial_update.py）
DECISIONS = ("partial", "whole")


class ChangeError(ValueError):
    """人の操作（選ぶ・見積もり直す）が今は行えない。"""


class ChapterRewrite(BaseModel):
    chapter_id: str = Field(description="書き直す章の ID（設計書にある章）")
    reason: str = Field(description="なぜ書き直すか。新しい要件書のどこが効くか（1〜2 文）")


class NewChapter(BaseModel):
    title: str = Field(description="足す章の題")
    part_id: str = Field(description="入れる部の ID（設計書にある部）")
    after: str = Field(
        description="どの章のあとに置くか（章の ID）。部の先頭に置くなら空。番号は並び順で決まる"
    )
    scope: str = Field(description="この章で扱うこと（2〜3 文）")
    reason: str = Field(description="なぜ足すか（1〜2 文）")


class ImpactReport(BaseModel):
    """見積もり役が返すもの。"""

    scope: Literal["partial", "whole"] = Field(
        description=(
            "partial：今の構成を活かし、章の書き直しと章の追加で済む。"
            "whole：本の目的・読者・構成の考え方が変わり、計画からやり直すほうがよい"
        )
    )
    reason: str = Field(description="おすすめの理由。何が変わり、本のどこに効くか（2〜4 文）")
    rewrite: list[ChapterRewrite] = Field(description="書き直す章。partial のときに埋める")
    new_chapters: list[NewChapter] = Field(description="足す章。partial のときに埋める")
    other: list[str] = Field(
        description="自動ではやらないこと（章を消す、部を組み替える など）。人が見る"
    )


def changes_dir(services: BookServices) -> Path:
    return services.paths.requirements_dir / "changes"


def record_path(services: BookServices, version: int) -> Path:
    return changes_dir(services) / f"v{version:03d}.json"


def latest_version(services: BookServices) -> int:
    versions = services.intake.versions()
    return versions[-1].number if versions else 0


def designed_version(services: BookServices) -> int | None:
    """設計書を作った要件書のバージョン。設計書がなければ None。"""
    design = services.plan.latest_design()
    return None if design is None else int(design.get("requirements_version", 0))


def needs_assessment(services: BookServices) -> bool:
    """設計書があり、それより新しい要件書のバージョンがあるか。"""
    designed = designed_version(services)
    return designed is not None and latest_version(services) > designed


def latest_change(services: BookServices) -> dict[str, Any] | None:
    """いちばん新しいバージョンの変更の記録（まだ設計書に入っていない変更だけ）。"""
    if not needs_assessment(services):
        return None
    return read_json(record_path(services, latest_version(services)))


def replans(services: BookServices) -> bool:
    """要件の変更で、計画からやり直すか（next_graph が使う）。

    記録がない（この仕組みより前に確定したバージョン）か、人が計画からやり直すを選んだときだけ。
    """
    if not needs_assessment(services):
        return False
    change = latest_change(services)
    return change is None or change.get("decision") == "whole"


def version_requirements(services: BookServices, number: int) -> dict[str, Any]:
    for version in services.intake.versions():
        if version.number == number:
            return (read_json(version.path) or {}).get("requirements") or {}
    return {}


def assessment_prompt(services: BookServices, previous: int, version: int) -> str:
    design = services.plan.latest_design() or {}
    outline = design.get("outline", {})
    numbers = chapter_numbers(outline)
    old = version_requirements(services, previous)
    new = version_requirements(services, version)
    changed = sorted(key for key in {*old, *new} if old.get(key) != new.get(key))
    chapters = "\n".join(
        f"- {chapter['id']}（第 {numbers[chapter['id']]} 章、部 {part['id']}）"
        f"{chapter['title']}：{chapter.get('scope', '')}"
        for part in outline.get("parts", [])
        for chapter in part.get("chapters", [])
    )
    return "\n\n".join(
        [
            f"「{outline.get('title', '')}」の要件書が、"
            f"バージョン {previous} からバージョン {version} に変わりました。"
            "本はもう書き上がっています（設計書はバージョン "
            f"{previous} で作った）。変更が本のどこに効くかを見積もってください。人は見ていません。"
            "あなたの見積もりを見て、著者が「一部を直す」か「計画からやり直す」かを選びます。",
            "## 決まり\n\n"
            "- 変わった項目ごとに、本のどの章に効くかを確かめる。要るときは原稿"
            "（`manuscript/<章>/draft.html`）と設計書（`design/`）を読む\n"
            "- 今の構成を活かして、章の書き直しと章の追加で済むなら partial。本の目的・読者・"
            "構成の考え方が変わり、多くの章の範囲が変わるなら whole\n"
            "- 書き直す章は、変更が本当に効く章だけにする"
            "（言い回しの小さな変更で章を書き直さない）\n"
            "- 足す章は、どの部のどの章のあとに置くと読む順として自然かを決める"
            "（番号は並び順で決まる）\n"
            "- 章を消す・部を組み替えるなど、書き直しと追加で表せないことは other に書く\n"
            "- ファイルは書き換えない（読むだけ）",
            f"## 変わった項目\n\n{'、'.join(changed) if changed else '（なし）'}",
            f"## バージョン {previous} の要件書（設計書を作ったバージョン）\n\n"
            + json.dumps(old, ensure_ascii=False, indent=1),
            f"## バージョン {version} の要件書（新しいバージョン）\n\n"
            + json.dumps(new, ensure_ascii=False, indent=1),
            f"## 今の構成（章の番号は並び順）\n\n{chapters}",
            "見積もりを JSON で返してください。",
        ]
    )


def simulated_report(services: BookServices) -> ImpactReport:
    """作り物の見積もり（最初の章を書き直す、一部の変更）。"""
    design = services.plan.latest_design() or {}
    first = next(iter(chapter_numbers(design.get("outline", {}))), "")
    return ImpactReport(
        scope="partial",
        reason="（作り物）変わった項目は、最初の章の範囲に効く。",
        rewrite=[ChapterRewrite(chapter_id=first, reason="（作り物）")] if first else [],
        new_chapters=[],
        other=[],
    )


def mark_assessing(services: BookServices) -> dict[str, Any]:
    """見積もりを始めたことを記録する（受け付けたときにすぐ書く。#270）。

    見積もりはワーカーが動かすので、始まるまで間がある。そのあいだに見回りが「記録がない」を
    「計画からやり直す」と読まないように、受け付けた時点で「見積もり中」を書いておく。
    """
    if not needs_assessment(services):
        raise ChangeError("設計書より新しい要件書のバージョンがありません")
    version = latest_version(services)
    record: dict[str, Any] = {
        "version": version,
        "previous": designed_version(services) or 0,
        "status": "assessing",
        "started_at": now_iso(),
        "decision": "",
    }
    write_json_atomic(record_path(services, version), record)
    return record


async def assess(services: BookServices, simulate: bool) -> dict[str, Any]:
    """いちばん新しいバージョンの影響を見積もり、記録を書く。失敗したら記録に残して例外を出す。"""
    record = mark_assessing(services)
    version, previous = record["version"], record["previous"]
    path = record_path(services, version)
    try:
        report = (
            simulated_report(services)
            if simulate
            else await run_assessor(services, previous, version)
        )
    except Exception as error:
        write_json_atomic(path, {**record, "status": "failed", "error": str(error)})
        raise
    known = set(chapter_numbers((services.plan.latest_design() or {}).get("outline", {})))
    rewrite = [entry for entry in report.rewrite if entry.chapter_id in known]  # ない章は捨てる
    record = {
        **record,
        **report.model_dump(),
        "rewrite": [entry.model_dump() for entry in rewrite],
        "status": "assessed",
        "assessed_at": now_iso(),
    }
    write_json_atomic(path, record)
    return record


async def run_assessor(services: BookServices, previous: int, version: int) -> ImpactReport:
    request = DialogRequest(
        system_prompt="あなたは技術書の要件の変更の影響を見積もる役です。読むだけで、書き換えません。",
        allowed_tools=READ_TOOLS,
        model=PRODUCTION["requirements"],
        agent_name="requirements",
        source_question="要件の変更を評価："
        + str(version_requirements(services, version).get("title", "")),
        max_turns=MAX_TURNS,
        cwd=services.paths.root,
        output_schema=ImpactReport.model_json_schema(),
    )
    log_path = changes_dir(services) / f"v{version:03d}-session.jsonl"
    outcome = await services.dialog(
        assessment_prompt(services, previous, version), request, log_path
    )
    if outcome.status != "ok" or not isinstance(outcome.structured_output, dict):
        reason = outcome.error_message or outcome.subtype or outcome.status
        if outcome.status == "unavailable":
            reason = "利用枠の上限です。少し待ってから見積もり直してください"
        raise RuntimeError(f"影響を見積もれませんでした：{reason}")
    try:
        return ImpactReport.model_validate(outcome.structured_output)
    except ValidationError as error:
        raise RuntimeError(f"見積もりの形が違います：{error}") from error


def decide(services: BookServices, decision: str) -> dict[str, Any]:
    """人の選択を記録する。"""
    if decision not in DECISIONS:
        raise ChangeError(f"選べるのは {'・'.join(DECISIONS)} です")
    change = latest_change(services)
    if change is None:
        raise ChangeError("見積もった要件の変更がありません")
    if change.get("decision") and change.get("status") != "apply_failed":
        raise ChangeError("もう選んであります")  # 一部を直すのに失敗したときだけ、選び直せる
    if change["status"] in ("assessing", "applying"):
        raise ChangeError("見積もっている途中か、直している途中です")
    if decision == "partial" and change["status"] not in ("assessed", "apply_failed"):
        raise ChangeError(
            "見積もれていないので、一部を直すは選べません。計画からやり直すを選べます"
        )
    change = {**change, "decision": decision, "decided_at": now_iso()}
    write_json_atomic(record_path(services, change["version"]), change)
    return change
