"""要件の変更で「一部を直す」：設計書の該当部分と章だけを直す（#64、#47 の D2）。

人が影響の見積もり（requirements_change）を見て「一部を直す」を選んだら、次を順に行う。

1. 構成を直す（プログラム）：足す章を指定の位置に空いている ID で差し込み、番号がずれた章の
   節の ID の頭を新しい番号に振り直す（番号は並び順で決まる。#60）
2. 足す章と書き直す章だけ、計画役が節・図・コード・合格の条件を作る。設計書の検査を通す
3. 設計書の新しいバージョンを確定する
4. 進み具合：足す章は「これから」（実行のフェーズがその章だけを書く）。ほかの章は状態を残す
5. 修正項目を採用で足す（章の書き直し、番号のそろえ）。自動ではやらないことは人が見る候補

計画からやり直さないので、書き終えた章を書き直すのは、見積もりが挙げた章だけになる。
"""

import json
import re
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from evertome.common.files import write_json_atomic
from evertome.generation.application import requirements_change
from evertome.generation.application.phases.write.nodes import build_progress
from evertome.generation.application.revisions import visible_text
from evertome.generation.application.services import BookServices, settings_of
from evertome.generation.domain.design import (
    ChapterDetail,
    Outline,
    PartDetail,
    chapter_ids,
    chapter_numbers,
    check_part,
)
from evertome.generation.domain.models import resolve_models
from evertome.generation.domain.ports import DialogRequest

READ_TOOLS = ["Read", "Glob", "Grep"]
MAX_TURNS = 60
MAX_CHAPTER_NUMBER = 99  # 章の ID は ch01〜ch99


class UpdateError(RuntimeError):
    """一部を直せなかった（設計書は変えていない）。"""


class ChapterDetails(BaseModel):
    """計画役が返すもの：対象の章の細分化。"""

    chapters: list[ChapterDetail] = Field(description="渡した章すべての細分化（1 章 1 件）")


def free_chapter_id(used: set[str]) -> str:
    for number in range(1, MAX_CHAPTER_NUMBER + 1):
        chapter_id = f"ch{number:02d}"
        if chapter_id not in used:
            return chapter_id
    raise UpdateError("章の ID（ch01〜ch99）が足りません")


def insert_chapters(
    outline: dict[str, Any], new_chapters: list[dict[str, Any]]
) -> tuple[dict[str, Any], dict[str, str]]:
    """足す章を差し込んだ新しい構成と、足した章の題 → ID を返す。

    after が部の章ならそのあと、空なら部の先頭に置く。部が見つからなければ最後の部の最後。
    """
    outline = json.loads(json.dumps(outline))  # 前のバージョンを書き換えない
    parts = outline.get("parts", [])
    if not parts:
        raise UpdateError("設計書に部がありません")
    used = set(chapter_ids(outline))
    added: dict[str, str] = {}
    for chapter in new_chapters:
        chapter_id = free_chapter_id(used)
        used.add(chapter_id)
        entry = {"id": chapter_id, "title": chapter["title"], "scope": chapter.get("scope", "")}
        after = chapter.get("after", "")
        target = next((part for part in parts if part["id"] == chapter.get("part_id")), None)
        holder = next(
            (part for part in parts for item in part["chapters"] if item["id"] == after), None
        )
        if holder is not None:
            index = [item["id"] for item in holder["chapters"]].index(after)
            holder["chapters"].insert(index + 1, entry)
        elif target is not None:
            target["chapters"].insert(0, entry)
        else:
            parts[-1]["chapters"].append(entry)
        added[chapter["title"]] = chapter_id
    return outline, added


