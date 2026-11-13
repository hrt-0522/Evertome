"""チャットのエージェントに、答えるたびに渡すもの：本の今の状態と、読むドキュメントの場所。

状態は毎ターン作り直す（説明が古くならないように）。ドキュメントは中身を渡さず場所だけを渡し、
エージェントが要るところを読む（全部を毎回入れると重いので）。
"""

from pathlib import Path
from typing import Any

from textbook_creator.adapters.storage.finish import finish_state
from textbook_creator.adapters.storage.ledger import Ledger
from textbook_creator.adapters.storage.progress import WriteStore
from textbook_creator.application.app import PHASE_LABELS, next_graph
from textbook_creator.application.revisions import revision_pages, revision_summary
from textbook_creator.common.files import read_json
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.revisions import STATUS_LABELS

REPOSITORY_ROOT = Path(__file__).resolve().parents[4]


DOCUMENTS = {
    "docs/manual.md": (
        "画面の使い方（いちばん先に読む）。フェーズ・ボタン・状態の意味、修正項目と振り分け役、"
        "台帳、よくある質問（16 節）、困ったとき（17 節）、用語（18 節）、本のフォルダ（19 節）、"
        "コマンド（20 節）"
    ),
    "README.md": "道具の全体・動く環境・コマンド",
    "docs/design.md": "設計（フェーズ・受け渡すもの・決めごと台帳・決めた理由）",
    "docs/handoff.md": "決めたことと、次の作業（まだ作っていないもの）",
}


# 画面のページ（右のチャット欄を開いているところ）
PAGE_LABELS = {
    "books": "本の一覧",
    "book": "状態と操作（本のトップ）",
    "intake": "要件定義",
    "docs": "設計書",
    "runs": "実行の一覧",
    "run": "実行の中身（概要・トレース・メトリクスなど）",
    "outputs": "成果物",
    "finish": "仕上げ",
    "revise": "修正",
}


REVISE_PAGE = "revise"


def documents_section() -> str:
    lines = [f"- {REPOSITORY_ROOT / name}：{about}" for name, about in DOCUMENTS.items()]
    return "\n".join(lines)


def book_state(paths: BookPaths) -> dict[str, Any]:
    """本の今の状態（フェーズ・進み具合・修正項目・台帳）。"""
    meta = read_json(paths.meta_path) or {}
    state: dict[str, Any] = {
        "本の名前": meta.get("name", paths.root.name),
        "作り物で動かす本": bool(meta.get("simulate", False)),
        "次の Start で動くフェーズ": PHASE_LABELS.get(next_graph(paths.root), ""),
    }
    progress = WriteStore(paths).progress()
    if progress is not None:
        counts = progress.counts()
        state["実行の進み具合"] = {
            "合格": counts.get("passed", 0),
            "これから": counts.get("todo", 0),
            "要確認": counts.get("needs_human", 0),
        }
    finish = finish_state(paths)
    if finish:
        state["仕上げ"] = {"awaiting_human": "確認待ち", "completed": "完成"}.get(
            finish.get("status", ""), finish.get("status", "")
        )
    summary = revision_summary(paths)
    if summary:
        state["修正項目"] = {
            "あなたの判断待ち": summary["yours"],
            "振り分け待ち": summary["unjudged"],
            **{STATUS_LABELS[key]: value for key, value in summary["counts"].items() if value},
        }
    if paths.ledger_path.exists():
        ledger = Ledger(paths).counts()
        state["決めごと台帳"] = {"決定": ledger["decided"], "候補": ledger["candidate"]}
    state["ループ"] = loop_state(paths)
    return state


def loop_state(paths: BookPaths) -> dict[str, Any]:
    """見回りへの指示と最後の知らせ、いちばん新しい実行（画面の上の帯と同じもの）。"""
    control = read_json(paths.control_path) or {}
    desired = {"running": "動かす", "stopped": "止める", "idle": "待機"}
    loop: dict[str, Any] = {
        "指示": desired.get(control.get("desired", ""), control.get("desired", "")),
        "最後の知らせ": control.get("message", ""),
    }
    runs = (
        sorted(
            (path for path in paths.runs_dir.glob("*/run.json")),
            key=lambda path: path.parent.name,
        )
        if paths.runs_dir.exists()
        else []
    )
    if runs:
        latest = read_json(runs[-1]) or {}
        loop["いちばん新しい実行"] = {
            key: latest.get(key)
            for key in ("run_id", "graph", "status", "outcome", "error", "wait_until")
            if latest.get(key)
        }
    return loop


def pages_section(paths: BookPaths) -> str:
    pages = revision_pages(paths)
    if not pages:
        return "（設計書がまだないので、ページはありません）"
    return "\n".join(f"- {page['id']}：{page['label']}" for page in pages)
