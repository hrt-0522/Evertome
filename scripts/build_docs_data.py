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
PACKAGE_DIR = REPOSITORY / "src" / "evertome"
OUTPUT_PATH = REPOSITORY / "docs" / "site" / "data" / "generated.js"
OPENAPI_PATH = REPOSITORY / "api" / "openapi.json"
SPECTRAL_PATH = REPOSITORY / "api" / "spectral.json"
OUTPUT_PREFIX = "window.TC_DOCS = window.TC_DOCS || {};\nwindow.TC_DOCS.generated = "

# クラス図に出すクラス（名前 → モジュール）
DIAGRAM_CLASSES = {
    "Book": "evertome.generation.domain.book",
    "Progress": "evertome.generation.domain.book",
    "ChapterProgress": "evertome.generation.domain.book",
    "BookPaths": "evertome.generation.domain.layout",
    "LedgerCandidate": "evertome.generation.domain.ledger",
    "LedgerEntry": "evertome.generation.domain.ledger",
    "RevisionItem": "evertome.generation.domain.revisions",
    "Renderer": "evertome.generation.domain.ports",
    "PlanRepository": "evertome.generation.domain.ports",
    "RoundsRepository": "evertome.generation.domain.ports",
    "ChapterRoundsRepository": "evertome.generation.domain.ports",
    "ProgressRepository": "evertome.generation.domain.ports",
    "LedgerRepository": "evertome.generation.domain.ports",
    "RevisionRepository": "evertome.generation.domain.ports",
    "FinishRepository": "evertome.generation.domain.ports",
    "ConversationRepository": "evertome.generation.domain.ports",
    "IntakeRepository": "evertome.generation.domain.ports",
    "ChatRepository": "evertome.generation.domain.ports",
    "AgentDialog": "evertome.generation.domain.ports",
    "DialogRequest": "evertome.generation.domain.ports",
    "DialogReply": "evertome.generation.domain.ports",
    "StateLock": "evertome.generation.domain.ports",
    "BookCatalog": "evertome.generation.domain.ports",
    "LoopLauncher": "evertome.generation.domain.ports",
    "BookServices": "evertome.generation.application.services",
    "Ledger": "evertome.generation.application.records",
    "Revisions": "evertome.generation.application.records",
    "Finishing": "evertome.generation.application.records",
    "Supervisor": "evertome.generation.application.supervisor",
    "BookStatus": "evertome.generation.application.supervisor",
    "IntakeTurnRunner": "evertome.generation.application.phases.requirements.turn",
    "ChatTurnRunner": "evertome.generation.application.chat.turn",
    "DomainApp": "evertome.generation.application.loops",
    "Library": "evertome.generation.adapters.storage.library",
    "ProcessLauncher": "evertome.generation.adapters.process.launcher",
    "FileStateLock": "evertome.common.file_lock",
    "LedgerFile": "evertome.generation.adapters.storage.ledger",
    "RevisionFile": "evertome.generation.adapters.storage.revisions",
    "FinishFile": "evertome.generation.adapters.storage.finish",
    "PlanStore": "evertome.generation.adapters.storage.plan",
    "ProgressStore": "evertome.generation.adapters.storage.progress",
    "RoundsStore": "evertome.generation.adapters.storage.progress",
    "ChapterRounds": "evertome.generation.adapters.storage.progress",
    "FinishSnapshot": "evertome.generation.adapters.storage.progress",
    "RevisionRounds": "evertome.generation.adapters.storage.progress",
    "ConversationStore": "evertome.generation.adapters.storage.conversations",
    "IntakeStore": "evertome.generation.adapters.storage.conversations",
    "ChatStore": "evertome.generation.adapters.storage.conversations",
    "ClaudeDialog": "evertome.generation.adapters.claude.dialog",
    "AgentNodeExecutor": "evertome.generation.adapters.claude.executor",
    "ToolHooks": "evertome.generation.adapters.claude.hooks",
    "BrowserRenderer": "evertome.generation.adapters.rendering.browser",
    "SimulatedRenderer": "evertome.generation.adapters.fake.rendering",
    "SimulatedSession": "evertome.generation.adapters.fake.session",
    "BookRenderer": "evertome.entrypoints.bootstrap",
    "ApiContext": "evertome.entrypoints.api.deps",
    "JobLane": "evertome.entrypoints.api.jobs",
    "JobBoard": "evertome.generation.application.jobs",
    "Worker": "evertome.generation.application.jobs",
    "RequestGuard": "evertome.entrypoints.api.security",
    "Graph": "evertome.workflow.model.graph",
    "Node": "evertome.workflow.model.graph",
    "Edge": "evertome.workflow.model.graph",
    "Registry": "evertome.workflow.model.registry",
    "Role": "evertome.workflow.model.roles",
    "NodeContext": "evertome.workflow.model.results",
    "NodeResult": "evertome.workflow.model.results",
    "Runner": "evertome.workflow.runtime.runner",
    "RunStore": "evertome.workflow.runtime.run_store",
    "RunRecord": "evertome.workflow.runtime.run_store",
    "Checkpoint": "evertome.workflow.runtime.run_store",
    "Frame": "evertome.workflow.runtime.run_store",
    "RunReader": "evertome.workflow.runtime.reader",
    "Tracer": "evertome.workflow.tracing.tracer",
    "Span": "evertome.workflow.tracing.tracer",
}


def first_line(text: str | None) -> str:
    return (text or "").strip().split("\n")[0].strip()


def display_tool(tool: str) -> str:
    """道具の名前から、置き場所で変わる部分（Python のパス）を消す。"""
    if tool.startswith("Bash(") and "-m evertome chapter" in tool:
        return "Bash(textbook chapter)"
    return tool


def graph_data() -> dict[str, Any]:
    from evertome.entrypoints.bootstrap import open_book
    from evertome.generation.application.app import build_registry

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

    from evertome.entrypoints.api import routers
    from evertome.entrypoints.api.app import API_PREFIX, create_app
    from evertome.entrypoints.api.security import RequestGuard
    from evertome.entrypoints.bootstrap import (
        make_access,
        make_backup_repositories,
        make_delivery,
        make_job_queue,
        make_login,
        make_supervisor,
        open_book,
    )
    from evertome.generation.adapters.storage.library import Library

    with tempfile.TemporaryDirectory() as books_dir:
        library = Library(Path(books_dir))
        app = create_app(
            library,
            make_supervisor(library),
            RequestGuard(8765),
            open_book=open_book,
            delivery=make_delivery(library.books_dir),
            agent_login=make_login(),
            backup_repositories=make_backup_repositories(),
            job_queue=make_job_queue(library.books_dir),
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
