"""理解用の資料（docs/site/）が使う、コードから取り出したデータを書き出す。

書き出すのは、手で書くと古くなりやすいものだけ：
- フェーズのグラフ（ノード・エッジ・役）と、役のモデルと道具
- 画面の API の操作（メソッド・パス・トークンが要るか・ルーター・説明）
- モジュールの一覧（パスと、モジュールの説明の 1 行目）
- クラス図に出すクラスの形（基底・属性・公開メソッド）
- API のリファレンス：api/openapi.json と、型がまだない操作（api/spectral.json の overrides）

コードを変えたら、`uv run python scripts/build_docs_data.py` で書き出し直す。
tests/docs/test_docs_site.py が、書き出したものが今のコードと合っているかを確かめる。
"""

import argparse
import ast
import dataclasses
import importlib
import inspect
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

REPOSITORY = Path(__file__).resolve().parents[1]
PACKAGE_DIR = REPOSITORY / "src" / "textbook_creator"
OUTPUT_PATH = REPOSITORY / "docs" / "site" / "data" / "generated.js"
OPENAPI_PATH = REPOSITORY / "api" / "openapi.json"
SPECTRAL_PATH = REPOSITORY / "api" / "spectral.json"
OUTPUT_PREFIX = "window.TC_DOCS = window.TC_DOCS || {};\nwindow.TC_DOCS.generated = "

# クラス図に出すクラス（名前 → モジュール）
DIAGRAM_CLASSES = {
    "Book": "textbook_creator.domain.book",
    "Progress": "textbook_creator.domain.book",
    "ChapterProgress": "textbook_creator.domain.book",
    "BookPaths": "textbook_creator.domain.layout",
    "LedgerCandidate": "textbook_creator.domain.ledger",
    "LedgerEntry": "textbook_creator.domain.ledger",
    "RevisionItem": "textbook_creator.domain.revisions",
    "Renderer": "textbook_creator.domain.ports",
    "PlanRepository": "textbook_creator.domain.ports",
    "RoundsRepository": "textbook_creator.domain.ports",
    "ChapterRoundsRepository": "textbook_creator.domain.ports",
    "ProgressRepository": "textbook_creator.domain.ports",
    "LedgerRepository": "textbook_creator.domain.ports",
    "RevisionRepository": "textbook_creator.domain.ports",
    "FinishRepository": "textbook_creator.domain.ports",
    "ConversationRepository": "textbook_creator.domain.ports",
    "IntakeRepository": "textbook_creator.domain.ports",
    "ChatRepository": "textbook_creator.domain.ports",
    "AgentDialog": "textbook_creator.domain.ports",
    "DialogRequest": "textbook_creator.domain.ports",
    "DialogReply": "textbook_creator.domain.ports",
    "StateLock": "textbook_creator.domain.ports",
    "BookCatalog": "textbook_creator.domain.ports",
    "LoopLauncher": "textbook_creator.domain.ports",
    "BookServices": "textbook_creator.application.services",
    "Ledger": "textbook_creator.application.records",
    "Revisions": "textbook_creator.application.records",
    "Finishing": "textbook_creator.application.records",
    "Supervisor": "textbook_creator.application.supervisor",
    "BookStatus": "textbook_creator.application.supervisor",
    "IntakeTurnRunner": "textbook_creator.application.phases.requirements.turn",
    "ChatTurnRunner": "textbook_creator.application.chat.turn",
    "DomainApp": "textbook_creator.application.loops",
    "Library": "textbook_creator.adapters.storage.library",
    "ProcessLauncher": "textbook_creator.adapters.process.launcher",
    "FileStateLock": "textbook_creator.adapters.storage.lock",
    "LedgerFile": "textbook_creator.adapters.storage.ledger",
    "RevisionFile": "textbook_creator.adapters.storage.revisions",
    "FinishFile": "textbook_creator.adapters.storage.finish",
    "PlanStore": "textbook_creator.adapters.storage.plan",
    "ProgressStore": "textbook_creator.adapters.storage.progress",
    "RoundsStore": "textbook_creator.adapters.storage.progress",
    "ChapterRounds": "textbook_creator.adapters.storage.progress",
    "FinishSnapshot": "textbook_creator.adapters.storage.progress",
    "RevisionRounds": "textbook_creator.adapters.storage.progress",
    "ConversationStore": "textbook_creator.adapters.storage.conversations",
    "IntakeStore": "textbook_creator.adapters.storage.conversations",
    "ChatStore": "textbook_creator.adapters.storage.conversations",
    "ClaudeDialog": "textbook_creator.adapters.claude.dialog",
    "AgentNodeExecutor": "textbook_creator.adapters.claude.executor",
    "ToolHooks": "textbook_creator.adapters.claude.hooks",
    "BrowserRenderer": "textbook_creator.adapters.rendering.browser",
    "SimulatedRenderer": "textbook_creator.adapters.fake.rendering",
    "SimulatedSession": "textbook_creator.adapters.fake.session",
    "BookRenderer": "textbook_creator.entrypoints.bootstrap",
    "ApiContext": "textbook_creator.entrypoints.api.deps",
    "JobLane": "textbook_creator.entrypoints.api.jobs",
    "JobRunner": "textbook_creator.application.jobs",
    "RequestGuard": "textbook_creator.entrypoints.api.security",
    "Graph": "textbook_creator.workflow.model.graph",
    "Node": "textbook_creator.workflow.model.graph",
    "Edge": "textbook_creator.workflow.model.graph",
    "Registry": "textbook_creator.workflow.model.registry",
    "Role": "textbook_creator.workflow.model.roles",
    "NodeContext": "textbook_creator.workflow.model.results",
    "NodeResult": "textbook_creator.workflow.model.results",
    "Runner": "textbook_creator.workflow.runtime.runner",
    "RunStore": "textbook_creator.workflow.runtime.run_store",
    "RunRecord": "textbook_creator.workflow.runtime.run_store",
    "Checkpoint": "textbook_creator.workflow.runtime.run_store",
    "Frame": "textbook_creator.workflow.runtime.run_store",
    "RunReader": "textbook_creator.workflow.runtime.reader",
    "Tracer": "textbook_creator.workflow.tracing.tracer",
    "Span": "textbook_creator.workflow.tracing.tracer",
}


