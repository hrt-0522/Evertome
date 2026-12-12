"""本をまたいだ状態（#379、ADR 0059）：本ごとに、今どこで何を待っているか。

「あなたの番」（人の答えを待っているもの。ui.md 5 節）の決め方はここだけにする。本の概要（ハブ）・
状態の画面・ほかの入口（CLI・MCP・スマホ）は、どれも API の答えを読む。
入力は本のまとめ（books.book_summary＋ループの状態）、要件定義の状態、動いている実行の様子。読むだけ。
控えと公開（#101、ADR 0062）は、本の記録の控えの状態と配布の記録から、パイプラインのどこまで
進んだかを並べる。
"""

from collections.abc import Callable
from typing import Any, Literal

from textbook_creator.application.requirements_change import latest_change
from textbook_creator.application.services import BookServices
from textbook_creator.delivery.domain.deployments import Deployment, current_deployment
from textbook_creator.delivery.domain.publishing import TARGET_LABELS, PublishTarget
from textbook_creator.domain.versioning import BackupStatus

YourTurnId = Literal["questions", "requirements", "change", "revisions", "assets"]
WaitKind = Literal["quota", "person", "assets"]

WAIT_LABELS: dict[str, str] = {
    "quota": "利用枠の戻り待ち",
    "person": "あなたの番",
    "assets": "素材待ち",
}
BackupState = Literal["none", "ok", "behind", "error"]
BACKUP_LABELS: dict[str, str] = {
    "none": "未設定",
    "ok": "済み",
    "behind": "送っていない記録あり",
    "error": "送れなかった",
}
# 実行が戻る時刻を待っているとき（利用枠の上限、人の対応が要る上限）
WAITING_RUN = frozenset({"waiting", "paused"})


def intake_facts(services: BookServices) -> dict[str, Any]:
    """あなたの番に要る要件定義の事実（質問・確定したバージョン・変更）。読むだけで、何も書かない。"""
    return {
        "pending_questions": services.intake.pending_questions(),
        "versions": [version.number for version in services.intake.versions()],
        "change": latest_change(services),
    }


def turn(item_id: YourTurnId, title: str, count: int | None) -> dict[str, Any]:
    return {"id": item_id, "title": title, "count": count}


def change_needs_you(change: dict[str, Any] | None) -> bool:
    """要件の変更の進め方を、まだ選んでいないか、当てるのに失敗した。"""
    if not change or change.get("status") in ("assessing", "applying"):
        return False
    if change.get("decision") == "whole":
        return False
    return change.get("decision") == "" or change.get("status") == "apply_failed"


def your_turn(summary: dict[str, Any], intake: dict[str, Any] | None) -> list[dict[str, Any]]:
    """あなたの番。ループを止めているものから順に並べる。

    仕上げには決めることがなく、要確認の章は修正のフェーズで修正項目になるので、ここには出さない。
    エージェントのログインは本ごとでないので、入口が別に足す。
    """
    items: list[dict[str, Any]] = []
    if intake is not None:
        questions = len(intake.get("pending_questions") or [])
        if questions:
            items.append(turn("questions", "要件定義の質問に答える", questions))
        elif not intake.get("versions"):
            items.append(turn("requirements", "要件定義を進めて要件書を作る", None))
        if change_needs_you(intake.get("change")):
            items.append(turn("change", "要件の変更の進め方を選ぶ", None))
    yours = (summary.get("revisions") or {}).get("yours") or 0
    if yours:
        items.append(turn("revisions", "修正項目を判断する", yours))
    unplaced = sum(1 for asset in summary.get("assets") or [] if not asset.get("placed"))
    if unplaced:
        items.append(turn("assets", "素材を置く", unplaced))
    return items


def current_place(detail: dict[str, Any] | None) -> dict[str, Any] | None:
    """動いている実行の今のノード：グラフ・ノード・その名前・役・章。ノードの切れ目では None。"""
    checkpoint = (detail or {}).get("checkpoint") or {}
    current = checkpoint.get("current")
    if not current:
        return None
    graphs = ((detail or {}).get("graph") or {}).get("graphs") or {}
    nodes = (graphs.get(current["graph"]) or {}).get("nodes") or []
    node = next((item for item in nodes if item.get("id") == current["node"]), {})
    chapter_id = None
    for frame in checkpoint.get("frames") or []:
        value = (frame.get("context") or {}).get("chapter_id")
        if isinstance(value, str):
            chapter_id = value
    return {
        "graph": current["graph"],
        "node": current["node"],
        "label": node.get("label") or current["node"],
        "role": node.get("role"),
        "chapter_id": chapter_id,
    }