def renumber_sections(
    parts: list[dict[str, Any]], old_outline: dict[str, Any], new_outline: dict[str, Any]
) -> list[dict[str, Any]]:
    """番号がずれた章の、節の ID の頭を新しい番号にする（6.1 → 7.1）。"""
    old_numbers, new_numbers = chapter_numbers(old_outline), chapter_numbers(new_outline)
    parts = json.loads(json.dumps(parts))
    for part in parts:
        for detail in part.get("chapters", []):
            old, new = old_numbers.get(detail["chapter_id"]), new_numbers.get(detail["chapter_id"])
            if old is None or new is None or old == new:
                continue
            for section in detail.get("sections", []):
                section["id"] = re.sub(rf"^{old}\.", f"{new}.", section["id"])
    return parts


def place_details(
    parts: list[dict[str, Any]], outline: dict[str, Any], details: list[ChapterDetail]
) -> list[dict[str, Any]]:
    """細分化を部ごとに、構成の並びで入れ直す（対象の章は差し替え、足す章は加える）。"""
    current = {
        detail["chapter_id"]: detail for part in parts for detail in part.get("chapters", [])
    }
    current.update({detail.chapter_id: detail.model_dump() for detail in details})
    return [
        {
            "part_id": part["id"],
            "chapters": [current[item["id"]] for item in part["chapters"] if item["id"] in current],
        }
        for part in outline.get("parts", [])
    ]


def details_prompt(
    services: BookServices,
    outline: dict[str, Any],
    parts: list[dict[str, Any]],
    targets: dict[str, str],
) -> str:
    numbers = chapter_numbers(outline)
    current = {d["chapter_id"]: d for part in parts for d in part.get("chapters", [])}
    titles = {item["id"]: item for part in outline["parts"] for item in part["chapters"]}
    blocks = []
    for chapter_id, reason in targets.items():
        item = titles[chapter_id]
        now = current.get(chapter_id)
        blocks.append(
            f"### {chapter_id}（第 {numbers[chapter_id]} 章）{item['title']}\n\n"
            f"- 範囲：{item.get('scope', '')}\n- 作る理由：{reason}\n- 今の細分化："
            + (json.dumps(now, ensure_ascii=False) if now else "（新しい章なので、まだない）")
        )
    others = "\n".join(
        f"- {chapter_id}（第 {number} 章）{titles[chapter_id]['title']}"
        for chapter_id, number in numbers.items()
    )
    requirements = services.intake.latest() or {}
    return "\n\n".join(
        [
            "要件書が変わり、著者が「一部を直す」を選びました。下の章だけ、節・図・コード・"
            "合格の条件（細分化）を、新しい要件書に合わせて作ってください。ほかの章は変えません。"
            "人は見ていません。",
            "## 決まり\n\n"
            "- 節の ID は「章の番号.節の番号」（例：2.1）。章の番号は、章の ID ではなく下の並び順\n"
            "- 図の ID は fig-<章の ID の数字>-<番号>、コードは code-<章の ID の数字>-<番号>\n"
            "- 前後の章と内容が重ならないようにする。要るときは設計書（design/）と原稿"
            "（manuscript/<章>/draft.html）を読む\n"
            "- 合格の条件は、機械か検査役が確かめられる書き方にする\n"
            "- ファイルは書き換えない（読むだけ）",
            "## 新しい要件書\n\n" + json.dumps(requirements, ensure_ascii=False, indent=1),
            "## 本の構成（並び順の番号）\n\n" + others,
            "## 作る章\n\n" + "\n\n".join(blocks),
            "細分化を JSON で返してください（作る章すべて、1 章 1 件）。",
        ]
    )


def simulated_details(outline: dict[str, Any], targets: dict[str, str]) -> ChapterDetails:
    numbers = chapter_numbers(outline)
    return ChapterDetails(
        chapters=[
            ChapterDetail.model_validate(
                {
                    "chapter_id": chapter_id,
                    "sections": [
                        {
                            "id": f"{numbers[chapter_id]}.1",
                            "title": "本文",
                            "points": ["（作り物）"],
                        }
                    ],
                    "acceptance": ["（作り物）読める"],
                }
            )
            for chapter_id in targets
        ]
    )


