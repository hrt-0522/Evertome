"""検証器の入力、任意の辞書キーや例外文は、直し方の文と実行の属性に転記しない。

全体を一度に書く役（計画）には、落ちた出力そのものを次の試行の土台として返す。
"""

import json
from dataclasses import replace
from functools import wraps
from typing import Any

from pydantic import BaseModel, ValidationError

from evertome.common.files import read_json, write_json_atomic
from evertome.workflow import NodeContext
from evertome.workflow.model.roles import Role

FIXES = {
    "不足の記録と説明の項目・目標が不一致": "findings 各件の topic と goal を親と完全一致させる",
    "教材の種類が重複": "kinds から重複を除く",
    "選択していない図": "svg を kinds に含めるか設定を除く",
    "選択していない動く図": "stage を kinds に含めるか設定を除く",
    "つまみの値は数だけか文字だけにそろえる": "controls の values を数だけか文字だけにする",
    "つまみの値の重複か、最初の位置を直す": "values の重複を除き start を値の位置にする",
    "つまみの選択肢は 24 文字まで": "values の文字を短くする",
    "つまみの名前が重複": "controls の name を別々にする",
    "印の意味が重複": "legend の role を 1 回ずつにする",
    "つまみの組み合わせは 120 通りまで": "controls の values を減らす",
    "選択していない動画": "video を kinds に含めるか設定を除く",
    "選択していないコード": "editor を kinds に含めるか設定を除く",
    "選択していないアニメーション": "animation を kinds に含めるか設定を除く",
    "期待する出力と計算結果が不一致": "コードを再計算して expected を直す",
    "勾配降下の最終値と期待値が不一致": "更新を再計算して期待値を直す",
    "図には短い平文だけを指定": "labels・branches・description を改行のない文にし、"
    "HTML のタグと URL を除く。比較の < と > は前後に空白を入れる",
    "直列の手順は2個以上": "labels を増やすか branches を指定する",
    "分岐は異なる行き先を2個以上": "branches を重複のない 2 個以上にする",
    "整数の代入と print だけを使う": "editor の source を代入と print の行だけにする",
    "式の演算は1回まで": "editor の式を途中の変数に分ける",
    "ゼロ除算": "割る数を 0 以外にする",
    "整数は9桁以内": "editor の値を小さくする",
    "更新列または素材を一つ指定": "video の gradient か file の片方だけを指定する",
    "assets 内の WebM と書き起こしを指定": "file を assets からの .webm にし transcript を書く",
    "学習率の連携には整数コードと勾配降下の両方が必要": "editor と gradient をそろえる",
    "コードの出力と学習率が不一致": "editor の出力を学習率に対応する整数 1 つにする",
    "連携した動画の更新列とアニメーションの初期設定が不一致": "同じ更新列にそろえる",
    "values[0] は0始まりの位置": "values[0] を初期の列にある位置の整数にする",
    "条件は [追加値] または [0始まりの位置, 変更後の値]": "values をどちらかの形にする",
    "変更・追加する値を範囲": "values の値を low 以上 high 以下にする",
    "から刻み": "values の値を low から step の倍数だけ進めた値にする",
    "変更前と同じ値": "別の値にするか、追加なら [追加値] だけにする",
}
RULES = {
    "missing": "必須項目がないので追加する",
    "extra_forbidden": "定義にない項目を除く",
    "literal_error": "指定の選択肢から選ぶ",
    "string_type": "文字列で指定する",
    "string_too_short": "必要な長さの文字列を指定する",
    "list_type": "配列で指定する",
    "model_type": "構造化した項目で指定する",
    "int_parsing": "整数で指定する",
    "float_parsing": "数値で指定する",
    "too_short": "{min_length} 個以上にする",
    "too_long": "{max_length} 個以内にする",
    "string_too_long": "{max_length} 字以内にする",
    "greater_than": "{gt:g} より大きい数にする",
    "greater_than_equal": "{ge:g} 以上にする",
    "less_than": "{lt:g} より小さい数にする",
    "less_than_equal": "{le:g} 以下にする",
    "string_pattern_mismatch": "決まった書き方（使える文字と長さ）に合わせる",
}


def diagnostics(error: ValidationError, model: type[BaseModel]) -> str:
    schema = model.model_json_schema()
    fields = {
        k for obj in [schema, *schema.get("$defs", {}).values()] for k in obj.get("properties", {})
    }
    hints = []
    for e in error.errors(include_input=False, include_url=False, include_context=True):
        path = ""
        for k in e["loc"]:
            if isinstance(k, int):
                path += f"[{k}]"
            elif k in fields:
                path += ("." if path else "") + k
        reason = next((known for known in FIXES if known in e["msg"]), None)
        if reason:
            rank = 0
            fix = reason + "。" + FIXES[reason]
        else:
            rank = 2 if e["type"] in ("string_type", "model_type") else 1
            fix = RULES.get(e["type"], "型・範囲と関連項目の整合を出力仕様に合わせる")
            # 型に書いた上限の数だけを入れる。落ちた値は入れない
            fix = fix.format(**e.get("ctx", {}))
        if e["type"] == "string_type" and (".options[" in path or path.endswith(".result")):
            rank = 1
            fix = (
                "options と result は引用符付き文字列。series なら単位なしの数値を小数6桁以内にする"
            )
        hints.append((rank, path or "全体", fix))
    lines = []
    for rank, path, fix in sorted(hints, key=lambda h: h[0]):
        if rank == 2 and any(r < 2 and p.startswith(path) for r, p, _ in hints):
            continue
        line = f"{path}　{fix}"
        if line not in lines:
            lines.append(line)
        if len(lines) == 6:
            break
    return "／".join(lines)[:800]


def retry_hint(ctx: NodeContext) -> str:
    last = ctx.context.get("output_failure")
    if last and last["node"] == ctx.node_id and last["run"] == ctx.run_id:
        hint = "\n直近の出力の修正指示（添字は0始まり）\n" + last["message"]
        return hint + previous_output(ctx, last.get("rejected"))
    return ""


def keep_output(ctx: NodeContext, output: Any) -> str:
    """落ちた出力を実行のフォルダに置き、次の試行に渡す名前を返す。"""
    name = f"rejected/{ctx.node_id}.json"
    path = ctx.run_dir / name
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json_atomic(path, output)
    return name


def previous_output(ctx: NodeContext, name: str | None) -> str:
    output = read_json(ctx.run_dir / name, None) if name else None
    if output is None:
        return ""
    return (
        "\n前回のあなたの出力は次のとおり。作り直さず、指摘の所だけを直して全体を返す。"
        "指摘のない所は、内容も言葉も変えない。\n"
        + json.dumps(output, ensure_ascii=False, separators=(", ", ": "))
    )


def with_feedback(role: Role) -> Role:
    @wraps(role.prompt)
    def prompt(ctx: NodeContext) -> str:
        return role.prompt(ctx) + retry_hint(ctx)

    return replace(role, prompt=prompt)
