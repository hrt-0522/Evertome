import json
import shutil
from datetime import UTC, datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from xml.etree import ElementTree

import pytest
from book_fixtures import write_text, write_two_chapter_book
from lesson_fixtures import lesson
from playwright.sync_api import sync_playwright
from tools import needs_tools

from evertome.contracts.delivery import ReleaseBook, ReleaseMetadata, build_release, extract_release
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.library import Library
from evertome.generation.application.checks import machine_check
from evertome.generation.application.site.rebuild import build_site_from_sources

SVG = dict(labels=["学習率を決める" * 10, "勾配を計算", "値を更新"], description="更新の順序")


def release(paths, tmp_path):
    package = tmp_path / "lesson.tar"
    build_release(
        paths.site_dir,
        package,
        book=ReleaseBook(id="lesson", slug="lesson", title="更新", git_version="2142c2e"),
        metadata=ReleaseMetadata(),
        service_version="1",
        built_at=datetime.now(UTC),
    )
    target = tmp_path / "release"
    extract_release(package, target)
    return target


def test_diagram_rebuild_and_release(tmp_path):
    services = lesson(tmp_path, svg=SVG)
    paths = services.paths
    write_text(paths.figures_dir / "fig-01-01_old.html", "<p>旧図</p>")
    draft = paths.draft_path("ch01")
    write_text(
        draft,
        draft.read_text() + '<figure><img src="../images/fig-01-01_old.png" alt="旧図">'
        "<figcaption>旧図</figcaption></figure>",
    )
    assert build_site_from_sources(services) == []
    (svg,) = paths.images_dir.glob("*.svg")
    assert SVG["labels"][0] in "".join(ElementTree.parse(svg).getroot().itertext())
    svg.unlink()
    assert machine_check(services, "ch01") == []
    target = release(paths, tmp_path)
    page = (target / "chapters/ch01.html").read_text()
    assert f"../images/{svg.name}" in page and 'alt="更新の順序"' in page
    assert (target / "images" / svg.name).read_bytes() == svg.read_bytes()
    assert (target / "images/fig-01-01_old.png").is_file()


@pytest.mark.parametrize("bad", ["<script>", "https://outside", "javascript:alert(1)", "//host"])
def test_bad_diagram(tmp_path, bad):
    services = lesson(tmp_path, svg=dict(SVG, labels=[bad, "更新"]))
    assert machine_check(services, "ch01")
    assert build_site_from_sources(services)


class StaticHandler(SimpleHTTPRequestHandler):
    # reading-room/public/_headers
    def end_headers(self):
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Robots-Tag", "noindex, nofollow")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; "
            "font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; "
            "frame-ancestors 'none'",
        )
        super().end_headers()


@pytest.fixture
def reader(tmp_path):
    directory = tmp_path / "release"
    handler = partial(StaticHandler, directory=str(directory))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 360, "height": 720})
            page.set_default_timeout(4000)
            violations = []
            page.on(
                "console",
                lambda msg: (
                    violations.append(msg.text) if "Content Security Policy" in msg.text else None
                ),
            )
            yield page, f"http://127.0.0.1:{server.server_port}/chapters/ch01.html"
            browser.close()
            assert not violations
        finally:
            server.shutdown()
            thread.join()


@needs_tools("chromium")
def test_responsive_svg(tmp_path, reader):
    services = lesson(tmp_path, svg=SVG)
    assert build_site_from_sources(services) == []
    release(services.paths, tmp_path)
    page, url = reader
    page.goto(url)
    image = page.get_by_alt_text("更新の順序")
    assert image.evaluate("img => img.naturalWidth > 0 && img.width <= 360")
    page.set_viewport_size({"width": 1200, "height": 800})
    assert image.evaluate("img => img.width <= 448")


EDITOR = dict(
    language="python-int-v1",
    source="x = 4\ng = 2 * x\nstep = g // 4\nprint(x - step)",
    expected="2",
)


@needs_tools("chromium")
def test_editor(tmp_path, reader):
    services = lesson(tmp_path, editor=EDITOR)
    assert machine_check(services, "ch01") == []
    release(services.paths, tmp_path)
    page, url = reader
    page.goto(url)
    requests = []
    page.on("request", lambda req: requests.append(req.url))
    frame = page.locator(".lesson-editor")
    code = frame.locator("textarea")
    run = frame.get_by_text("実行", exact=True)
    output = frame.locator("output")
    from playwright.sync_api import expect

    expect(frame).to_contain_text("Python の一部")
    run.click()
    expect(output).to_have_text("2")
    for source, result in [
        ("a = 2\nprint(a * 3)", "6"),
        ("print(-5 // 2)", "-3"),
        ("print(1 // 0)", "エラー：1 行目。0 では割れません。"),
        ("a = 99999\nprint(a * a)", "エラー：2 行目。扱えるのは 9 桁までの整数です。"),
        (
            "fetch(document.cookie)",
            "エラー：1 行目。この欄で使えるのは、"
            "整数の代入・+ - * // を 1 回・print・while True: です。",
        ),
        ("while True:\n    pass", "時間切れ"),
        ("while True:\n    print(1)", "出力上限"),
    ]:
        code.fill(source)
        run.click()
        expect(output).to_have_text(result)
    code.fill("while True:\n    pass")
    run.click()
    frame.get_by_text("停止").click()
    expect(output).to_have_text("停止しました")
    frame.get_by_text("初期化").click()
    expect(code).to_have_value(EDITOR["source"])
    run.click()
    expect(output).to_have_text("2")
    assert requests and all(url.endswith("/assets/python-int.js") for url in requests)
    offline = page.context.browser.new_page(java_script_enabled=False)
    offline.goto(url)
    expect(offline.locator("code")).to_have_text(EDITOR["source"])


