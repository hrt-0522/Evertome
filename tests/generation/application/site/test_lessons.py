import json
import shutil
from datetime import UTC, datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from xml.etree import ElementTree

import pytest
from book_fixtures import write_text, write_two_chapter_book
from playwright.sync_api import sync_playwright
from tools import needs_tools

from evertome.contracts.delivery import ReleaseBook, ReleaseMetadata, build_release, extract_release
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.library import Library
from evertome.generation.application.checks import machine_check
from evertome.generation.application.site.rebuild import build_site_from_sources

SVG = dict(labels=["学習率を決める" * 10, "勾配を計算", "値を更新"], description="更新の順序")


def lesson(tmp_path, **templates):
    book = Library(tmp_path / "books").create("勾配降下", simulate=True)
    paths = write_two_chapter_book(book.root)
    path = paths.design_dir / "v001.json"
    design = json.loads(path.read_text())
    design["outline"]["parts"][0]["chapters"].pop()
    paths.references_path("ch02").unlink()
    point = dict(
        topic="更新",
        goal="学習率の影響を理解",
        reason="数値を比較",
        fallback="表で比較",
        kinds=list(templates),
        **templates,
    )
    section = dict(id="1.1", title="勾配降下", points=[point])
    chapter = dict(chapter_id="ch01", sections=[section], acceptance=["更新式を説明"])
    design["parts"] = [dict(part_id="p1", chapters=[chapter])]
    path.write_text(json.dumps(design))
    write_text(
        paths.draft_path("ch01"),
        "<h2>1.1　勾配降下</h2><p>損失 x² の勾配は 2x。学習率を掛けて引きます{{DOC}}。</p>"
        "<!--material:1.1:1-->",
    )
    return open_book(book.root)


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
        ("print(1 // 0)", "エラー"),
        ("fetch(document.cookie)", "エラー"),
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