async def run_planner(
    services: BookServices,
    outline: dict[str, Any],
    parts: list[dict[str, Any]],
    targets: dict[str, str],
    version: int,
) -> ChapterDetails:
    request = DialogRequest(
        system_prompt="あなたは技術書の計画役です。章の細分化を作ります。読むだけで、書き換えません。",
        allowed_tools=READ_TOOLS,
        model=resolve_models(settings_of(services))["planner"],
        agent_name="planner",
        source_question="設計の対象：" + str(targets),
        max_turns=MAX_TURNS,
        cwd=services.paths.root,
        output_schema=ChapterDetails.model_json_schema(),
    )
    log_path = requirements_change.changes_dir(services) / f"v{version:03d}-plan-session.jsonl"
    prompt = details_prompt(services, outline, parts, targets)
    outcome = await services.dialog(prompt, request, log_path)
    if outcome.status != "ok" or not isinstance(outcome.structured_output, dict):
        reason = outcome.error_message or outcome.subtype or outcome.status
        if outcome.status == "unavailable":
            reason = "利用枠の上限です。少し待ってから、もう一度「一部を直す」を押してください"
        raise UpdateError(f"計画役が細分化を返しませんでした：{reason}")
    try:
        return ChapterDetails.model_validate(outcome.structured_output)
    except ValidationError as error:
        raise UpdateError(f"細分化の形が違います：{error}") from error


def check_details(outline: dict[str, Any], parts: list[dict[str, Any]], targets: set[str]) -> None:
    """設計書の検査（check_part）。対象の章が入っている部だけを見る。"""
    model = Outline.model_validate(outline)
    problems = []
    for part in parts:
        if not targets & {detail["chapter_id"] for detail in part["chapters"]}:
            continue
        problems += check_part(model, PartDetail.model_validate(part))
    if problems:
        raise UpdateError("細分化が設計書の検査を通りません：" + "；".join(problems[:5]))


def renumber_mapping(old_outline: dict[str, Any], new_outline: dict[str, Any]) -> dict[int, int]:
    old_numbers, new_numbers = chapter_numbers(old_outline), chapter_numbers(new_outline)
    return {
        old_numbers[chapter_id]: new_numbers[chapter_id]
        for chapter_id in old_numbers
        if chapter_id in new_numbers and old_numbers[chapter_id] != new_numbers[chapter_id]
    }


def pages_to_renumber(
    services: BookServices,
    old_outline: dict[str, Any],
    new_outline: dict[str, Any],
    skip: set[str],
) -> list[str]:
    """番号がずれた章と、ずれた章を「第 N 章」「図 N-」で参照している章（書き直す章は除く）。"""
    mapping = renumber_mapping(old_outline, new_outline)
    if not mapping:
        return []
    old_numbers = chapter_numbers(old_outline)
    pattern = re.compile(
        r"(?:第\s*("
        + "|".join(map(str, mapping))
        + r")\s*章)|(?:図\s*("
        + "|".join(map(str, mapping))
        + r")-)"
    )
    pages = []
    for chapter_id in chapter_ids(new_outline):
        if chapter_id in skip or chapter_id not in old_numbers:
            continue
        draft = services.paths.draft_path(chapter_id)
        if not draft.exists():
            continue
        shifted = old_numbers[chapter_id] in mapping
        if shifted or pattern.search(visible_text(draft.read_text(encoding="utf-8"))):
            pages.append(chapter_id)
    return pages


async def update(services: BookServices, simulate: bool) -> dict[str, Any]:
    """一部を直す。失敗したら変更の記録に理由を残し、UpdateError を出す（設計書は変えない）。"""
    change = requirements_change.latest_change(services)
    if change is None or change.get("decision") != "partial":
        raise UpdateError("一部を直すと選んだ要件の変更がありません")
    version = int(change["version"])
    path = requirements_change.record_path(services, version)
    write_json_atomic(path, {**change, "status": "applying", "error": ""})
    try:
        summary = await apply_change(services, change, simulate)
    except Exception as error:
        write_json_atomic(path, {**change, "status": "apply_failed", "error": str(error)})
        if isinstance(error, UpdateError):
            raise
        raise UpdateError(str(error)) from error
    write_json_atomic(
        path,
        {
            **change,
            "status": "applied",
            "design_version": summary["design_version"],
            "applied_at": requirements_change.now_iso(),
            "summary": summary,
        },
    )
    return summary