def test_unsupported_editor(tmp_path):
    services = lesson(tmp_path, editor=dict(EDITOR, language="javascript", source="<script>"))
    assert build_site_from_sources(services) == []
    page = services.paths.page_path("ch01").read_text()
    assert "&lt;script&gt;" in page and "editor.js" not in page


def test_bad_expected_output(tmp_path):
    services = lesson(tmp_path, editor=dict(EDITOR, expected="3"))
    assert "不一致" in str(machine_check(services, "ch01"))


ANIMATION = dict(start=4, rate=0.25, steps=3, expected=0.5)


@needs_tools("chromium")
def test_animation(tmp_path, reader):
    services = lesson(tmp_path, animation=ANIMATION)
    assert machine_check(services, "ch01") == []
    release(services.paths, tmp_path)
    page, url = reader
    page.goto(url)
    from playwright.sync_api import expect

    output = page.locator(".lesson-gradient output")
    step = page.get_by_text("一歩進む")
    step.press("Enter")
    expect(output).to_contain_text("x = 2、損失 = 4")
    assert page.locator("circle").get_attribute("cx") == "230"
    # 操作にかかる実時間とアニメーションの時間を分け、停止中にも時計を進める。
    page.clock.install(time=datetime(2026, 1, 1, tzinfo=UTC))
    page.clock.pause_at(datetime(2026, 1, 2, tzinfo=UTC))
    page.get_by_text("再生").click()
    page.get_by_text("一時停止").click()
    page.clock.run_for(1500)
    expect(output).to_contain_text("x = 2、損失 = 4")
    page.get_by_text("再生").click()
    page.clock.run_for(750)
    expect(output).to_contain_text("x = 1、損失 = 1")
    page.clock.run_for(750)
    expect(output).to_contain_text("x = 0.5、損失 = 0.25")
    page.get_by_text("初期化").click()
    expect(output).to_contain_text("x = 4、損失 = 16")
    page.emulate_media(reduced_motion="reduce")
    expect(page.get_by_text("再生")).to_be_disabled()
    step.press("Space")
    expect(output).to_contain_text("x = 2、損失 = 4")
    offline = page.context.browser.new_page(java_script_enabled=False)
    offline.goto(url)
    expect(offline.locator("details")).to_contain_text("損失 = 0.25")


def test_bad_gradient(tmp_path):
    services = lesson(tmp_path, animation=dict(ANIMATION, expected=3))
    assert "不一致" in str(machine_check(services, "ch01"))


VIDEO = dict(gradient=ANIMATION, description="学習率を 0.25 にすると x は毎回半分になります。")


@needs_tools("chromium")
@pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg が必要"
)
def test_video_in_chapter(tmp_path, reader):
    services = lesson(tmp_path, svg=SVG, editor=EDITOR, animation=ANIMATION, video=VIDEO)
    assert machine_check(services, "ch01") == []
    paths = services.paths
    (video,) = paths.site_dir.rglob("*.webm")
    assert video.stat().st_size < 8 * 1024**2
    video.unlink()
    assert build_site_from_sources(services) == []
    release(paths, tmp_path)
    page, url = reader
    page.goto(url)
    page.locator("video").evaluate("v => v.play()")
    page.wait_for_function("""() => {
        const v=document.querySelector("video");
        return v.currentTime>0 && v.videoWidth===320 && v.textTracks[0].cues?.length===4;
    }""")
    assert page.locator("video").evaluate("v => v.controls && !v.paused")
    assert page.locator("video").evaluate("v => v.duration") == 4
    assert "0.25" in page.locator("video").evaluate("v => v.textTracks[0].cues[3].text")
    page.locator("video").evaluate("v => v.pause()")
    assert page.locator("video").evaluate("v => v.paused")
    page.locator("video").evaluate("v => { v.playbackRate=2; return v.play(); }")
    page.wait_for_function("""() => {
        const v=document.querySelector("video");
        return v.textTracks[0].activeCues[0]?.text.includes("損失 = 0.25");
    }""")
    local = paths.assets_dir / "sample.webm"
    local.parent.mkdir(exist_ok=True)
    local.write_bytes(video.read_bytes())
    path = paths.design_dir / "v001.json"
    data = json.loads(path.read_text())
    data["parts"][0]["chapters"][0]["sections"][0]["points"][0]["video"] = dict(
        file="sample.webm", description="更新の例", transcript="損失は16から0.25に減ります。"
    )
    path.write_text(json.dumps(data))
    assert build_site_from_sources(services) == []
    assert "損失は16から" in paths.page_path("ch01").read_text()
    local.write_bytes(b"fake")
    assert build_site_from_sources(services)
    local.write_bytes(b"x" * (8 * 1024**2 + 1))
    assert build_site_from_sources(services)
    local.unlink()
    assert build_site_from_sources(services)


@pytest.mark.parametrize("file", ["../evil.webm", "https://host/movie.webm", "clip.html"])
def test_video_path(tmp_path, file):
    services = lesson(tmp_path, video=dict(file=file, description="更新", transcript="順番"))
    assert build_site_from_sources(services)


