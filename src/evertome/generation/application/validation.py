"""検証器の入力、任意の辞書キーや例外文はモデルや実行記録に転記しない。"""

from dataclasses import replace
from functools import wraps

from pydantic import BaseModel, ValidationError

from evertome.workflow import NodeContext
from evertome.workflow.model.roles import Role

FIXES = {
    "不足の記録と説明の項目・目標が不一致": "findings 各件の topic と goal を親と完全一致させる",
    "教材の種類が重複": "kinds から重複を除く",
    "選択していない図": "svg を kinds に含めるか設定を除く",
    "選択していない動く図": "stage を kinds に含めるか設定を除く",
    "つまみの値は数だけか文字だけにそろえる": "controls の values を数だけか文字だけにする",
    "つまみの値の重複か、最初の位置を直す": "values の重複を除き start を値の位置にする",
    "つまみの数は小さい順に並べる": "values を小さい順に並べ start も合わせる",
    "つまみの組み合わせは 120 通りまで": "controls の values を減らす",
    "選択していない動画": "video を kinds に含めるか設定を除く",
    "選択していないコード": "editor を kinds に含めるか設定を除く",
    "選択していないアニメーション": "animation を kinds に含めるか設定を除く",
    "期待する出力と計算結果が不一致": "コードを再計算して expected を直す",
    "勾配降下の最終値と期待値が不一致": "更新を再計算して期待値を直す",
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
    "too_short": "配列に必要な項目を追加する",
    "too_long": "配列の上限に合わせる",
}


def diagnostics(error: ValidationError, model: type[BaseModel]) -> str:
    schema = model.model_json_schema()
    fields = {
        k for obj in [schema, *schema.get("$defs", {}).values()] for k in obj.get("properties", {})
    }
    hints = []
    for e in error.errors(include_input=False, include_url=False, include_context=False):
        path = ""
        for k in e["loc"]:
            if isinstance(k, int):
                path += f"[{k}]"
            elif k in fields:
                path += ("." if path else "") + k
        msg = e["msg"].removeprefix("Value error, ")
        if msg in FIXES:
            rank = 0
            fix = msg + "。" + FIXES[msg]
        else:
            rank = 2 if e["type"] in ("string_type", "model_type") else 1
            fix = RULES.get(e["type"], "型・範囲と関連項目の整合を出力仕様に合わせる")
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
        return "\n直近の出力の修正指示（添字は0始まり）\n" + last["message"]
    return ""


def with_feedback(role: Role) -> Role:
    @wraps(role.prompt)
    def prompt(ctx: NodeContext) -> str:
        return role.prompt(ctx) + retry_hint(ctx)

    return replace(role, prompt=prompt)
