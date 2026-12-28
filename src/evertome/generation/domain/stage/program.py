"""制限した Python を、時間切れに頼らず止まる形に書き換えて動かす。

- 構文・属性・名前を、許したものだけに絞る（import・クラス・内部名・例外処理は使えない）
- ループと呼び出しと計算を 1 つずつ数え、上限で止める。数えるので、機械の速さで結果が変わらない
- 列の長さと整数の桁を上限で止める
"""

import ast
import math
import operator
import re
import traceback
from collections import deque
from collections.abc import Callable
from typing import Any

MAX_SIZE = 5000
MAX_BITS = 256
MAX_TICKS = 2_000_000

NODES = set(
    """
Module Expr Assign AugAssign For If Break Continue While Pass Return FunctionDef Delete
Nonlocal Global arguments arg Lambda List Tuple Dict Set ListComp DictComp SetComp GeneratorExp
comprehension Starred Name Load Store Del Call keyword Attribute Subscript Slice Constant
FormattedValue JoinedStr UnaryOp USub UAdd Not Invert BinOp Add Sub Mult Div FloorDiv Mod Pow
BitAnd BitOr BitXor LShift RShift Compare Lt Gt LtE GtE Eq NotEq Is IsNot In NotIn
BoolOp And Or IfExp Assert
""".split()
)
ATTRIBUTES = set(
    """
append appendleft pop popleft popitem insert remove extend index count sort reverse copy clear
items keys values get add discard update setdefault union intersection difference
join split strip lower upper startswith endswith isdigit isalpha
""".split()
)
FORMAT = re.compile(r"(?:[<>^]?\d{1,2})?,?(?:\.\d)?[dfgbx%]?")
OPERATORS: dict[str, Callable[[Any, Any], Any]] = {
    "Add": operator.add,
    "Sub": operator.sub,
    "Mult": operator.mul,
    "Div": operator.truediv,
    "FloorDiv": operator.floordiv,
    "Mod": operator.mod,
    "Pow": operator.pow,
    "BitAnd": operator.and_,
    "BitOr": operator.or_,
    "BitXor": operator.xor,
    "LShift": operator.lshift,
    "RShift": operator.rshift,
}
CONTAINERS = (list, tuple, dict, set, deque)


class ProgramError(ValueError):
    """手順の誤り。計画役がそのまま直せる言葉で書く。"""


def inspect(source: str) -> ast.Module:
    try:
        tree = ast.parse(source, filename="stage.py")
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise ProgramError(f"手順の構文の誤り：{exc}") from exc
    for node in ast.walk(tree):
        where = f"{getattr(node, 'lineno', '?')} 行目："
        if type(node).__name__ not in NODES:
            raise ProgramError(f"{where}{type(node).__name__} は使えない（dict・list・関数で書く）")
        if isinstance(node, ast.Attribute) and (
            node.attr not in ATTRIBUTES or not isinstance(node.ctx, ast.Load)
        ):
            raise ProgramError(f"{where}.{node.attr} は使えない")
        names = [node.id] if isinstance(node, ast.Name) else []
        if isinstance(node, (ast.FunctionDef, ast.Nonlocal, ast.Global)):
            names = [node.name] if isinstance(node, ast.FunctionDef) else node.names
        if isinstance(node, ast.arg):
            names = [node.arg]
        if any(name.startswith("__") for name in names):
            raise ProgramError(f"{where}__ で始まる名前は使えない")
        if isinstance(node, ast.FunctionDef) and node.decorator_list:
            raise ProgramError(f"{where}デコレータは使えない")
        if isinstance(node, ast.keyword) and not node.arg:
            raise ProgramError(f"{where}** の展開は使えない")
        if isinstance(node, ast.Constant) and not isinstance(
            node.value, (int, float, str, bool, type(None))
        ):
            raise ProgramError(f"{where}この定数は使えない")
        if isinstance(node, ast.FormattedValue) and node.format_spec is not None:
            spec = node.format_spec
            parts = spec.values if isinstance(spec, ast.JoinedStr) else []
            if len(parts) != 1 or not (
                isinstance(parts[0], ast.Constant) and FORMAT.fullmatch(str(parts[0].value))
            ):
                raise ProgramError(f"{where}表示の書式は .2f のような短い固定の形だけ")
        if (
            isinstance(node, ast.AugAssign)
            and isinstance(node.target, ast.Subscript)
            and any(isinstance(child, ast.Call) for child in ast.walk(node.target))
        ):
            raise ProgramError(f"{where}添字の中の呼び出しは、先に変数へ入れる")
    return tree