def test_feedback_rechecks_original_chapters_without_publishing(tmp_path):
    from evertome.entrypoints.template_feedback import report

    first = lesson(tmp_path, svg=SVG, editor=dict(EDITOR, expected="3"), animation=ANIMATION)
    second = lesson(tmp_path, svg=SVG)
    finding = dict(
        topic="更新",
        goal="学習率の影響を理解",
        kind="svg",
        category="gap",
        need="二つの曲線の比較",
        template="flow-v1",
        attempted="並列",
        fallback="表で比較",
    )
    for book in [first, second]:
        for attempt in [1, 2]:
            book.chapter_rounds.save_round_file(
                "ch01",
                attempt,
                1,
                "content",
                dict(
                    material_findings=[
                        finding,
                        dict(finding, category="defect", need="文字の重なり"),
                    ]
                ),
            )
    path = first.paths.design_dir / "v001.json"
    data = json.loads(path.read_text())
    point = data["parts"][0]["chapters"][0]["sections"][0]["points"][0]
    point["findings"] = [finding]
    path.write_text(json.dumps(data))
    second.plan.save_review(
        1, dict(material_findings=[dict(finding, chapter_id="ch01", attempted="別案")])
    )
    roots = [first.paths.root, second.paths.root]
    before = report(roots)
    (gap,) = before["gaps"]
    assert gap["books"] == 2 and len(gap["targets"]) == 2
    assert sum(len(target["examples"]) for target in gap["targets"]) == 3
    assert "二つの曲線" in gap["proposal"] and len(before["individual"]) == 2
    assert "不一致" in str(before["checks"][first.paths.root.name]["ch01"])
    point["editor"] = EDITOR
    point["findings"] = []
    path.write_text(json.dumps(data))
    first.chapter_rounds.save_round_file("ch01", 3, 1, "content", dict(material_findings=[]))
    after = report(roots, before)
    assert after["gaps"][0]["books"] == 1
    assert after["comparison"][first.paths.root.name]["ch01"]["no_longer_reported"] == [
        "svg / 二つの曲線の比較"
    ]
    assert after["checks"][first.paths.root.name]["ch01"] == []
    assert after["comparison"][first.paths.root.name]["ch01"]["removed"]
    assert not first.paths.site_dir.exists()


@needs_tools("chromium")
def test_rate_recomputes_curve_and_table(tmp_path, reader):
    services = lesson(tmp_path, animation=ANIMATION)
    assert machine_check(services, "ch01") == []
    release(services.paths, tmp_path)
    page, url = reader
    page.goto(url)
    box = page.locator(".lesson-gradient")
    rate = box.get_by_label("学習率")
    from playwright.sync_api import expect

    expect(rate).to_have_value("0.25")
    step = box.get_by_text("一歩進む")
    box.get_by_text("再生").click()
    for value, series in [("1.5", [4, -8, 16, -32]), ("0.125", [4, 3, 2.25, 1.6875])]:
        rate.fill(value)
        expect(box.get_by_text("一時停止")).to_be_disabled()
        for i, x in enumerate(series):
            if i:
                step.press("Enter")
            label = f"{i} 歩目：x = {x:g}、損失 = {x * x:g}"
            expect(box.locator("li").nth(i)).to_have_text(label)
            expect(box.locator("output")).to_have_text(label)
            u = x / max(map(abs, series))
            dot = box.locator("circle")
            assert float(dot.get_attribute("cx")) == pytest.approx(160 + 140 * u)
            assert float(dot.get_attribute("cy")) == pytest.approx(164 - 144 * u * u)
    rate.fill("0.5")
    step.press("Enter")
    expect(box.locator("output")).to_contain_text("x = 0、損失 = 0")
    rate.fill("0")
    expect(step).to_be_disabled()
    box.get_by_text("初期化").click()
    expect(rate).to_have_value("0.25")
    expect(box.locator("output")).to_contain_text("0 歩目")
    expect(box.locator("li").last).to_contain_text("損失 = 0.25")
    expect(box.locator("circle")).to_have_attribute("cx", "300")
    offline = page.context.browser.new_page(java_script_enabled=False)
    offline.goto(url)
    expect(offline.get_by_label("学習率")).to_be_hidden()
    expect(offline.locator(".lesson-gradient")).to_contain_text("0.25")
    expect(offline.locator(".lesson-gradient li").last).to_contain_text("損失 = 0.25")


@needs_tools("chromium")
def test_cached_animation_without_rate_input(tmp_path, reader):
    """変更前の静的 HTML から新しいスクリプトを読んでも一歩ずつ操作できる。"""
    from playwright.sync_api import expect

    services = lesson(tmp_path, animation=ANIMATION)
    assert machine_check(services, "ch01") == []
    target = release(services.paths, tmp_path)
    path = target / "chapters/ch01.html"
    text = path.read_text()
    start = text.index('<div hidden class="lesson-rate">')
    path.write_text(text[:start] + text[text.index("<svg", start) :])
    page, url = reader
    page.goto(url)
    step = page.get_by_text("一歩進む")
    expect(step).to_be_visible(timeout=1200)
    step.click()
    expect(page.locator("output")).to_contain_text("x = 2、損失 = 4")
    page.get_by_text("初期化").click()
    expect(page.locator("output")).to_contain_text("x = 4、損失 = 16")


RATE_CODE = dict(language="python-int-v1", source="rate = 25\nprint(rate)", expected="25")