async def apply_change(
    services: BookServices, change: dict[str, Any], simulate: bool
) -> dict[str, Any]:
    design = services.plan.latest_design()
    if design is None:
        raise UpdateError("設計書がありません")
    version = int(change["version"])
    old_outline = design["outline"]
    outline, added = insert_chapters(old_outline, change.get("new_chapters") or [])
    parts = renumber_sections(design.get("parts", []), old_outline, outline)

    rewrite = {
        entry["chapter_id"]: entry["reason"]
        for entry in change.get("rewrite") or []
        if entry["chapter_id"] in chapter_numbers(outline)
    }
    reasons = {chapter["title"]: chapter.get("reason", "") for chapter in change["new_chapters"]}
    targets = {**rewrite, **{chapter_id: reasons[title] for title, chapter_id in added.items()}}
    if targets:
        details = (
            simulated_details(outline, targets)
            if simulate
            else await run_planner(services, outline, parts, targets, version)
        )
        missing = set(targets) - {detail.chapter_id for detail in details.chapters}
        if missing:
            raise UpdateError(f"計画役が細分化を返さなかった章：{'、'.join(sorted(missing))}")
        parts = place_details(
            parts, outline, [d for d in details.chapters if d.chapter_id in targets]
        )
        check_details(outline, parts, set(targets))

    renumber = pages_to_renumber(services, old_outline, outline, skip=set(rewrite))
    new_design = services.plan.save_design(version, outline, parts)
    version_name = f"v{new_design['version']:03d}"
    with services.lock.hold():
        old_progress = services.progress.progress()
        progress = build_progress(new_design, version_name, None)
        if old_progress:  # 付録は章の書き直しと関わらない
            progress.appendices = old_progress.appendices
        previous = (
            {chapter.id: chapter for chapter in old_progress.chapters} if old_progress else {}
        )
        for chapter in progress.chapters:
            kept = previous.get(chapter.id)
            if kept is not None:  # 書き終えた章は、設計書の印だけ新しくして状態を残す
                chapter.status, chapter.attempts = kept.status, kept.attempts
                chapter.note, chapter.waiting_for = kept.note, kept.waiting_for
        services.progress.save_progress(progress)

    store = services.revisions
    items = []
    for chapter_id, reason in rewrite.items():
        items.append(
            store.add(
                "human",
                [chapter_id],
                f"要件書のバージョン {version} に合わせて書き直す：{reason}",
                kind="rewrite",
            ).id
        )
    mapping = renumber_mapping(old_outline, outline)
    pairs = "、".join(f"第 {old} 章 → 第 {new} 章" for old, new in sorted(mapping.items()))
    for chapter_id in renumber:
        items.append(
            store.add(
                "human",
                [chapter_id],
                f"要件書のバージョン {version} で章を差し込み、章の番号が変わった（{pairs}）",
                request=(
                    "見出しの番号・図と表の番号・本文中の章や節の参照を、新しい番号にそろえる"
                    f"（{pairs}）。中身は変えない"
                ),
            ).id
        )
    for text in change.get("other") or []:
        item = store.add(
            "human",
            ["index"],
            f"要件書のバージョン {version} の変更で、自動ではやらないこと：{text}",
        )
        store.set_status(item.id, "candidate", "要件の変更の見積もりから（あなたが決める）")
        items.append(item.id)
    return {
        "design_version": new_design["version"],
        "added_chapters": list(added.values()),
        "rewrite": list(rewrite),
        "renumber": renumber,
        "items": items,
    }