def first_line(text: str | None) -> str:
    return (text or "").strip().split("\n")[0].strip()


def display_tool(tool: str) -> str:
    """道具の名前から、置き場所で変わる部分（Python のパス）を消す。"""
    if tool.startswith("Bash(") and "-m textbook_creator chapter" in tool:
        return "Bash(textbook chapter)"
    return tool


def graph_data() -> dict[str, Any]:
    from textbook_creator.application.app import build_registry
    from textbook_creator.entrypoints.bootstrap import open_book

    with tempfile.TemporaryDirectory() as book_dir:
        registry = build_registry(open_book(Path(book_dir)))
    graphs = []
    for graph in registry.graphs.values():
        graphs.append(
            {
                "name": graph.name,
                "version": graph.version,
                "label": graph.label,
                "entry": graph.entry,
                "nodes": [
                    {
                        "id": node.id,
                        "kind": node.kind,
                        "label": node.label,
                        "role": node.role,
                        "function": node.function,
                        "subgraph": node.subgraph,
                        "outcomes": list(node.outcomes),
                    }
                    for node in graph.nodes
                ],
                "edges": [
                    {
                        "source": edge.source,
                        "on": edge.on,
                        "when": edge.when,
                        "target": edge.target,
                        "label": edge.label,
                    }
                    for edge in graph.edges
                ],
            }
        )
    roles = [
        {
            "name": role.name,
            "model": role.model,
            "tools": [display_tool(tool) for tool in role.allowed_tools],
            "structured": role.output_schema is not None,
        }
        for role in registry.roles.values()
    ]
    return {"graphs": graphs, "roles": roles}