def test_link_mismatch_repair_and_rebuild(tmp_path):
    services = lesson(tmp_path, link="rate-percent", editor=EDITOR, animation=ANIMATION)
    assert "不一致" in str(machine_check(services, "ch01"))
    assert "不一致" in str(build_site_from_sources(services))
    path = services.paths.design_dir / "v001.json"
    data = json.loads(path.read_text())
    point = data["parts"][0]["chapters"][0]["sections"][0]["points"][0]
    point["editor"] = RATE_CODE
    path.write_text(json.dumps(data))
    assert machine_check(services, "ch01") == []
    assert build_site_from_sources(services) == []
    page = services.paths.page_path("ch01").read_text()
    assert "lesson-workspace" in page and "25%" in page


@needs_tools("chromium")
def test_linked_examples_are_independent(tmp_path, reader):
    from playwright.sync_api import expect

    services = lesson(tmp_path, link="rate-percent", editor=RATE_CODE, animation=ANIMATION)
    paths = services.paths
    path = paths.design_dir / "v001.json"
    data = json.loads(path.read_text())
    points = data["parts"][0]["chapters"][0]["sections"][0]["points"]
    points.append(
        dict(
            points[0],
            editor=dict(RATE_CODE, source="print(50)", expected="50"),
            animation=dict(ANIMATION, rate=0.5, expected=0),
        )
    )
    path.write_text(json.dumps(data))
    draft = paths.draft_path("ch01")
    write_text(draft, draft.read_text() + "<!--material:1.1:2-->")
    assert machine_check(services, "ch01") == []
    release(paths, tmp_path)
    page, url = reader
    page.goto(url)
    first, second = page.locator(".lesson-workspace").all()
    code = first.locator("textarea")
    run = first.get_by_role("button", name="実行", exact=True)
    status = first.locator(".lesson-editor output")
    last = first.locator("tbody tr").last
    for width in (1280, 360, 320):
        page.set_viewport_size(dict(width=width, height=800))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        left = code.bounding_box()
        right = first.locator(".lesson-gradient svg").bounding_box()
        if width == 1280:
            assert left["x"] + left["width"] <= right["x"]
        else:
            assert left["y"] + left["height"] <= right["y"]
    code.fill("a = 75\nprint(a * 2)")
    run.click()
    expect(status).to_contain_text("150%")
    expect(last.locator("td")).to_have_text(["-32", "1024", "0.25"])
    expect(second.locator("tbody tr").last.locator("td")).to_have_text(["0", "0", "0"])
    first.get_by_text("一歩進む").click()
    expect(first.locator(".lesson-gradient output")).to_contain_text("損失 = 64")
    expect(first.locator("circle.current")).to_have_attribute("cx", "125")
    for invalid in ["print(0)", "print(151)", "print(25)\nprint(50)", "import os"]:
        code.fill(invalid)
        run.click()
        expect(status).to_contain_text("エラー")
        expect(last.locator("td")).to_have_text(["-32", "1024", "0.25"])
    code.fill("while True:\n    pass")
    run.click()
    first.get_by_text("停止", exact=True).click()
    expect(status).to_contain_text("停止")
    run.click()
    first.get_by_text("初期化", exact=True).click()
    expect(code).to_have_value(RATE_CODE["source"])
    expect(last.locator("td")).to_have_text(["0.5", "0.25", "0.25"])
    expect(first.locator("circle.current")).to_have_attribute("cx", "300")
    page.wait_for_timeout(1100)
    expect(status).to_contain_text("25%")
    offline = page.context.browser.new_page(java_script_enabled=False)
    offline.goto(url)
    static = offline.locator(".lesson-workspace").first
    expect(static).to_contain_text("学習率の影響を理解")
    expect(static.locator("textarea")).to_have_value(RATE_CODE["source"])
    expect(static.locator("tbody tr").last).to_contain_text("0.25")
    expect(static.get_by_role("button")).to_have_count(0)


@needs_tools("chromium", "tailwind")
@pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg が必要"
)
def test_workspace_example_release(tmp_path, reader):
    """配布アーカイブから展開した見本を実際の紙面の CSS で開く。"""
    import subprocess
    import sys
    from pathlib import Path
    from urllib.parse import urlsplit

    from playwright.sync_api import expect

    script = Path(__file__).resolve().parents[4] / "scripts/build_workspace_example.py"
    subprocess.run([sys.executable, str(script), str(tmp_path / "release")], check=True)
    page, url = reader
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    page.goto(url)
    page.evaluate("document.fonts.ready")
    box = page.locator(".lesson-workspace")
    assert box.locator("img").evaluate("img => img.naturalWidth > 0")
    for width in (320, 390, 1024, 1340):
        page.set_viewport_size(dict(width=width, height=900))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert box.evaluate("""el => {
            const right = el.getBoundingClientRect().right;
            return [...el.querySelectorAll('svg, img, video, table, button, textarea')]
                .every(node => node.getBoundingClientRect().right <= right);
        }""")
    run = box.get_by_role("button", name="実行", exact=True)
    run.press("Enter")
    status = box.locator(".lesson-editor output")
    expect(status).to_have_text("実行結果　25%")
    box.get_by_text("再生", exact=True).click()
    expect(box.locator("tbody tr").nth(1)).to_have_attribute("aria-current", "step")
    box.get_by_text("一時停止").click()
    box.locator("textarea").fill("print(150)")
    run.click()
    expect(box.locator("tbody tr").last.locator("td")).to_have_text(["64", "4096", "0.0625"])
    video = box.locator("video")
    video.evaluate("v => v.play()")
    page.wait_for_function("document.querySelector('video').textTracks[0].cues?.length === 5")
    assert "0.0625" in video.evaluate("v => v.textTracks[0].cues[4].text")
    assert all(urlsplit(req).netloc == urlsplit(url).netloc for req in requests)


