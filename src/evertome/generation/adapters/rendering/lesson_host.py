"""掲載コード 1 つを、決めた名前だけを渡して動かす台。選んだバージョンの Python が直接動かす。

読者の画面の Worker（application/site/lab-worker.js）と同じ構文の検査と、同じ名前の制限を使う。
標準のモジュールだけを使い、evertome を import しない（ほかのバージョンの Python で動くため）。
"""

import ast
import builtins
import contextlib
import importlib
import io
import json
import platform
import resource
import sys
import traceback
import types

LIMIT = 32768
SAFE = """print abs len zip range float int str bool enumerate list tuple dict sum min max round
sorted all any set frozenset reversed isinstance divmod map filter iter next ord chr repr hash
object super pow __build_class__ Exception ValueError TypeError IndexError KeyError StopIteration
ZeroDivisionError OverflowError RecursionError RuntimeError ArithmeticError LookupError
NotImplementedError AssertionError""".split()


class Output(io.StringIO):
    def write(self, text):
        if self.tell() + len(text) > LIMIT:
            raise ValueError("出力が 32,768 文字を超えました")
        return super().write(text)


def limit():
    """ファイルには 1 バイトも書かせず、計算の時間も限る。"""
    for name, value in (("RLIMIT_FSIZE", 0), ("RLIMIT_CPU", 20), ("RLIMIT_CORE", 0)):
        with contextlib.suppress(OSError, ValueError):
            resource.setrlimit(getattr(resource, name), (value, value))


def execute(job):
    policy = {}
    exec(job["policy"], policy)  # 道具に入っている構文の検査。本のコードではない
    tree, _, _ = policy["inspect_source"](job["source"])
    allowed = {
        name: types.SimpleNamespace(
            **{key: getattr(importlib.import_module(name), key) for key in names}
        )
        for name, names in policy["EXPORTS"].items()
    }
    allowed["sys"] = types.SimpleNamespace(stderr=sys.stderr)
    order = {name: f"__module{number}" for number, name in enumerate(allowed)}

    def assign(node, target, value):
        return ast.copy_location(ast.Assign([ast.Name(target, ast.Store())], value), node)

    class Imports(ast.NodeTransformer):
        def visit_Import(self, node):
            return [
                assign(node, item.asname or item.name, ast.Name(order[item.name], ast.Load()))
                for item in node.names
            ]

        def visit_ImportFrom(self, node):
            module = order[node.module]
            return [
                assign(
                    node,
                    item.asname or item.name,
                    ast.Attribute(ast.Name(module, ast.Load()), item.name, ast.Load()),
                )
                for item in node.names
            ]

    env = {"__builtins__": {name: getattr(builtins, name) for name in SAFE}, "__name__": "lesson"}
    env.update({order[name]: module for name, module in allowed.items()})
    if job["mock"]:
        env["mock_api"] = lambda *args, **kwargs: job["mock"]
    exec(compile(ast.fix_missing_locations(Imports().visit(tree)), "lesson.py", "exec"), env)


def main():
    job = json.loads(sys.stdin.read())
    limit()
    output, failure = Output(), ""
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(Output()):
        try:
            execute(job)
        except BaseException as error:
            failure = "".join(traceback.format_exception_only(error))[-1500:]
    result = {"version": platform.python_version(), "stdout": output.getvalue(), "error": failure}
    sys.stdout.write(json.dumps(result))


if __name__ == "__main__":
    main()