class Guard(ast.NodeTransformer):
    """計算・呼び出し・比較・ループを、数える関数を通す形にする。"""

    @staticmethod
    def call(name: str, *args: ast.expr) -> ast.Call:
        return ast.Call(ast.Name(name, ast.Load()), list(args), [])

    def visit_BinOp(self, node: ast.BinOp) -> ast.AST:
        self.generic_visit(node)
        kind = ast.Constant(type(node.op).__name__)
        return ast.copy_location(self.call("__compute", kind, node.left, node.right), node)

    def visit_AugAssign(self, node: ast.AugAssign) -> ast.AST:
        self.generic_visit(node)
        current: ast.expr
        if isinstance(node.target, ast.Name):
            current = ast.Name(node.target.id, ast.Load())
        elif isinstance(node.target, ast.Subscript):
            current = ast.Subscript(node.target.value, node.target.slice, ast.Load())
        else:
            raise ProgramError(f"{node.lineno} 行目：この代入は使えない")
        value = self.call("__change", ast.Constant(type(node.op).__name__), current, node.value)
        return ast.copy_location(ast.Assign([node.target], value), node)

    def visit_Call(self, node: ast.Call) -> ast.AST:
        self.generic_visit(node)
        target = ast.Name("__call", ast.Load())
        return ast.copy_location(ast.Call(target, [node.func, *node.args], node.keywords), node)

    def visit_Compare(self, node: ast.Compare) -> ast.AST:
        self.generic_visit(node)
        node.left = self.call("__compared", node.left)
        node.comparators = [self.call("__compared", item) for item in node.comparators]
        return node

    def visit_FormattedValue(self, node: ast.FormattedValue) -> ast.AST:
        node.value = self.call("__shown", self.visit(node.value))
        return node

    def visit_comprehension(self, node: ast.comprehension) -> ast.AST:
        self.generic_visit(node)
        node.ifs.insert(0, self.call("__tick"))
        return node

    def counted(self, node: Any) -> ast.AST:
        self.generic_visit(node)
        node.body.insert(0, ast.copy_location(ast.Expr(self.call("__tick")), node))
        return node

    visit_For = visit_While = visit_FunctionDef = counted


class Budget:
    def __init__(self, limit: int = MAX_TICKS) -> None:
        self.left = limit

    def tick(self, cost: int = 1) -> bool:
        self.left -= cost
        if self.left < 0:
            raise ProgramError("手順が長すぎる。止まらないループか、つまみの組み合わせを減らす")
        return True


def sized(length: int) -> None:
    if length > MAX_SIZE:
        raise ProgramError(f"列の長さは {MAX_SIZE} まで")


def weight(value: Any, limit: int = MAX_SIZE) -> int:
    """入れ子を含めた要素の数。同じ列を何度も入れた大きな入れ子を、比較や表示の前に止める。"""
    total = 0
    pending = [value]
    while pending:
        item = pending.pop()
        total += 1
        if total > limit:
            raise ProgramError("入れ子の列が大きすぎる")
        if isinstance(item, dict):
            pending.extend(item.keys())
            pending.extend(item.values())
        elif isinstance(item, CONTAINERS):
            pending.extend(item)
    return total


def shown(value: Any) -> Any:
    if isinstance(value, CONTAINERS):
        weight(value, 400)
    elif not isinstance(value, (int, float, str, bool, type(None))):
        raise ProgramError("関数などは文字にできない")
    return value


def compute(kind: str, a: Any, b: Any) -> Any:
    sequences = (list, tuple, str)
    if kind == "Mod" and isinstance(a, str):
        raise ProgramError("文字の組み立ては f-string で書く")
    if kind == "Mult" and (isinstance(a, sequences) or isinstance(b, sequences)):
        items, times = (a, b) if isinstance(a, sequences) else (b, a)
        sized(len(items) * max(times, 0) if isinstance(times, int) else 0)
    if kind == "Add" and isinstance(a, sequences) and isinstance(b, sequences):
        sized(len(a) + len(b))
    if isinstance(a, int) and isinstance(b, int):
        bits = max(a.bit_length(), 1)
        if (kind == "Pow" and bits * abs(b) > MAX_BITS) or (
            kind == "LShift" and bits + abs(b) > MAX_BITS
        ):
            raise ProgramError("数が大きすぎる")
        if kind == "Mult" and bits + b.bit_length() > MAX_BITS:
            raise ProgramError("数が大きすぎる")
    return OPERATORS[kind](a, b)