@needs_tools("chromium")
def test_stale_worker_cannot_change_new_run(tmp_path, reader):
    from playwright.sync_api import expect

    services = lesson(tmp_path, link="rate-percent", editor=RATE_CODE, animation=ANIMATION)
    assert machine_check(services, "ch01") == []
    release(services.paths, tmp_path)
    page, url = reader
    page.add_init_script("""window.jobs = [];
        window.Worker = class {
            postMessage() { jobs.push(this); }
            terminate() {}
        };""")
    page.goto(url)
    page.evaluate("""() => {
        const [run,stop,reset] = document.querySelectorAll('.lesson-editor button');
        run.click(); reset.click();
        document.querySelector('textarea').value = 'print(50)';
        run.click();
        jobs[0].onmessage({data:'150'});
        jobs[0].onerror();
        jobs[1].onmessage({data:'50'});
        jobs[0].onmessage({data:'125'});
    }""")
    expect(page.locator(".lesson-editor output")).to_contain_text("50%")
    expect(page.locator("tbody tr").last.locator("td")).to_have_text(["0", "0", "0.25"])


@needs_tools("chromium")
def test_chromium_detects_inconsistent_initial_example(tmp_path, reader):
    from playwright.sync_api import expect

    services = lesson(tmp_path, link="rate-percent", editor=RATE_CODE, animation=ANIMATION)
    assert machine_check(services, "ch01") == []
    target = release(services.paths, tmp_path)
    path = target / "chapters/ch01.html"
    valid = path.read_text()
    page, url = reader
    mismatch = "初期例の出力と学習率が不一致です。図は変更していません。"
    for rate, message in [(35, mismatch), (25, "実行結果　25%")]:
        source = f"rate = {rate}\nprint(rate)"
        path.write_text(valid.replace(RATE_CODE["source"], source))
        # 同じ秒に書き換えても、前の版の HTML をキャッシュから再利用させない。
        page.goto(f"{url}?rate={rate}")
        expect(page.locator(".lesson-editor textarea")).to_have_value(source)
        output = page.locator(".lesson-editor output")
        expect(output).to_have_text("初期の学習率　25%")
        page.get_by_role("button", name="実行", exact=True).click()
        expect(output).to_have_text(message, timeout=2000)
        expect(page.locator("tbody tr").last.locator("td")).to_have_text(["0.5", "0.25", "0.25"])


def test_link_is_opt_in_even_when_output_matches(tmp_path):
    services = lesson(tmp_path, editor=RATE_CODE, animation=ANIMATION)
    assert build_site_from_sources(services) == []
    page = services.paths.page_path("ch01").read_text()
    assert "lesson-workspace" not in page and 'class="lesson-rate"' in page
    old = Library(tmp_path / "old").create("既存形式", simulate=True)
    paths = write_two_chapter_book(old.root)
    assert build_site_from_sources(open_book(old.root)) == []
    assert "lesson-" not in paths.page_path("ch01").read_text()
    assert not (paths.stylesheet_path.parent / "editor.js").exists()


def test_inline_assets_are_fixed_and_local(tmp_path):
    from evertome.generation.application.site.lessons import insert

    paths = lesson(tmp_path, svg=SVG).paths
    media = '<img width="90"><img height="24"><video preload="metadata">'
    assert insert(paths, "ch01", {}, media, None) == (media, [])
    marker = '<div data-inline="secant"><p>割線の傾きは 2+h。</p></div>'
    html, issues = insert(paths, "ch01", {}, media + marker * 2, None)
    assert not issues
    assert html.count("inline.js") == html.count("inline.css") == 1
    assert html.count('loading="lazy"') == 1
    assert 'height="24"' in html and 'preload="none"' in html
    assert html.count(marker) == 2
    bad, issues = insert(paths, "ch01", {}, '<div data-inline="../bad.js"></div>', None)
    assert issues and "<script" not in bad
    assert insert(paths, "ch01", {}, marker.replace("secant", "boundary"), None)[1]
    forged = '<div data-inline="compare" id="learn-1-1-1" data-practice="{}"></div>'
    assert insert(paths, "ch01", {}, forged, None)[1]


