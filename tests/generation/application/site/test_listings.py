from evertome.generation.application.site.listings import expand
from evertome.generation.domain.layout import BookPaths


def test_linked_source_and_output(tmp_path):
    paths = BookPaths(tmp_path)
    directory = paths.code_dir / "ch01"
    directory.mkdir(parents=True)
    source = directory / "queue.py"
    source.write_text("print(3 * 3)\n")
    draft = "<p>受付（queue.py）</p><pre><code>print(3 * 3)</code></pre>"
    plan = dict(listings=[dict(file="queue.py", stdout="9", figures=[])])
    assert expand(paths, "ch01", {}, draft) == (draft, [])
    html, errors = expand(paths, "ch01", plan, draft)
    assert not errors and 'id="run-queue-py"' in html and "lab.js" in html
    assert expand(paths, "ch01", plan, draft * 2)[1]
    assert expand(paths, "ch01", plan, draft.replace("3 *", "4 *"))[1]
    assert expand(paths, "ch01", plan, "")[1]


def test_fallback_must_be_bound_to_same_file_and_output(tmp_path):
    import hashlib
    import json

    paths = BookPaths(tmp_path)
    code = paths.code_dir / "ch01"
    code.mkdir(parents=True)
    file = code / "example.rb"
    file.write_text("puts 2")
    spec = dict(file=file.name, stdout="2", fallback="この言語は表示のみ。")
    plan = dict(listings=[spec])
    body = "<p>example.rb</p><pre><code>puts 2</code></pre>"
    assert expand(paths, "ch01", plan, body)[1]
    log = paths.verify_dir / "ch01/example.rb.json"
    log.parent.mkdir(parents=True)
    log.write_text(
        json.dumps(dict(sha256=hashlib.sha256(file.read_bytes()).hexdigest(), stdout="2"))
    )
    static, errors = expand(paths, "ch01", plan, body)
    assert not errors and "表示のみ" in static and "lab.js" not in static
    spec["stdout"] = "3"
    assert expand(paths, "ch01", plan, body)[1]


def test_reject_access_and_mismatched_figures(tmp_path):
    from html import escape

    paths = BookPaths(tmp_path)
    code = paths.code_dir / "ch01"
    code.mkdir(parents=True)
    for source in [
        "import js",
        "import os",
        "open('x')",
        "print((1).__class__)",
        "from pyodide import ffi",
        'fig.savefig("other.png")',
        'fig.savefig("../file.png")',
    ]:
        (code / "x.py").write_text(source)
        draft = f"<p>x.py</p><pre><code>{escape(source)}</code></pre>"
        assert expand(paths, "ch01", dict(listings=[dict(file="x.py", stdout="1")]), draft)[1]


def test_real_engines_and_restrictions():
    import os

    import pytest

    from evertome.generation.adapters.rendering.browser import BrowserRenderer
    from evertome.generation.application.site.listings import worker_bytes

    if not os.getenv("EVERTOME_LAB_RUNTIME"):
        pytest.skip("requires a staged lab-v1 directory")

    def case(file, source, stdout, mock=""):
        return dict(
            file=file,
            language=file.split(".")[-1],
            source=source,
            stdout=stdout,
            mock=mock,
            figures=[],
        )

    cases = [
        case(
            "one.sql",
            "CREATE TABLE t(n); INSERT INTO t VALUES(2),(5); SELECT sum(n) AS total FROM t;",
            "total\n7",
        ),
        case("denied.sql", "ATTACH DATABASE 'db' AS other;", ""),
        case(
            "two.js",
            'console.log(typeof fetch, typeof document, typeof eval, mock_api("q").length)',
            "undefined undefined undefined 3",
            "abc",
        ),
        case("bad.js", "console.log(1)", "2"),
        case(
            "stack.py",
            "class Stack:\n    def __init__(self): self.items = []\n"
            "    def push(self, x): self.items.append(x)\n"
            "s = Stack()\ns.push(3)\nprint(s.items.pop())",
            "3",
        ),
        case("reply.py", 'print(len(mock_api("q")) + 1)', "4", "abc"),
        case("guard.py", "import js", ""),
        case(
            "blank.py",
            "import matplotlib.pyplot as plt\nfig=plt.figure()\nfig.savefig('empty.png')",
            "",
        ),
    ]
    errors = BrowserRenderer(offline=True).verify_programs(worker_bytes().decode(), cases)
    assert [item.split(" ")[0] for item in errors] == [
        "denied.sql",
        "bad.js",
        "guard.py",
        "blank.py",
    ], errors
    assert "単色" in errors[-1]


def test_output_keeps_the_indent_of_its_first_line(tmp_path):
    paths = BookPaths(tmp_path)
    (paths.code_dir / "ch01").mkdir(parents=True)
    (paths.code_dir / "ch01" / "calls.py").write_text("print('  深さ')\n")
    draft = "<p>calls.py</p><pre><code>print('  深さ')</code></pre>"
    plan = dict(listings=[dict(file="calls.py", stdout="  深さ 1\n深さ 0\n", figures=[])])
    html, errors = expand(paths, "ch01", plan, draft)
    assert not errors and "<samp>  深さ 1\n深さ 0</samp>" in html