def shuffled(items: Any, seed: int = 1) -> list[Any]:
    """並べ直した新しい列。どの機械でも同じ seed なら同じ並びになる。"""
    result = list(items)
    state = int(seed) * 2654435761 % 2**32 or 1
    for i in range(len(result) - 1, 0, -1):
        state = (state * 1103515245 + 12345) % 2**31
        j = (state >> 8) % (i + 1)
        result[i], result[j] = result[j], result[i]
    return result


SAFE: dict[str, Any] = {
    "abs": abs, "all": all, "any": any, "bool": bool, "dict": dict, "divmod": divmod,
    "enumerate": enumerate, "float": float, "len": len, "list": list, "max": max, "min": min,
    "reversed": reversed, "round": round, "set": set, "sorted": sorted, "sum": sum,
    "tuple": tuple, "zip": zip, "deque": deque, "ord": ord,
    "sqrt": math.sqrt, "log2": math.log2, "log": math.log, "exp": math.exp, "sin": math.sin,
    "cos": math.cos, "tan": math.tan, "floor": math.floor, "ceil": math.ceil, "pi": math.pi,
    "inf": math.inf, "shuffled": shuffled,
}  # fmt: skip


def limited_range(*args: int) -> range:
    result = range(*args)
    if len(result) > 100_000:
        raise ProgramError("range は 100,000 個まで")
    return result


def text(value: Any = "") -> str:
    return str(shown(value))


def whole(value: Any = 0) -> int:
    if isinstance(value, str) and len(value) > 40:
        raise ProgramError("数にする文字が長すぎる")
    return int(value)


def character(value: int) -> str:
    return chr(value)


SAFE.update(range=limited_range, str=text, int=whole, chr=character)


def length_of(value: Any) -> int:
    return len(value) if isinstance(value, (*CONTAINERS, str, range)) else 0


def environment(budget: Budget, given: dict[str, Any]) -> dict[str, Any]:
    def call(function: Any, *args: Any, **options: Any) -> Any:
        lengths = [length_of(value) for value in args]
        budget.tick(1 + sum(lengths) // 50)
        if function in (list, tuple, set, sorted, deque, dict):
            sized(max(lengths, default=0))
        owner = getattr(function, "__self__", None)
        if isinstance(owner, CONTAINERS):
            name = function.__name__
            sized(len(owner) + (max(lengths, default=0) if name in ("extend", "update") else 1))
        if isinstance(owner, str) and args and isinstance(args[0], CONTAINERS):
            sized(sum(len(item) + len(owner) for item in args[0] if isinstance(item, str)))
        return function(*args, **options)

    def calculated(kind: str, a: Any, b: Any) -> Any:
        budget.tick()
        return compute(kind, a, b)

    def changed(kind: str, a: Any, b: Any) -> Any:
        budget.tick()
        if kind == "Add" and isinstance(a, list):  # 元の列そのものに足す（Python の += と同じ）
            added = list(b)
            sized(len(a) + len(added))
            a.extend(added)
            return a
        if kind == "BitOr" and isinstance(a, (set, dict)):
            sized(len(a) + len(b))
            a.update(b)
            return a
        return compute(kind, a, b)

    def compared(value: Any) -> Any:
        if isinstance(value, CONTAINERS):
            budget.tick(1 + weight(value) // 50)
        return value

    return {
        **SAFE,
        **given,
        "__builtins__": {},
        "__tick": budget.tick,
        "__call": call,
        "__compute": calculated,
        "__change": changed,
        "__compared": compared,
        "__shown": shown,
    }


def execute(source: str, given: list[dict[str, Any]]) -> None:
    """同じ手順を、与えた名前の組ごとに 1 回ずつ動かす。上限は全部の回の合計で数える。"""
    tree = ast.fix_missing_locations(Guard().visit(inspect(source)))
    code = compile(tree, "stage.py", "exec")
    budget = Budget()
    for names in given:
        try:
            exec(code, environment(budget, names))
        except Exception as exc:  # 手順の中の誤りは、行番号を付けて計画役に返す
            lines = [
                f.lineno
                for f in traceback.extract_tb(exc.__traceback__)
                if f.filename == "stage.py"
            ]
            where = f"{lines[-1]} 行目：" if lines else ""
            kind = "" if isinstance(exc, ProgramError) else type(exc).__name__ + " "
            raise ProgramError(f"{where}{kind}{str(exc)[:300]}") from exc