@needs_tools("chromium")
def test_inline_release_with_keyboard(tmp_path, reader):
    import gzip

    from playwright.sync_api import expect

    services = lesson(tmp_path, svg=SVG)
    draft = services.paths.draft_path("ch01")
    examples = ("secant", "difference", "gradient", "chain", "descent", "paths")
    extra = "".join(f'<div data-inline="{key}"><p>静的な説明</p></div>' for key in examples)
    draft.write_text(draft.read_text() + extra)
    assert machine_check(services, "ch01") == []
    site = release(services.paths, tmp_path)
    compressed = sum(len(gzip.compress(p.read_bytes())) for p in (site / "assets").glob("inline.*"))
    assert compressed + len(gzip.compress(extra.encode())) < 15000
    page, url = reader
    page.set_viewport_size(dict(width=320, height=800))
    page.goto(url)
    boxes = page.locator("[data-inline]")
    expect(boxes.locator("output")).to_have_count(6)
    assert boxes.evaluate_all("xs => xs.every(x => x.scrollWidth <= x.clientWidth)")
    secant, difference, gradient, chain, descent, paths = boxes.all()
    expect(secant.locator("output")).to_contain_text("2a + h ≈ 4")
    secant.locator("input").last.press("Home")
    expect(secant.locator("output")).to_contain_text("2a + h ≈ 2.01")
    expect(difference.locator("output")).to_contain_text("中心 ≈ 2.718281828")
    difference.locator("input").press("End")
    expect(difference.locator("output")).to_contain_text("前進 ≈ 4.67077")
    expect(gradient.locator("output")).to_contain_text("(2, 4)")
    gradient.get_by_role("slider", name="x₂").press("Home")
    expect(gradient.locator("output")).to_contain_text("(2, -6)")
    expect(chain.locator("output")).to_contain_text("dy/dx ≈ 0.25")
    chain.locator("input").press("End")
    expect(chain.locator("output")).to_contain_text("dy/dx ≈ 0.045177")
    for x in ("-0.8", "-0.08"):
        descent.get_by_text("一歩進む").press("Enter")
        expect(descent.locator("output")).to_contain_text(f"歩目　x ≈ {x}")
    descent.get_by_text("初期値に戻す").press("Enter")
    expect(descent.locator("output")).to_contain_text("0 歩目")
    expect(paths.locator("output")).to_contain_text("7.118e-5")
    paths.locator("input").first.press("End")
    expect(paths.locator("output")).to_contain_text("η = 0.21")
    expect(paths.locator("p")).to_contain_text("発散")
    assert page.context.browser
    fallback = page.context.browser.new_page(java_script_enabled=False)
    fallback.goto(url)
    expect(fallback.get_by_text("静的な説明")).to_have_count(6)
    fallback.close()


def weather():
    trial = dict(
        condition="雨",
        question="道は？",
        options=["ぬれる", "乾く"],
        correct=0,
        result="路面に水滴",
        why="雨が路面に落ちる",
    )
    point = dict(
        topic="天気",
        goal="路面の様子を予測",
        reason="条件を比べる",
        kinds=[],
        fallback="雨なら路面に水滴が残る。",
        practice=dict(
            mode="compare",
            anchor="空を観察",
            misconception="いつも乾燥",
            action="天気を変える",
            observe="水滴の有無",
            trials=[
                trial,
                dict(
                    trial,
                    condition="晴れ",
                    question="日なたでは？",
                    correct=1,
                    result="乾いた路面",
                    why="日射で蒸発する",
                ),
            ],
        ),
    )
    detail = dict(sections=[dict(id="1.1", points=[point])])
    intro = "<h2>1.1　気象</h2><p>空を観察します。</p>"
    marker = "<!--material:1.1:1:compare-->"
    return detail, intro, marker


def test_practice_follows_declared_paragraph(tmp_path):
    from evertome.generation.application.site.lessons import insert

    paths = lesson(tmp_path, svg=SVG).paths
    detail, intro, marker = weather()
    for wrong in [
        "",
        marker * 2,
        "<p>別の話</p>" + marker,
        "<p>空を観察" + marker + "</p>",
        "<h2>1.2　風</h2><p>空を観察</p>" + marker,
        marker.replace("compare", "chain"),
    ]:
        assert insert(paths, "ch01", detail, intro + wrong, None)[1]
    html, issues = insert(paths, "ch01", detail, intro + marker, None)
    assert not issues and 'id="learn-1-1-1"' in html and "日なたでは" in html


@pytest.mark.parametrize(
    "text",
    [
        "真ん中の値を目標の値と比較する（1 回だけ）",
        "左の端から順番にたどって探す：見つかれば終わり",
        "残りの候補の中から好きなもの 1つ選び、印をつける",
        "目標の値が見つかるまで順に比べ 1 回ずつ数える",
        "左の端から順番に値を見て目標と比べる",
        "計算の量はいつも同じになる（O(n)）：最悪でも変わらない",
    ],
)
def test_diagram_lines_follow_japanese_line_breaks(text):
    from evertome.generation.application.site.lessons import wrapped

    lines = wrapped(text)
    assert "".join(lines).replace(" ", "") == text.replace(" ", "")
    assert all(line[-1] not in "（「『【" for line in lines)
    assert all(line[0] not in "：；、。）」』】" for line in lines)
    assert not any(a[-1].isdigit() for a in lines[:-1])
    assert len(lines[-1]) > 1


def test_citations_inside_materials_are_numbered(tmp_path):
    """補足に付けた出典も、本文と同じ番号になり、参考文献の一覧に入る。"""
    from evertome.generation.application.site.pages import build_chapter_page

    services = lesson(tmp_path, svg=SVG)
    paths = services.paths
    outline = json.loads((paths.design_dir / "v001.json").read_text())["outline"]
    detail, intro, marker = weather()
    point = detail["sections"][0]["points"][0]
    point["fallback"] = "雨なら路面に水滴が残る{{MORE}}。"
    point["practice"]["trials"][0]["why"] = "雨が路面に落ちる{{MORE}}"
    paths.draft_path("ch01").write_text(intro.replace("。", "{{DOC}}。") + marker)
    refs = paths.references_path("ch01")
    row = "MORE\t別の資料\t発行元 2026\thttps://example.com/more\t2026-12-28\t\n"
    refs.write_text(refs.read_text().rstrip("\n") + "\n" + row)
    page, problems = build_chapter_page(paths, outline, "ch01", detail)
    assert problems == [] and "{{MORE}}" not in page
    assert 'href="#ref-2">[2]</a>' in page and 'id="ref-2"' in page

    refs.write_text(refs.read_text().replace("MORE", "OTHER"))
    page, problems = build_chapter_page(paths, outline, "ch01", detail)
    assert any("MORE" in p and "references.tsv" in p for p in problems)


