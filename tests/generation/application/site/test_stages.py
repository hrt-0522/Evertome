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
from evertome.generation.application.site.stages import payload
from evertome.generation.domain.stage import Stage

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


NARROW = dict(
    title="順に見る",
    description="いま見ている所を見てください。",
    controls=[dict(name="n", label="個数", values=[4, 20], unit="個")],
    legend=[dict(role="now", meaning="いま見る値")],
    source="""
step("はじめ", row("列", list(range(100, 100 + n))))
for i in range(n):
    step(f"{i} 番を見る", row("列", list(range(100, 100 + n)), mark={i: "now"},
         at={"i": i} if i % 2 else {}))
step("グラフ", chart("線", {"y": [(i, i * i) for i in range(n)]},
     {"点あ": (3, 9), "点い": (3, 9), "点う": (3, 9.1)}, "x", "y"),
     table("表", [[16384, "O(log n)", 128]] * 2, columns=["値", "書き方", "別の値"]))
""",
)


def test_narrow_screen_follows_the_current_place(tmp_path):
    services, detail = with_stages(tmp_path, NARROW)
    # 同じ座標の点の名札も重ならない（幅 320 と 900 で測る）
    assert quality.measure_stages(services.paths, "ch01", detail, BrowserRenderer()) == []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport=dict(width=390, height=900), reduced_motion="reduce")
        page.goto(services.paths.page_path("ch01").as_uri())
        stage = page.locator(".stage")
        stage.get_by_label("個数").fill("1")
        assert "20個" in stage.locator("summary").inner_text()
        assert stage.locator("details li").count() == 22
        button = stage.get_by_role("button", name="進む")
        tops = set()
        for _ in range(20):
            button.click()
            tops.add(round(button.bounding_box()["y"]))
            area = stage.locator(".stage-scroll").bounding_box()
            now = stage.locator(".item.now").bounding_box()
            assert area["x"] - 1 <= now["x"] and now["x"] + now["width"] <= (
                area["x"] + area["width"] + 1
            )
        assert len(tops) == 1  # 名札が出入りしても、ボタンは動かない
        button.click()
        picture = stage.locator("svg[role=img]")
        assert picture.evaluate("s => s.parentElement.scrollWidth <= s.parentElement.clientWidth")
        scale = picture.evaluate("s => s.getBoundingClientRect().width / s.viewBox.baseVal.width")
        assert scale == pytest.approx(1, abs=0.02)
        for cell in stage.locator("tbody td").all():
            assert (
                cell.evaluate(
                    "c => { const r = document.createRange(); r.selectNodeContents(c);"
                    " return r.getClientRects().length; }"
                )
                == 1
            )
        browser.close()


def test_narrow_screen_can_show_the_whole_picture(tmp_path):
    """枠より大きい図だけに、全体を見るボタンを出す。文字の大きさは、押すまで変えない。"""
    services, _ = with_stages(tmp_path, NARROW)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport=dict(width=390, height=900), reduced_motion="reduce")
        page.goto(services.paths.page_path("ch01").as_uri())
        stage = page.locator(".stage")
        button = stage.get_by_role("button", name="全体を見る")
        assert not button.count()  # 4 個なら枠に収まる
        stage.get_by_label("個数").fill("1")
        area = stage.locator(".stage-scroll")
        hidden = "a => a.scrollWidth > a.clientWidth + 1"
        assert area.evaluate(hidden)
        button.click()
        assert not area.evaluate(hidden)
        stage.get_by_role("button", name="進む").click()
        assert not area.evaluate(hidden)  # 手順を進めても、選んだ大きさのまま
        stage.get_by_role("button", name="大きく見る").click()
        assert area.evaluate(hidden)
        page.set_viewport_size(dict(width=1600, height=900))
        page.wait_for_timeout(200)
        shown = stage.locator(".stage-whole").evaluate("b => !b.hidden")
        assert shown == area.evaluate(hidden)
        browser.close()


@pytest.mark.parametrize("role", ["new", "compare"])
def test_narrow_screen_follows_other_marks(tmp_path, role):
    spec = dict(
        title="後ろを見る",
        description="後ろに入る値を見てください。",
        controls=[],
        legend=[dict(role=role, meaning="注目")],
        source=f"""
step("はじめ", row("列", list(range(100, 120))))
step("後ろ", row("列", list(range(100, 120)), mark={{18: "{role}"}}))
""",
    )
    services, _ = with_stages(tmp_path, spec)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport=dict(width=390, height=900), reduced_motion="reduce")
        page.goto(services.paths.page_path("ch01").as_uri())
        page.get_by_role("button", name="進む").click()
        area = page.locator(".stage-scroll").bounding_box()
        marked = page.locator(f".item.{role}").bounding_box()
        assert marked["x"] + marked["width"] <= area["x"] + area["width"] + 1
        browser.close()


@needs_tools("chromium", "tailwind")
def test_long_words_do_not_push_the_page_sideways(tmp_path):
    services, _ = with_stages(tmp_path, EXAMPLES["binary_search"])
    paths = services.paths
    draft = paths.draft_path("ch01")
    long = "https://docs.example.org/" + "very/long/path/" * 12
    cells = "".join(f"<td>長い見出し{i}</td><td>{2**40}</td>" for i in range(5))
    draft.write_text(
        draft.read_text() + f"<p>資料は {long} にある。</p><ul><li><code>{long}</code></li></ul>"
        f"<table><tr>{cells}</tr></table>"
    )
    assert build_site_from_sources(services) == []
    assert BrowserRenderer().build_stylesheet(paths) == []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport=dict(width=390, height=900))
        page.goto(paths.page_path("ch01").as_uri())
        assert page.evaluate("document.documentElement.scrollWidth") <= 390
        lines = page.locator("main td", has_text=str(2**40)).first.evaluate(
            "c => { const r = document.createRange(); r.selectNodeContents(c);"
            " return r.getClientRects().length; }"
        )
        assert lines == 1  # 数は折らずに、表だけを横に送る
        browser.close()


def test_a_button_never_picks_the_answer_itself():
    """答えがつまみの値そのものなら、条件に合わせるボタンが答えになる。"""
    control = dict(name="place", label="置く位置", values=[1, 3, 5], start=0)
    spec = dict(
        title="挿入",
        description="ずれる数を見てください。",
        controls=[control],
        source="step('ずらす', row('列', [place]), values={'位置': place, 'ずれ': 9 - place})",
        legend=[],
        answers=[
            dict(trial=0, settings=[3], value="ずれ"),
            dict(trial=1, settings=[5], value="位置"),
        ],
    )
    assert [name for name, _ in payload(Stage(**spec))["presets"]] == ["問1の条件にする"]


@pytest.mark.parametrize(
    "asked, kept",
    [
        ("値を 7 個、小さい順に入れる。高さは？", True),
        ("値を小さい順に入れる。高さが 17 にならないのは？", False),
    ],
)
def test_a_condition_the_question_states_keeps_its_button(asked, kept):
    """答えと同じ数でも、問題文に書いた条件ならボタンは答えを教えない。"""
    spec = Stage(
        title="木の高さ",
        description="段の数を見てください。",
        controls=[dict(name="count", label="値の個数", values=[3, 7], start=0)],
        source="step('入れる', row('列', [count]), values={'高さ': count})",
        legend=[],
        answers=[dict(trial=0, settings=[7], value="高さ")],
    )
    assert bool(payload(spec, [asked])["presets"]) is kept