def wait(kind: WaitKind, until: str | None = None, reason: str | None = None) -> dict[str, Any]:
    return {"kind": kind, "label": WAIT_LABELS[kind], "until": until, "reason": reason}


def waits(summary: dict[str, Any], turn_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """待っているもの：利用枠（戻る時刻）・あなたの番・素材。素材を置くのは素材待ちに数える。"""
    found: list[dict[str, Any]] = []
    latest = (summary.get("status") or {}).get("latest_run") or {}
    if latest.get("status") in WAITING_RUN and latest.get("wait_until"):
        found.append(wait("quota", latest["wait_until"], latest.get("wait_reason")))
    if any(item["id"] != "assets" for item in turn_items):
        found.append(wait("person"))
    waiting_chapters = (summary.get("writing") or {}).get("waiting") or 0
    if waiting_chapters or any(item["id"] == "assets" for item in turn_items):
        found.append(wait("assets"))
    return found


def book_status(
    summary: dict[str, Any], intake: dict[str, Any] | None, detail: dict[str, Any] | None
) -> dict[str, Any]:
    """本 1 冊の行。detail は動いている実行の様子（なければ None）。"""
    loop = summary.get("status") or {}
    turn_items = your_turn(summary, intake)
    latest = loop.get("latest_run")
    return {
        "book_id": summary["book"]["id"],
        "title": summary["book"]["name"],
        "phase": loop.get("graph"),
        "phase_label": loop.get("graph_label"),
        "desired": loop.get("desired"),
        "alive": bool(loop.get("alive")),
        "latest_run": latest,
        "place": current_place(detail) if loop.get("alive") else None,
        "waits": waits(summary, turn_items),
        "set_aside": ((summary.get("writing") or {}).get("counts") or {}).get("needs_human", 0),
        "your_turn": turn_items,
        "error": summary.get("error"),
    }


def board(rows: list[dict[str, Any]], wait: WaitKind | None) -> dict[str, Any]:
    """状態の一覧。あなたの番の数は、絞り込みにかかわらず全部の本で数える（全体の案内に出す）。"""
    shown = [
        row for row in rows if wait is None or any(item["kind"] == wait for item in row["waits"])
    ]
    return {"items": shown, "your_turn": sum(len(row["your_turn"]) for row in rows)}


# ---- 控えと公開（#101） ----


def backup_state(backup: BackupStatus) -> BackupState:
    if not backup.remote_url:
        return "none"
    if backup.last_error:
        return "error"
    return "behind" if backup.unpushed else "ok"


def backup_facts(backup: BackupStatus) -> dict[str, Any]:
    """控えの状態の行（未設定・済み・送っていない記録あり・送れなかった）。"""
    state = backup_state(backup)
    return {
        "state": state,
        "label": BACKUP_LABELS[state],
        "last_push_at": backup.last_push_at,
        "unpushed": backup.unpushed,
        "error": backup.last_error,
    }


def publish_facts(
    history: list[Deployment], slug: str, records_since: Callable[[str], int | None]
) -> list[dict[str, Any]]:
    """公開の先ごとに、今出ている本のバージョンと、そのあとに直した記録の数。

    history は配布の記録（古い順、全部の本）。slug が空なら出していない。
    records_since は本のバージョンより新しい記録の数（記録にない版なら None）。
    """
    facts = []
    for target in PublishTarget:
        current = current_deployment(history, target, slug) if slug else None
        facts.append(
            {
                "target": target.value,
                "label": TARGET_LABELS[target],
                "deployed_at": current.finished_at if current else None,
                "book_version": current.book_version if current else None,
                "changes_since": records_since(current.book_version) if current else None,
            }
        )
    return facts


def pipeline_facts(services: BookServices, history: list[Deployment], slug: str) -> dict[str, Any]:
    """本 1 冊の控えと公開（状態の行に足す）。git は数えるだけで、差分は計算しない。"""
    versioning = services.versioning
    return {
        "publish_slug": slug or None,
        "backup": backup_facts(versioning.backup_status()),
        "publish": publish_facts(history, slug, versioning.records_since),
    }