def test_numbers_are_not_put_inside_attributes_or_data():
    from evertome.generation.application.site.pages import number_citations

    data = '<img alt="図{{DOC}}"><script type="application/json">["{{DOC}}"]</script>'
    assert number_citations("<p>文{{DOC}}</p>" + data, ["DOC"]).endswith(data)


def test_page_checks_ignore_citation_numbers():
    from evertome.generation.adapters.rendering.learning import compact

    assert compact("回数は 3 回 [2]。") == compact("回数は 3 回{{MORE}}。") == "回数は3回。"


@needs_tools("chromium")
def test_compare_release_predict_before_feedback(tmp_path, reader):
    services = lesson(tmp_path, svg=SVG)
    path = services.paths.design_dir / "v001.json"
    design = json.loads(path.read_text())
    detail, intro, marker = weather()
    practice = detail["sections"][0]["points"][0]["practice"]
    practice["trials"][0]["why"] += '<img src="x" onerror="alert(1)">'
    design["parts"][0]["chapters"][0]["sections"] = detail["sections"]
    path.write_text(json.dumps(design))
    services.paths.draft_path("ch01").write_text(intro.replace("。", "。{{DOC}}") + marker)
    assert machine_check(services, "ch01") == []
    release(services.paths, tmp_path)
    page, url = reader
    page.goto(url)
    block = page.locator("#learn-1-1-1")
    run = block.get_by_role("button", name="この条件で試す")
    assert run.is_disabled() and "水滴が残る" not in block.inner_text()
    block.get_by_role("button", name="乾く").press("Enter")
    run.press("Enter")
    assert "雨が路面に落ちる<img" in block.inner_text() and not block.locator("img").count()
    block.get_by_role("button", name="別の条件へ").press("Enter")
    assert run.is_disabled() and "日射で蒸発" not in block.inner_text()
    block.get_by_role("button", name="乾く").press("Enter")
    run.press("Enter")
    assert "予想どおり" in block.inner_text() and "日射で蒸発" in block.inner_text()


@pytest.mark.parametrize("mode", ["paper", "compare", "secant"])
@needs_tools("chromium")
def test_reader_answers_are_closed_until_requested(tmp_path, mode):
    from evertome.generation.adapters.rendering.learning import probe
    from evertome.generation.application.site.lessons import insert

    paths = lesson(tmp_path, svg=SVG).paths
    detail, intro, marker = weather()
    point = detail["sections"][0]["points"][0]
    spec = point["practice"]
    spec["mode"] = mode
    if mode == "secant":
        spec["trials"][0]["values"] = [1, 0.1]
        spec["trials"][1]["values"] = [1, 0.2]
    marker = marker.replace("compare", mode)
    point["fallback"] = "雨なら路面に水滴が残る。"
    body, errors = insert(paths, "ch01", detail, intro + marker, None)
    assert not errors
    assert insert(paths, "ch01", detail, intro + marker, None)[0] == body
    page = paths.page_path("ch01")
    job = dict(
        page=str(page),
        assets=str(paths.stylesheet_path.parent),
        cases=[dict(id="learn-1-1-1", practice=spec, fallback=point["fallback"])],
    )

    def check(html):
        write_text(page, '<meta charset="utf-8">' + html)
        return probe(job)

    report = check(body)
    assert not report["errors"], report
    # 以前の検査では閉じた details の隣に解答を足しても通った。
    for leak in ["路面に水滴", "雨が路面に落ちる", point["fallback"], "編集者用の文"]:
        changed = body.replace("<details", f"<p>{leak}</p><details", 1)
        assert check(changed)["errors"], leak
    point["fallback"] = "JSがなくても答え（計算過程と数値）をdetailsの中だけに書く"
    legacy, errors = insert(paths, "ch01", detail, intro + marker, None)
    assert not errors and "detailsの中" not in legacy
    point["fallback"] = "雨なら路面に水滴が残る。"
    assert not insert(paths, "ch01", detail, intro + marker, None)[1]
    for repeat in [
        "<p>雨　道は?</p>",
        "<p>雨なら路面に水滴が残る。</p>",
        "<li>日なた<strong>では</strong>？</li>",
    ]:
        assert any(
            "重複" in e for e in insert(paths, "ch01", detail, intro + marker + repeat, None)[1]
        )


