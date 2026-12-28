"""役に共通の設定と部品：持たせる道具、試行と周の上限、執筆が動かす機械の検査のコマンド、
役の既定値、出力を型で確かめて受け取る形、設計書と台帳の取り出し、検査役が書けない場所。

計画・実行・仕上げ・修正のフェーズで同じものを使う（フェーズごとに作り直さない。#305）。
"""

import functools
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from evertome.generation.application.services import paths_of, services_of
from evertome.generation.application.validation import diagnostics, keep_output
from evertome.generation.domain.ledger import render_ledger
from evertome.generation.domain.node_notes import noted
from evertome.workflow import NodeContext, NodeResult
from evertome.workflow.model.roles import OutputHandler

ROUNDS_PER_ATTEMPT = 2  # 1 試行あたりの「書く → 検査」の周の数（教科書のループと同じ）


MAX_ATTEMPTS = 2  # 章ごとの試行の上限。超えたら要確認にして脇に置く


READ_TOOLS = ("Read", "Glob", "Grep")


WEB_TOOLS = ("WebFetch", "WebSearch")


def check_command() -> str:
    """執筆が動かす機械の検査（ループと同じ Python で動かす）。"""
    return f"{sys.executable} -m evertome chapter --book ."


def writer_tools() -> tuple[str, ...]:
    return (*READ_TOOLS, "Write", "Edit", *WEB_TOOLS, f"Bash({check_command()}:*)")


# コードの検証役（#68）：Bash は OS のサンドボックスの中だけで動かす。書けるのは作業の場所（本の
# フォルダ）だけで、守るファイルはフックと前後の比較で止める。通信はパッケージの置き場だけにし、
# 外のサービス（有料の API・クラウド）にはつながない（API キーを使わせない）
VERIFY_DOMAINS = (
    "pypi.org",
    "files.pythonhosted.org",
    "registry.npmjs.org",
)
VERIFY_SANDBOX: dict[str, Any] = {
    "enabled": True,
    "autoAllowBashIfSandboxed": True,
    "allowUnsandboxedCommands": False,  # サンドボックスの外で動かし直す逃げ道を閉じる
    "failIfUnavailable": True,  # サンドボックスが使えなければ、外で動かさずに失敗する
    "network": {"allowedDomains": list(VERIFY_DOMAINS), "allowLocalBinding": True},
}
VERIFY_ENV = {
    "PYTHONDONTWRITEBYTECODE": "1",  # code/ に __pycache__ を作らない（原稿の変更になる）
    "PIP_DISABLE_PIP_VERSION_CHECK": "1",
    "npm_config_update_notifier": "false",
    # CPU での学習など、数十分かかるコマンドを最後まで待てるようにする（Bash の上限を 2 時間。#91）
    "BASH_MAX_TIMEOUT_MS": str(2 * 60 * 60 * 1000),
}


def verifier_tools() -> tuple[str, ...]:
    return (*READ_TOOLS, "Write", "Edit", "Bash")


def screen_edits(node_context: NodeContext) -> list[Path]:
    """人が画面でいつでも書き換えるファイル（役の shared_paths。#43）。

    エージェントには書かせない（守るファイルに入れてフックで止める）が、セッションの途中に
    人が書き換えることはあるので、セッションの前後で変わっていても取り決め違反にしない。
    """
    paths = services_of(node_context).paths
    return [
        paths.meta_path,  # 「採用したら自動で直す」
        paths.revise_dir,  # 修正項目の採用・見送り・足す
        paths.ledger_path,  # 台帳の候補の承認・書き換え・却下
        paths.requirements_dir,  # 要件定義の対話・下書き
        paths.assets_dir,  # 人が置く素材
    ]


# 役の既定値。個人の設定も本のフォルダの設定も読まない（要るものはすべてプロンプトで渡す）
ROLE_DEFAULTS: dict[str, Any] = {"setting_sources": (), "max_turns": 500, "max_budget_usd": 60.0}


def invalid_output(ctx: NodeContext, error: ValidationError, model: type[BaseModel]) -> NodeResult:
    return output_problem(ctx, diagnostics(error, model))


def output_problem(ctx: NodeContext, message: str) -> NodeResult:
    return NodeResult(
        "error",
        attributes={"evertome.agent.validation": message},
        updates={"output_failure": dict(run=ctx.run_id, node=ctx.node_id, message=message)},
        **noted("output_invalid", message=message),
    )


def receives[OutputModel: BaseModel](
    model: type[OutputModel],
    keep_rejected: bool = False,
) -> Callable[[Callable[[NodeContext, OutputModel], NodeResult]], OutputHandler]:
    """役の出力を model で確かめてから handler に渡す（形が違えば invalid_output）。

    handler の名前はそのまま残す（graph.json と設計資料に出る名前）。
    keep_rejected：落ちた出力を残し、次の試行で土台にさせる。全体を一度に書く役だけに使う
    （検査役は、前の判定を写さずに見直させる）。
    """

    def decorate(handler: Callable[[NodeContext, OutputModel], NodeResult]) -> OutputHandler:
        @functools.wraps(handler)
        def handle(node_context: NodeContext, output: Any) -> NodeResult:
            try:
                parsed = model.model_validate(output)
            except ValidationError as error:
                failure = invalid_output(node_context, error, model)
                if keep_rejected:
                    failure.updates["output_failure"]["rejected"] = keep_output(
                        node_context, output
                    )
                return failure
            result = handler(node_context, parsed)
            if (
                node_context.context.get("output_failure")
                and "output_failure" not in result.updates
            ):
                result.updates["output_failure"] = None
            return result

        return handle

    return decorate


def design_of(node_context: NodeContext) -> dict[str, Any]:
    """確定した設計書に、そのバージョンの名前を付けたもの。"""
    design = services_of(node_context).plan.latest_design()
    assert design is not None, "設計書がない"
    return {**design, "version_name": node_context.context.get("design_version", "")}


def ledger_text(node_context: NodeContext) -> str:
    """決めごと台帳を、役に見せる文章にしたもの。"""
    return render_ledger(services_of(node_context).ledger.entries())


def reviewer_protected(node_context: NodeContext) -> list[Path]:
    """検査役（と振り分け役）が書いてはいけない場所：原稿・図・コード・素材と、各フェーズの記録。"""
    paths = paths_of(node_context)
    return [
        paths.manuscript_dir,
        paths.figures_dir,
        paths.code_dir,
        paths.assets_dir,
        paths.write_dir,
        paths.design_dir,
        paths.requirements_dir,
        paths.revise_dir,
    ]
