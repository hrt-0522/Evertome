"""チャットのエージェントに、答えるたびに渡すもの：本の今の状態と、使い方（マニュアル）の場所。

状態は毎ターン作り直す（説明が古くならないように）。使い方は中身を渡さず場所だけを渡し、
エージェントが要るところを読む（全部を毎回入れると重いので）。

使い方はアプリのパッケージに同梱したもの（evertome/manual/）だけを渡す。
開発用の文書（リポジトリの docs/・README・Issue）はアプリの話ではないので読ませない（#113）。
"""

from importlib import resources
from pathlib import Path
from typing import Any, Literal

from evertome.common.files import read_json
from evertome.generation.application.app import PHASE_LABELS, starting_graph
from evertome.generation.application.revisions import revision_pages, revision_summary
from evertome.generation.application.services import BookServices, settings_of
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.revisions import STATUS_LABELS

# パッケージに同梱した使い方。リポジトリの形には頼らない
MANUAL_DIR = Path(str(resources.files("evertome") / "manual"))


# 使い方は複数のページに分けてある（#485）。いちばん先に index.md（目次）を読み、要るページへ進む
DOCUMENTS = {
    "index.md": (
        "使い方の目次（いちばん先に読む）。はじめに・しくみ・作業ごとの手順・リファレンスへのリンク"
    ),
    "faq.md": "よくある質問",
    "troubleshooting.md": "困ったとき（動かない・止まらない・失敗した）",
    "concepts/": (
        "しくみ：フェーズとループ・章の書き方と検査・修正項目と直すループ・決めごと台帳・記録と公開"
    ),
    "guides/": (
        "作業ごとの手順：画面の見方・本・要件定義・概要・設計書と章・実行とトレース・仕上げ・"
        "修正・台帳・チャット・公開・記録・採点・設定・更新"
    ),
    "reference/screens.md": "画面ごとの部品（全部のページの全部のボタンと URL）",
    "reference/values.md": "内部の値（ファイルの英語の値）と画面の言葉、帯の最後の知らせ",
    "reference/errors.md": "画面に出るエラーの意味とすること",
    "reference/book-folder.md": "本のフォルダの中身（どのファイルに何があるか）",
    "reference/commands.md": "コマンド",
    "reference/glossary.md": "用語集",
}


# 画面のページ（右のチャット欄を開いているところ。web の AppShell の Section と同じ）
ChatPage = Literal[
    "home",
    "books",
    "settings",
    "status",
    "traces",
    "trace",
    "guide",
    "platform",
    "book",
    "intake",
    "docs",
    "chapters",
    "chapter",
    "runs",
    "run",
    "outputs",
    "scores",
    "releases",
    "changes",
    "finish",
    "revise",
    "ledger",
    "links",
    "bookSettings",
]
# 鍵は ChatPage と同じ（テストが確かめる）。名前は画面の左の案内と同じ英語（#393）
PAGE_LABELS: dict[str, str] = {
    "home": "Console Home（全部の本と 4 つの基盤の今）",
    "books": "Books（本の一覧）",
    "settings": "Settings（全体の設定：エージェントのログイン・公開の設定・サーバーの状態）",
    "status": "Status（全部の本の、今のノード・待ち・あなたの番）",
    "traces": "Traces（トレースの一覧。章の 1 試行・修正項目の 1 試行ごと）",
    "trace": "Trace（トレース 1 つ。試行のスパンの木と、周ごとの関門の判定）",
    "guide": "User guide（ユーザーガイド。この使い方を画面で読むページ）",
    "platform": "基盤のトップ（Generation・Evaluation・Observability・Delivery）",
    "book": "Overview（本の概要。状態と操作）",
    "intake": "Requirements（要件定義）",
    "docs": "Design docs（設計書）",
    "chapters": "Chapters（章の一覧）",
    "chapter": "Chapters の章 1 つ（Draft・Attempts・Revisions のタブ）",
    "runs": "Runs（実行の一覧）",
    "run": "Runs の実行 1 つ（Overview・Trace・Metrics などのタブ）",
    "outputs": "Artifacts（成果物。本を読む・書き出し）",
    "scores": "Scores（採点。書き出した本の機械の採点と公開の条件。評価の基盤）",
    "releases": "Releases（公開。テスト公開・公開・戻す、バージョンの記録）",
    "changes": "Changelog（変更の記録。記録ごとに直した章と本文の差分）",
    "finish": "Polish（仕上げ）",
    "revise": "Revisions（修正）",
    "ledger": "Decisions（決めごと台帳）",
    "links": "Visited links（参照したリンク）",
    "bookSettings": "Settings（本の設定：名前・ID・コードの検証・本を消す）",
}


REVISE_PAGE = "revise"


def documents_section() -> str:
    lines = [f"- {MANUAL_DIR / name}：{about}" for name, about in DOCUMENTS.items()]
    return "\n".join(lines)


def book_state(services: BookServices) -> dict[str, Any]:
    """本の今の状態（フェーズ・進み具合・修正項目・台帳）。"""
    paths = services.paths
    meta = settings_of(services)
    state: dict[str, Any] = {
        "本の名前": meta.name or paths.root.name,
        "作り物で動かす本": meta.simulate,
        "次の Start で動くフェーズ": PHASE_LABELS.get(starting_graph(services), ""),
    }
    progress = services.progress.progress()
    if progress is not None:
        counts = progress.counts()
        state["実行の進み具合"] = {
            "合格": counts.get("passed", 0),
            "これから": counts.get("todo", 0),
            "要確認": counts.get("needs_human", 0),
        }
    finish = services.finish.state()
    if finish:
        state["仕上げ"] = {"awaiting_human": "仕上げた", "completed": "仕上げた"}.get(
            finish.get("status", ""), finish.get("status", "")
        )
    summary = revision_summary(services)
    if summary:
        state["修正項目"] = {
            "あなたの判断待ち": summary["yours"],
            "振り分け待ち": summary["unjudged"],
            **{STATUS_LABELS[key]: value for key, value in summary["counts"].items() if value},
        }
    if paths.ledger_path.exists():
        ledger = services.ledger.counts()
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


def pages_section(services: BookServices) -> str:
    pages = revision_pages(services)
    if not pages:
        return "（設計書がまだないので、ページはありません）"
    return "\n".join(f"- {page['id']}：{page['label']}" for page in pages)