@pytest.mark.parametrize("legacy", [False, True])
@needs_tools("chromium")
def test_paper_only_formal_measurement_and_rebuild(tmp_path, legacy):
    from evertome.generation.adapters.rendering.browser import BrowserRenderer
    from evertome.generation.application.site import quality
    from evertome.generation.application.site.lessons import insert

    paths = lesson(tmp_path, svg=SVG).paths
    detail, intro, marker = weather()
    detail["quality_version"] = 2
    point = detail["sections"][0]["points"][0]
    point["practice"]["mode"] = "paper"
    point.update(kinds=["svg"], svg=SVG)
    if legacy:
        # 新規計画では差し戻す直列の条件と図先行の指示も、確定済みなら改変しない。
        detail["quality_version"] = 1
        point["practice"]["action"] = "図の手順を上から順に紙に書きながら進めます"
        point["svg"] = dict(
            labels=["天気が雨なら、傘を持つ", "天気が晴れなら、帽子をかぶる"],
            description="天気と持ち物の関係です。",
        )
    fragment = intro + marker.replace("compare", "paper")
    write_text(paths.draft_path("ch01"), fragment)
    renderer = BrowserRenderer(offline=True)
    html, errors = insert(paths, "ch01", detail, fragment, None)
    assert not errors and html.count(point["fallback"]) == 1
    page = paths.page_path("ch01")
    write_text(page, '<meta charset="utf-8">' + html)
    assert not quality.measure(paths, "ch01", detail, renderer, save=True)
    report = json.loads((paths.write_dir / "measurements/ch01.json").read_text())
    if legacy:
        assert html.index("learn-1-1-1") < html.index("lesson-diagram")
        assert "learn-1-1-1" not in report["observations"]
    else:
        assert [v["action"] for v in report["observations"]["learn-1-1-1"]] == ["static", "paper"]
    page.write_text(page.read_text().replace("<details", "<p>先出し</p><details", 1))
    assert quality.measure(paths, "ch01", detail, renderer, release=True)
    rebuilt, errors = insert(paths, "ch01", detail, fragment, None)
    assert not errors and rebuilt == html
    write_text(page, '<meta charset="utf-8">' + rebuilt)
    assert not quality.measure(paths, "ch01", detail, renderer, release=True)


def test_legacy_diagram_uses_steps_instead_of_author_instructions(tmp_path):
    from evertome.generation.application.site.lessons import diagram
    from evertome.generation.domain.design import Diagram

    paths = lesson(tmp_path, svg=SVG).paths
    spec = Diagram(
        labels=["温度を測る", "時刻とともに記録"], description="手順を矢印でつないだ図を描くこと"
    )
    html = diagram(paths, "old", spec)
    title = ElementTree.parse(paths.images_dir / "old.svg").getroot()[0].text
    assert "描くこと" not in html and "描くこと" not in title
    assert all(step in title for step in spec.labels)
    assert f'alt="{title}"' in html and f"<figcaption>{title}</figcaption>" in html


def test_manuscript_choices_even_when_they_disagree():
    from evertome.generation.application.site.lessons import practice_problems

    detail, intro, marker = weather()
    for copy in ["選択肢：ぬれる／凍る", "A. ぬれる　B. 凍る", "①雨天　②晴天", "ぬれる / 乾く"]:
        errors = practice_problems(detail, intro.replace("します。", "します。" + copy) + marker)
        assert any("選択肢" in e for e in errors), copy
    assert not practice_problems(
        detail, intro.replace("します。", "します。選択肢の違いを考えます。") + marker
    )


def test_meaningful_figure_text_survives_even_if_it_mentions_the_diagram(tmp_path):
    from evertome.generation.application.site.lessons import diagram
    from evertome.generation.domain.design import Diagram

    paths = lesson(tmp_path, svg=SVG).paths
    description = "この図は、矢印で水が移動する向きを示す。"
    html = diagram(paths, "flow", Diagram(labels=["上流", "下流"], description=description))
    assert f'alt="{description}"' in html and f"<figcaption>{description}</figcaption>" in html


def test_same_question_in_two_explanations_is_judged_with_its_conditions(tmp_path):
    from copy import deepcopy

    from evertome.generation.application.site.lessons import insert
    from evertome.generation.domain.layout import BookPaths

    detail, _, _ = weather()
    first = detail["sections"][0]["points"][0]
    for trial in first["practice"]["trials"]:
        trial["question"] = "回数は何回ですか。"
    second = deepcopy(first)
    detail["sections"][0]["points"].append(second)
    body = "<h2>1.1　気象</h2>" + "".join(
        f"<p>空を観察します。</p><!--material:1.1:{i}:compare-->" for i in (1, 2)
    )
    _, problems = insert(BookPaths(tmp_path), "ch01", detail, body, None)
    assert any("重複" in problem for problem in problems)
    for trial in second["practice"]["trials"]:
        trial["condition"] += "（件数は2倍）"
    _, problems = insert(BookPaths(tmp_path), "ch01", detail, body, None)
    assert problems == []


def test_diagram_breaks_lines_between_words(tmp_path):
    from evertome.generation.application.site.lessons import wrapped

    text = "先頭から数えて次の場所は 1024 番地 + 5 × 8 バイト。O(log n) になる"
    lines = wrapped(text)
    assert "".join(lines).replace(" ", "") == text.replace(" ", "")
    assert any("1024" in line for line in lines) and any("O(log" in line for line in lines)
    assert not any(line[0] in "、。）" for line in lines)
    assert wrapped("短い文") == ["短い文"]
    assert "".join(wrapped("a" * 60)) == "a" * 60 and max(map(len, wrapped("a" * 60))) <= 24


def test_diagram_keeps_a_formula_on_one_line():
    from evertome.generation.application.site.lessons import wrapped

    lines = wrapped("先頭の場所に足す（1000 + 24 = 1024）")
    assert "（1000 + 24 = 1024）" in lines
    assert "（3 × 8 = 24）" in wrapped("3 番の手前にある量を求める（3 × 8 = 24）")
    long = "a + b + c + d + e + f + g + h + i + j = k"
    assert "".join(wrapped(long)).replace(" ", "") == long.replace(" ", "")
    assert all(len(line) <= 24 for line in wrapped(long))
