"""掲載例の Python。生成時と独立 Worker で同じ構文を検査する。

属性は、決めた一覧か、その例の中で自分で定義した名前だけ。モジュールの属性は一覧だけにし、
自分で同じ名前を定義しても届かない。隔離そのものはブラウザの Worker が受け持つ。
"""

import ast
import re

MODULES = {
    "numpy", "matplotlib.pyplot", "math", "sys", "collections", "heapq", "bisect", "random",
}  # fmt: skip
# from … import で取り出せる名前。Worker はこの名前だけを渡す
EXPORTS = {
    "math": """acos asin atan atan2 ceil comb cos degrees dist e exp fabs factorial floor gcd
        hypot inf isclose isfinite isinf isnan isqrt lcm log log10 log2 nan perm pi pow prod
        radians sin sqrt tan""".split(),
    "collections": "Counter OrderedDict defaultdict deque".split(),
    "heapq": """heapify heappop heappush heappushpop heapreplace merge nlargest
        nsmallest""".split(),
    "bisect": "bisect bisect_left bisect_right insort insort_left insort_right".split(),
    "random": "Random choice choices randint random randrange sample seed shuffle uniform".split(),
}
NODES = set(
    """
Module Expr Assert Assign AugAssign AnnAssign For If Break Continue While Pass Return FunctionDef
ClassDef Import ImportFrom alias arguments arg Lambda List Tuple Dict Set ListComp DictComp SetComp
GeneratorExp comprehension Starred Name Load Store Del Delete Call keyword Attribute Subscript Slice
Constant FormattedValue JoinedStr NamedExpr UnaryOp USub UAdd Not Invert BinOp Add Sub Mult Div
FloorDiv Mod Pow MatMult BitAnd BitOr BitXor LShift RShift Compare Lt Gt LtE GtE Eq NotEq Is IsNot
In NotIn BoolOp And Or IfExp Try ExceptHandler Raise Yield YieldFrom Global Nonlocal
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
appendleft center clear count difference discard endswith extend extendleft find index insert
intersection isalnum isalpha isdigit isspace issubset issuperset items join keys ljust lower
lstrip maxlen most_common move_to_end pop popitem popleft remove replace reverse rjust rotate
rstrip setdefault sort split splitlines startswith strip symmetric_difference title union update
upper values zfill get add
""".split()
).union(*EXPORTS.values())
METHODS = set(
    """
__init__ __len__ __iter__ __next__ __repr__ __str__ __contains__ __getitem__ __setitem__
__delitem__ __eq__ __lt__ __le__ __gt__ __ge__ __hash__ __bool__ __add__ __reversed__
""".split()
)
CALLS = {
    "exec", "eval", "open", "compile", "globals", "locals", "getattr", "setattr", "input",
}  # fmt: skip
# 自分で定義しても使わせない名前。実行の枠・モジュールの内側・ファイルにつながる
INSIDE = re.compile(
    r"__.*|(?:gi|cr|ag|tb|co)_.*|f_(?:back|globals|locals|builtins|code|lineno|trace.*)|mro"
    r"|format|format_map|modules|load|loads|save|savetxt|loadtxt|memmap|fromfile|tofile|ctypes"
    r"|ctypeslib|lib|os|sys|builtins|eval|exec|savefig|show"
)


def own_names(tree):
    """この例の中で、クラスのメソッド・クラスの変数・obj.名前 = … として定義した属性。"""
    names = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ClassDef):
            for item in n.body:
                if isinstance(item, ast.FunctionDef) and item.name not in METHODS:
                    names.add(item.name)
                targets = item.targets if isinstance(item, ast.Assign) else []
                targets = [item.target] if isinstance(item, ast.AnnAssign) else targets
                names.update(t.id for t in targets if isinstance(t, ast.Name))
        if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store):
            names.add(n.attr)
    for name in names:
        if INSIDE.fullmatch(name):
            raise ValueError("定義できない属性名 " + name)
    return names


def check_names(tree):
    """内部名を、変数・引数・関数・例外の名前として使わせない。"""
    methods = {
        id(item)
        for n in ast.walk(tree)
        if isinstance(n, ast.ClassDef)
        for item in n.body
        if isinstance(item, ast.FunctionDef) and item.name in METHODS
    }
    for n in ast.walk(tree):
        names = []
        if isinstance(n, ast.Name):
            names = [n.id]
        if isinstance(n, ast.arg):
            names = [n.arg]
        if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.ExceptHandler)):
            names = [] if id(n) in methods else [n.name or ""]
        if isinstance(n, (ast.Global, ast.Nonlocal)):
            names = n.names
        if isinstance(n, ast.alias):
            names = [n.asname or ""]
        if any(name.startswith("__") for name in names):
            raise ValueError("内部名は使えません")


def check_import(node):
    if isinstance(node, ast.ImportFrom):
        allowed = EXPORTS.get(node.module or "", [])
        for item in node.names:
            if node.level or item.name not in allowed:
                raise ValueError(f"利用できない import {node.module}.{item.name}")
        return set()
    for item in node.names:
        if item.name not in MODULES:
            raise ValueError("利用できない import " + item.name)
    return {item.name.split(".")[0] for item in node.names}


def inspect_source(source):
    tree = ast.parse(source, filename="lesson.py")
    for n in ast.walk(tree):
        if type(n).__name__ not in NODES:
            raise ValueError("未対応の構文 " + type(n).__name__)
    check_names(tree)
    own = own_names(tree)
    packages = set()
    figures = []
    imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]
    for n in imports:
        packages |= check_import(n)
    modules = {
        item.asname or item.name for n in imports if isinstance(n, ast.Import) for item in n.names
    }
    bases = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in CALLS:
            raise ValueError("この環境では使えません " + n.func.id)
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.decorator_list:
            raise ValueError("デコレータは使えません")
        if isinstance(n, ast.ClassDef) and n.keywords:
            raise ValueError("クラスの追加の指定は使えません")
        if isinstance(n, ast.Name) and n.id in modules and id(n) not in bases:
            raise ValueError("モジュールは 名前.機能 の形だけで使ってください " + n.id)
        if isinstance(n, ast.Attribute):
            root = n.value
            while isinstance(root, ast.Attribute):
                root = root.value
            inside = isinstance(root, ast.Name) and root.id in modules
            known = n.attr in ATTRS or (n.attr in own and not inside)
            if not known or (inside and not isinstance(n.ctx, ast.Load)):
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
