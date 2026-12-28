"""動く図が章のページに載り、読者の画面で計算どおりに動くこと。"""

import json

import pytest
from lesson_fixtures import lesson
from playwright.sync_api import sync_playwright
from stage_examples import EXAMPLES
from tools import needs_tools

from evertome.generation.adapters.rendering.browser import BrowserRenderer
from evertome.generation.application.checks import machine_check
from evertome.generation.application.site import quality
from evertome.generation.application.site.rebuild import build_site_from_sources

pytestmark = needs_tools("chromium")


def with_stages(tmp_path, *specs):
    """1 つの節に動く図を並べた、組み立て済みの本。"""
    services = lesson(tmp_path, stage=specs[0])
    paths = services.paths
    path = paths.design_dir / "v001.json"
    design = json.loads(path.read_text())
    section = design["parts"][0]["chapters"][0]["sections"][0]
    section["points"] = [{**section["points"][0], "stage": spec} for spec in specs]
    path.write_text(json.dumps(design))
    draft = paths.draft_path("ch01")
    more = "".join(f"<p>次の例。</p><!--material:1.1:{i}-->" for i in range(2, len(specs) + 1))
    draft.write_text(draft.read_text() + more)
    assert build_site_from_sources(services) == []
    return services, design["parts"][0]["chapters"][0]


def test_every_example_moves_as_calculated(tmp_path):
    services, detail = with_stages(tmp_path, *EXAMPLES.values())
    renderer = BrowserRenderer()
    assert quality.measure_stages(services.paths, "ch01", detail, renderer, save=True) == []
    pictures = quality.stage_pictures(services.paths, "ch01")
    for index in range(1, len(EXAMPLES) + 1):
        assert list(pictures.glob(f"stage-1-1-{index}-*.png"))


def test_wrong_page_goes_back_to_assembly(tmp_path):
    services, detail = with_stages(tmp_path, EXAMPLES["binary_search"])
    page = services.paths.page_path("ch01")
    page.write_text(page.read_text().replace("を比べる", "を並べる"))
    (first, *_) = quality.measure_stages(services.paths, "ch01", detail, BrowserRenderer())
    assert first.startswith("教材 ch01 【組立】動く図の表示が計算したコマと違う")


def test_crowded_picture_goes_back_to_design(tmp_path):
    spec = dict(
        title="長い名前",
        description="つながりを見てください。",
        source="""
names = {i: "とても長い名前の頂点" + str(i) for i in range(6)}
place = {i: [i * 0.1, 0] for i in range(6)}
step("はじめ", network("図", names, [], place=place))
step("おわり", network("図", names, [[0, 1]], place=place))
""",
    )
    services, detail = with_stages(tmp_path, spec)
    problems = quality.measure_stages(services.paths, "ch01", detail, BrowserRenderer())
    assert any(p.startswith("教材 ch01 【設計】動く図の重なる文字") for p in problems)


def test_reader_moves_it_and_can_read_without_script(tmp_path):
    services, _ = with_stages(tmp_path, EXAMPLES["insertion_sort"])
    page_url = services.paths.page_path("ch01").as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport=dict(width=390, height=900))
        page.goto(page_url)
        stage = page.locator(".stage")
        assert stage.locator(".item").count() == 6
        knob = stage.get_by_label("データの数")
        knob.focus()
        page.keyboard.press("ArrowRight")
        assert stage.locator(".item").count() == 8
        assert knob.get_attribute("aria-valuetext") == "8個"
        before = stage.locator(".stage-note").inner_text()
        stage.get_by_role("button", name="進む").click()
        assert stage.locator(".stage-note").inner_text() != before
        stage.get_by_role("button", name="再生").click()
        assert stage.get_by_role("button", name="止める").is_visible()
        plain = browser.new_page(java_script_enabled=False)
        plain.goto(page_url)
        plain.get_by_text("手順を文章で読む").click()
        assert plain.get_by_text("すべて並んだ").is_visible()
        browser.close()


def test_program_stays_out_of_the_page(tmp_path):
    services, _ = with_stages(tmp_path, EXAMPLES["insertion_sort"])
    html = services.paths.page_path("ch01").read_text()
    assert "shuffled(" not in html and html.count("stage.js") == 1


def test_broken_stage_stops_the_page(tmp_path):
    services = lesson(tmp_path, stage={**EXAMPLES["parabola"], "source": "step(1)"})
    assert any("動く図" in p or "1 行目" in p for p in build_site_from_sources(services))


@pytest.mark.parametrize("name", ["search_tree"])
def test_machine_check_measures_stages(tmp_path, name):
    services, _ = with_stages(tmp_path, EXAMPLES[name])
    assert machine_check(services, "ch01") == []
