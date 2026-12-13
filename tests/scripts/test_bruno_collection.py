"""API を手で試す要求の集まり（api/bruno/。Bruno。#156）。

操作ごとの要求は api/openapi.json から作る（scripts/build_bruno_collection.py）。約束と
ずれていないか、鍵がリポジトリに入っていないか、流れの例が実在する操作を呼ぶかを確かめる。
"""

import importlib.util
import json
import re
import subprocess
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
COLLECTION = REPOSITORY / "api" / "bruno"
spec = importlib.util.spec_from_file_location(
    "build_bruno_collection", REPOSITORY / "scripts" / "build_bruno_collection.py"
)
assert spec and spec.loader
bruno = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bruno)

OPENAPI = json.loads((REPOSITORY / "api" / "openapi.json").read_text(encoding="utf-8"))
METHODS = ("get", "post", "put", "patch", "delete")


def operations():
    return {
        operation["operationId"]: (method, path)
        for path, item in OPENAPI["paths"].items()
        for method, operation in item.items()
        if method in METHODS
    }


def test_every_operation_has_one_request_file():
    files = bruno.build(OPENAPI)
    names = [Path(name).stem for name in files if name.startswith("operations/")]
    assert sorted(names) == sorted(operations())


def test_the_committed_requests_match_the_openapi_document():
    """API を変えたら `python3 scripts/build_bruno_collection.py` で作り直す（contributing.md）。"""
    expected = bruno.build(OPENAPI)
    # git が無視するファイルは、手元にあってもリポジトリに入らない（books/ の無視に巻き込まれた）
    tracked = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "api/bruno/operations"],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    committed = {
        str(Path(name).relative_to("api/bruno")): (REPOSITORY / name).read_text(encoding="utf-8")
        for name in tracked
        if name.endswith(".bru")
    }
    generated = {name: text for name, text in expected.items() if name.startswith("operations/")}
    assert committed == generated


def test_a_request_carries_the_method_url_and_path_parameters():
    text = bruno.build(OPENAPI)["operations/books/loop/start_loop.bru"]
    assert "post {\n  url: {{baseUrl}}/api/v1/books/:book_id/loop:start\n" in text
    assert "params:path {\n  book_id: {{bookId}}\n}" in text
    assert "auth: inherit" in text


def test_folders_follow_the_resource():
    files = bruno.build(OPENAPI)
    assert "operations/books/list_books.bru" in files
    assert "operations/jobs/get_job.bru" in files
    assert "operations/books/intake/answer.bru" in files


def test_keys_stay_out_of_the_repository():
    for environment in (COLLECTION / "environments").glob("*.bru"):
        text = environment.read_text(encoding="utf-8")
        assert "vars:secret [" in text and "accessToken" in text
        assert not re.search(r"accessToken\s*:", text), "鍵の値を環境のファイルに書かない"
    ignore = (COLLECTION / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in ignore


def test_flows_call_operations_that_exist():
    """流れの例（flows/）は手で書く。呼ぶ道と方法が約束にあるか。"""
    known = {
        (method, re.sub(r"\{[^}]+\}", ":param", path)) for method, path in operations().values()
    }
    flows = sorted(
        path for path in (COLLECTION / "flows").rglob("*.bru") if path.name != "folder.bru"
    )
    assert len(flows) >= 4
    for flow in flows:
        text = flow.read_text(encoding="utf-8")
        match = re.search(
            r"^(get|post|put|patch|delete) \{\n  url: \{\{baseUrl\}\}(\S+)", text, re.M
        )
        assert match, flow.name
        path = re.sub(r"/:[a-z_]+", "/:param", match.group(2).split("?")[0])
        assert (match.group(1), path) in known, f"{flow.name}：{match.group(1)} {path}"
