"""本のページを画面から開く（ADR 0123）：道具が組み立てたスクリプトだけが動く。

掲載コードの実行環境（/lab-v1/）も、画面のサーバーが指紋を確かめて配る。
"""

import pytest
from fastapi.testclient import TestClient

from evertome.entrypoints.api.app import create_app
from evertome.entrypoints.api.security import RequestGuard
from evertome.entrypoints.bootstrap import make_delivery, make_login, make_supervisor, open_book

from .conftest import AUTH, NO_KEY, fake_access, needs_chromium

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="../assets/book.css">
<script defer src="../assets/lesson.js"></script></head><body>
<h1>章</h1><p id="figure">文だけ</p><p id="worker">まだ</p><p id="api">まだ</p>
<p id="outside">無事</p>
<script>document.getElementById("outside").textContent = "インラインが動いた";</script>
<script src="extra.js"></script>
</body></html>"""
LESSON = """
document.getElementById("figure").textContent = "動く図";
const worker = new Worker("../assets/worker.js");
worker.onmessage = e => { document.getElementById("worker").textContent = e.data; };
worker.postMessage(20);
fetch("/api/v1/books").then(
  () => { document.getElementById("api").textContent = "届いた"; },
  () => { document.getElementById("api").textContent = "止まった"; });
"""


@pytest.fixture
def book(library):
    made = library.create("図の本", simulate=True, book_id="figure-book")
    site = made.paths.site_dir
    (site / "chapters").mkdir(parents=True)
    (site / "assets").mkdir(exist_ok=True)
    (site / "chapters" / "ch01.html").write_text(PAGE, encoding="utf-8")
    (site / "chapters" / "extra.js").write_text(
        'document.getElementById("outside").textContent = "assets の外が動いた";', encoding="utf-8"
    )
    (site / "assets" / "book.css").write_text("h1 { color: rgb(1, 2, 3); }", encoding="utf-8")
    (site / "assets" / "lesson.js").write_text(LESSON, encoding="utf-8")
    (site / "assets" / "worker.js").write_text(
        "onmessage = e => postMessage(`計算 ${e.data * 2}`);", encoding="utf-8"
    )
    return made


def directives(response) -> dict[str, str]:
    policy = response.headers["Content-Security-Policy"]
    return dict(part.strip().split(" ", 1) for part in policy.split(";"))


def test_book_page_may_run_only_the_scripts_built_by_the_tool(client, book):
    response = client.get(f"/api/v1/books/{book.id}/site/chapters/ch01.html")
    policy = directives(response)
    assets = f"testserver/api/v1/books/{book.id}/site/assets/"
    assert policy["script-src"] == policy["worker-src"] == assets
    assert policy["connect-src"] == policy["form-action"] == policy["base-uri"] == "'none'"
    assert policy["frame-ancestors"] == "'self'"
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_worker_reaches_only_the_listing_runtime(client, book):
    policy = directives(client.get(f"/api/v1/books/{book.id}/site/assets/worker.js"))
    assert policy["default-src"] == "'none'"
    assert policy["connect-src"] == "testserver/lab-v1/"
    assert "'wasm-unsafe-eval'" in policy["script-src"]
    assert "testserver/lab-v1/" in policy["script-src"]


@needs_chromium
def test_figures_and_workers_run_inside_the_chapter_page(page, server, book):
    from evertome.generation.adapters.storage.progress import ProgressStore
    from evertome.generation.domain.book import ChapterProgress, Progress

    ProgressStore(book.paths).save_progress(
        Progress(
            design_version="v001",
            chapters=[
                ChapterProgress(
                    id="ch01", title="章", part_id="p1", plan_digest="", status="passed"
                )
            ],
        )
    )
    page.goto(f"{server.url}/books/{book.id}/chapters/ch01/draft")
    frame = page.frame_locator("iframe")
    frame.get_by_text("動く図").wait_for(timeout=10_000)
    frame.get_by_text("計算 40").wait_for(timeout=10_000)
    frame.get_by_text("止まった").wait_for(timeout=10_000)
    assert frame.locator("#outside").inner_text() == "無事"
    color = frame.locator("h1").evaluate("el => getComputedStyle(el).color")
    assert color == "rgb(1, 2, 3)"


@pytest.fixture
def lab_client(library, backup):
    def lab_file(name: str) -> bytes:
        files = {"pyodide.js": b"self.ready = 1;", "pyodide.asm.wasm": b"\0asm"}
        if name == "broken.js":
            raise ValueError("broken.js の検査用の指紋が不一致")
        return files[name]

    app = create_app(
        library,
        make_supervisor(library),
        RequestGuard(8765, extra_hosts=("testserver",)),
        supervise=False,
        open_book=open_book,
        delivery=make_delivery(library.books_dir),
        agent_login=make_login(),
        backup_repositories=backup,
        lab_file=lab_file,
        **fake_access(library.books_dir),
    )
    with TestClient(app, headers=AUTH) as started:
        yield started


def test_listing_runtime_is_served_by_name(lab_client):
    script = lab_client.get("/lab-v1/pyodide.js")
    assert script.content == b"self.ready = 1;"
    assert script.headers["Content-Type"].startswith("text/javascript")
    assert "immutable" in script.headers["Cache-Control"]
    assert lab_client.get("/lab-v1/pyodide.asm.wasm").headers["Content-Type"] == "application/wasm"
    assert lab_client.get("/lab-v1/nothing.js").status_code == 404
    assert lab_client.get("/lab-v1/..%2Fbook.json").status_code == 404
    broken = lab_client.get("/lab-v1/broken.js")
    assert broken.status_code == 503 and "指紋" in broken.json()["detail"]
    assert lab_client.get("/lab-v1/pyodide.js", headers=NO_KEY).status_code == 401