def api_data() -> list[dict[str, Any]]:
    from fastapi.routing import APIRoute

    from textbook_creator.adapters.storage.library import Library
    from textbook_creator.entrypoints.api import routers
    from textbook_creator.entrypoints.api.app import API_PREFIX, create_app
    from textbook_creator.entrypoints.api.security import RequestGuard
    from textbook_creator.entrypoints.bootstrap import (
        make_access,
        make_backup_repositories,
        make_login,
        make_publisher,
        make_supervisor,
        open_book,
    )

    with tempfile.TemporaryDirectory() as books_dir:
        library = Library(Path(books_dir))
        app = create_app(
            library,
            make_supervisor(library),
            RequestGuard(8765),
            open_book=open_book,
            publisher=make_publisher(library.books_dir),
            agent_login=make_login(),
            backup_repositories=make_backup_repositories(),
            **make_access(library.books_dir),
        )
        schema = app.openapi()
    # ルーターのモジュールごとに、パスとメソッドから関数を引く
    # （実行を読むルーターだけは、前に足すパスがある）
    endpoints = {}
    for router_path in sorted((PACKAGE_DIR / "entrypoints" / "api" / "routers").glob("*.py")):
        if router_path.stem == "__init__":
            continue
        module = importlib.import_module(f"{routers.__name__}.{router_path.stem}")
        router = getattr(module, "router", None) or module.run_router(lambda: None)
        prefix = API_PREFIX if hasattr(module, "router") else f"{API_PREFIX}/books/{{book_id}}"
        for route in router.routes:
            if isinstance(route, APIRoute):
                for method in route.methods:
                    endpoints[(method, prefix + route.path)] = route.endpoint
    operations = []
    for path, item in schema["paths"].items():
        for method, operation in item.items():
            endpoint = endpoints.get((method.upper(), path))
            module = endpoint.__module__ if endpoint else ""
            operations.append(
                {
                    "method": method.upper(),
                    "path": path,
                    "router": module.rsplit(".", 1)[-1],
                    "function": endpoint.__name__ if endpoint else "",
                    "protected": method.upper() != "GET",
                    "summary": operation.get("summary", ""),
                    "description": first_line(inspect.getdoc(endpoint) if endpoint else ""),
                }
            )
    return sorted(operations, key=lambda operation: (operation["path"], operation["method"]))


def reference_data() -> dict[str, Any]:
    """API のリファレンスのページが描くもの。正本は api/openapi.json（textbook openapi で作る）。"""
    untyped: dict[str, list[str]] = {}
    for override in json.loads(SPECTRAL_PATH.read_text(encoding="utf-8")).get("overrides", []):
        for file in override["files"]:
            pointer = file.split("#", 1)[1].replace("%7B", "{").replace("%7D", "}")
            _, _, path, method = pointer.split("/")
            key = f"{method.upper()} {path.replace('~1', '/').replace('~0', '~')}"
            untyped.setdefault(key, []).extend(override["rules"])
    return {
        "openapi": json.loads(OPENAPI_PATH.read_text(encoding="utf-8")),
        "untyped": {key: sorted(rules) for key, rules in sorted(untyped.items())},
    }


