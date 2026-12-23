"""掲載例の数値計算用 Python。生成時と独立 Worker で同じ構文を検査する。"""

import ast
import re

MODULES = {"numpy", "matplotlib.pyplot", "math", "sys"}
NODES = set(
    """
Module Expr Assert Assign AugAssign For If Break Continue While Pass Return FunctionDef
Import alias arguments arg Lambda List Tuple Dict ListComp DictComp comprehension
Name Load Store Call keyword Attribute Subscript Slice Constant FormattedValue JoinedStr
UnaryOp USub UAdd Not BinOp Add Sub Mult Div FloorDiv Mod Pow MatMult Compare Lt Gt
LtE GtE Eq NotEq Is IsNot In NotIn BoolOp And Or IfExp
""".split()
)
ATTRS = set(
    """
T abs add_subplot allclose append arange argmin array asarray axhline axvline clabel contour
copy cos default_rng eps exp figure finfo float64 grid isclose legend linspace loglog logspace
max meshgrid normal pi plot plot_surface quiver random ravel round savefig scatter semilogy
set_aspect set_title set_xlabel set_xlim set_ylabel set_ylim set_zlabel show sin size sqrt
subplots tight_layout zeros_like shape sum mean min std zeros ones log log10 tan floor ceil
reshape bar hist title xlabel ylabel stderr
""".split()
)


def inspect_source(source):
    tree = ast.parse(source, filename="lesson.py")
    packages = set()
    figures = []
    for n in ast.walk(tree):
        if type(n).__name__ not in NODES:
            raise ValueError("未対応の構文 " + type(n).__name__)
        if (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id
            in {
                "exec",
                "eval",
                "open",
                "compile",
                "globals",
                "locals",
                "getattr",
                "setattr",
                "input",
            }
        ):
            raise ValueError("この環境では使えません " + n.func.id)
        if isinstance(n, ast.alias):
            if n.name not in MODULES:
                raise ValueError("利用できない import " + n.name)
            packages.add(n.name.split(".")[0])
        if isinstance(n, ast.FunctionDef) and n.decorator_list:
            raise ValueError("デコレータは使えません")
        if isinstance(n, ast.Name) and n.id.startswith("__"):
            raise ValueError("内部名は使えません")
        if isinstance(n, ast.Attribute):
            if n.attr not in ATTRS or not isinstance(n.ctx, ast.Load):
                raise ValueError("利用できない属性 " + n.attr)
            if n.attr == "savefig":
                # A save method cannot be passed as a value or redirected to a file.
                if not any(isinstance(c, ast.Call) and c.func is n for c in ast.walk(tree)):
                    raise ValueError("savefig は直接呼び出してください")
        if isinstance(n, ast.keyword) and (not n.arg or n.arg.startswith("_")):
            raise ValueError("キーワードの展開は使えません")
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            if n.func.attr == "savefig":
                name = n.args[0].value if n.args and isinstance(n.args[0], ast.Constant) else None
                if not isinstance(name, str) or not re.fullmatch(r"[\w-]+[.]png", name):
                    raise ValueError("PNG 名を指定してください")
                if len(n.args) != 1 or any(k.arg != "dpi" for k in n.keywords):
                    raise ValueError("savefig は PNG 名と dpi のみ指定できます")
                figures.append(name)
    return tree, sorted(packages & {"numpy", "matplotlib"}), figures