def module_data() -> list[dict[str, str]]:
    modules = []
    for path in sorted(PACKAGE_DIR.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        modules.append(
            {
                "path": str(path.relative_to(REPOSITORY / "src")),
                "summary": first_line(ast.get_docstring(tree)),
            }
        )
    return modules


def instance_attributes(cls: type) -> list[str]:
    """クラスの外から見える、__init__ で self に置く属性（データクラスでないクラス）。"""
    init = cls.__dict__.get("__init__")
    if not inspect.isfunction(init):
        return []
    tree = ast.parse(inspect.cleandoc("\n" + inspect.getsource(init)))
    names = []
    for node in ast.walk(tree):
        targets = node.targets if isinstance(node, ast.Assign) else []
        if isinstance(node, ast.AnnAssign):
            targets = [node.target]
        for target in targets:
            if (
                isinstance(target, ast.Attribute)
                and isinstance(target.value, ast.Name)
                and target.value.id == "self"
                and not target.attr.startswith("_")
                and target.attr not in names
            ):
                names.append(target.attr)
    return names


def class_fields(cls: type) -> list[str]:
    """クラスの本体に書いた属性（名前と型の注釈を、ソースのとおりに）。

    実行時の注釈は Python のバージョンで形が変わる（3.14 は遅れて評価する）ので、ソースから読む。
    注釈がなければ、__init__ で self に置く属性。
    """
    source = inspect.cleandoc("\n" + inspect.getsource(cls))
    class_node = ast.parse(source).body[0]
    assert isinstance(class_node, ast.ClassDef)
    fields = []
    for statement in class_node.body:
        if not isinstance(statement, ast.AnnAssign) or not isinstance(statement.target, ast.Name):
            continue
        name = statement.target.id
        annotation = ast.get_source_segment(source, statement.annotation) or ""
        if name.startswith("_") or annotation.startswith(("ClassVar", "typing.ClassVar")):
            continue
        annotation = " ".join(annotation.split()).strip("\"'")  # 前方参照の引用符は外す
        fields.append(f"{name}: {annotation}")
    return fields or instance_attributes(cls)


def class_methods(cls: type) -> list[str]:
    methods = []
    for name, value in cls.__dict__.items():
        if name.startswith("_") and name not in ("__call__", "__init__"):
            continue
        function = value.fget if isinstance(value, property) else value
        if isinstance(function, (staticmethod, classmethod)):
            function = function.__func__
        if not inspect.isfunction(function):
            continue
        if name == "__init__" and not dataclasses.is_dataclass(cls):
            continue
        if name == "__init__":
            continue
        parameters = [
            parameter
            for parameter in inspect.signature(function).parameters
            if parameter not in ("self", "cls")
        ]
        suffix = "" if isinstance(value, property) else f"({', '.join(parameters)})"
        prefix = "async " if inspect.iscoroutinefunction(function) else ""
        methods.append(f"{prefix}{name}{suffix}")
    return methods


def class_summary(cls: type) -> str:
    """クラスの説明の 1 行目。データクラスが自動で付ける説明（シグネチャ）は使わない。"""
    doc = cls.__dict__.get("__doc__")
    if not doc or doc.startswith(f"{cls.__name__}("):
        return ""
    return first_line(inspect.cleandoc(doc))


def class_data() -> dict[str, dict[str, Any]]:
    classes = {}
    for name, module_name in DIAGRAM_CLASSES.items():
        cls = getattr(importlib.import_module(module_name), name)
        is_protocol = bool(getattr(cls, "_is_protocol", False))
        bases = [
            base.__name__
            for base in cls.__bases__
            if base.__name__ not in ("object", "Protocol", "BaseModel", "Generic")
        ]
        classes[name] = {
            "module": module_name,
            "kind": "protocol" if is_protocol else "class",
            "bases": bases,
            "fields": class_fields(cls),
            "methods": class_methods(cls),
            "summary": class_summary(cls),
        }
    return classes


def build() -> dict[str, Any]:
    return {
        **graph_data(),
        "api": api_data(),
        "reference": reference_data(),
        "modules": module_data(),
        "classes": class_data(),
    }


def render(data: dict[str, Any]) -> str:
    return OUTPUT_PREFIX + json.dumps(data, ensure_ascii=False, indent=1) + ";\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--check", action="store_true", help="書き出さずに、今のものと合うかだけ見る"
    )
    arguments = parser.parse_args()
    content = render(build())
    if arguments.check:
        current = OUTPUT_PATH.read_text(encoding="utf-8") if OUTPUT_PATH.exists() else ""
        if current != content:
            print(f"{OUTPUT_PATH} が今のコードと合っていません。書き出し直してください")
            return 1
        return 0
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(content, encoding="utf-8")
    print(f"書きました：{OUTPUT_PATH.relative_to(REPOSITORY)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
