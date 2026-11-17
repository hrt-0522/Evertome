"""設計資料のサイト（docs/site/）が、今のコードとずれていないか。

- コードから取り出したデータ（data/generated.js）が、今のコードから作り直したものと同じか
- 手で書いた流れ・クラス図・シーケンス図・状態遷移図が指す部品・クラス・状態が、今もあるか
- 状態遷移図の移り方が、コードの決まり（ALLOWED_BY_HUMAN・Literal の状態）と合うか
- ページのリンクと読み込むファイルがあるか、ブラウザで開いて誤りが出ないか
"""

import importlib.util
import json
import re
import typing
from html.parser import HTMLParser
from pathlib import Path

import pytest

from textbook_creator.application.supervisor import Desired
from textbook_creator.domain.book import ChapterStatus
from textbook_creator.domain.ledger import LedgerStatus
from textbook_creator.domain.revisions import ALLOWED_BY_HUMAN
from textbook_creator.domain.revisions import Status as RevisionStatus
from textbook_creator.workflow.runtime.run_store import RunStatus

REPOSITORY = Path(__file__).resolve().parents[2]
SITE = REPOSITORY / "docs" / "site"
PAGES = sorted(SITE.glob("*.html"))


def load_data(name: str, key: str) -> dict:
    text = (SITE / "data" / name).read_text(encoding="utf-8")
    body = re.split(rf"window\.TC_DOCS\.{key} = ", text, maxsplit=1)[1]
    return json.loads(body.rstrip().rstrip(";"))


@pytest.fixture(scope="module")
def generated() -> dict:
    return load_data("generated.js", "generated")


@pytest.fixture(scope="module")
def architecture() -> dict:
    return load_data("architecture.js", "architecture")


@pytest.fixture(scope="module")
def detailed() -> dict:
    return load_data("detailed.js", "detailed")


def literal_values(alias) -> set[str]:
    return set(typing.get_args(alias))


# ---- コードから取り出したデータ ----


def test_generated_data_matches_the_current_code():
    spec = importlib.util.spec_from_file_location(
        "build_docs_data", REPOSITORY / "scripts" / "build_docs_data.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    expected = module.render(module.build())
    current = (SITE / "data" / "generated.js").read_text(encoding="utf-8")
    assert current == expected, (
        "docs/site/data/generated.js が今のコードと合っていません。"
        "uv run python scripts/build_docs_data.py で書き出し直してください"
    )


# ---- 全体図と流れ ----


def test_components_have_known_columns_unique_places_and_existing_code(architecture):
    columns = {column["id"] for column in architecture["columns"]}
    places = set()
    for component in architecture["components"]:
        assert component["column"] in columns, component["id"]
        place = (component["column"], component["row"])
        assert place not in places, f"{component['id']} が別の部品と重なる"
        places.add(place)
        for path in component["code"]:
            assert (REPOSITORY / path).exists(), f"{component['id']} のコード {path} がない"


def test_flow_steps_connect_existing_components(architecture):
    ids = {component["id"] for component in architecture["components"]}
    flow_ids = set()
    for flow in architecture["flows"]:
        assert flow["id"] not in flow_ids
        flow_ids.add(flow["id"])
        assert flow["steps"], flow["id"]
        for step in flow["steps"]:
            assert step["from"] in ids, (flow["id"], step["from"])
            assert step["to"] in ids, (flow["id"], step["to"])
            assert step["from"] != step["to"], (flow["id"], step["title"])
            assert step["title"] and step["detail"]


# ---- 詳細設計 ----


def test_class_diagrams_draw_existing_classes(detailed, generated):
    for diagram in detailed["classDiagrams"]:
        names = [spec["name"] for spec in diagram["classes"]]
        assert len(names) == len(set(names)), diagram["id"]
        places = [(spec["col"], spec["row"]) for spec in diagram["classes"]]
        assert len(places) == len(set(places)), diagram["id"]
        for name in names:
            assert name in generated["classes"], f"{diagram['id']}：{name}"
        for relation in diagram["relations"]:
            assert relation["from"] in names and relation["to"] in names, relation
            assert relation["type"] in ("implements", "extends", "has", "uses")


def test_implements_and_extends_follow_the_code(detailed, generated):
    """「実装する」は約束の側が Protocol、「継ぐ」は基底に本当にある。"""
    for diagram in detailed["classDiagrams"]:
        for relation in diagram["relations"]:
            source = generated["classes"][relation["from"]]
            target = generated["classes"][relation["to"]]
            if relation["type"] == "implements":
                assert target["kind"] == "protocol", relation
                assert source["kind"] == "class", relation
            if relation["type"] == "extends":
                assert relation["to"] in source["bases"], relation


def test_sequences_use_declared_participants(detailed):
    for sequence in detailed["sequences"]:
        participants = {participant["id"] for participant in sequence["participants"]}
        for message in sequence["messages"]:
            assert message["from"] in participants and message["to"] in participants, message
        for frame in sequence.get("frames", []):
            assert 0 <= frame["from"] <= frame["to"] < len(sequence["messages"]), frame


def state_diagram(detailed, diagram_id: str) -> dict:
    return next(diagram for diagram in detailed["stateDiagrams"] if diagram["id"] == diagram_id)


def test_state_diagrams_reference_their_states(detailed):
    for diagram in detailed["stateDiagrams"]:
        states = {state["id"] for state in diagram["states"]}
        assert diagram["start"] in states
        for transition in diagram["transitions"]:
            assert transition["from"] in states and transition["to"] in states, transition
            assert transition["actor"] in ("human", "loop", "both")


@pytest.mark.parametrize(
    ("diagram_id", "alias"),
    [
        ("chapter", ChapterStatus),
        ("revision", RevisionStatus),
        ("ledger", LedgerStatus),
        ("run", RunStatus),
        ("desired", Desired),
    ],
)
def test_state_diagrams_draw_every_state_in_the_code(detailed, diagram_id, alias):
    diagram = state_diagram(detailed, diagram_id)
    assert {state["id"] for state in diagram["states"]} == literal_values(alias)


def test_revision_moves_by_people_match_allowed_by_human(detailed):
    diagram = state_diagram(detailed, "revision")
    drawn = {
        (transition["from"], transition["to"])
        for transition in diagram["transitions"]
        if transition["actor"] in ("human", "both")
    }
    allowed = {(before, after) for before, afters in ALLOWED_BY_HUMAN.items() for after in afters}
    assert drawn == allowed


# ---- ページ ----


class LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.targets: list[str] = []

    def handle_starttag(self, tag, attributes):
        for name, value in attributes:
            if name in ("href", "src") and value:
                self.targets.append(value)


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_pages_link_to_files_that_exist(page):
    collector = LinkCollector()
    collector.feed(page.read_text(encoding="utf-8"))
    for target in collector.targets:
        if target.startswith(("http://", "https://", "#", "mailto:")):
            continue
        path = target.split("#", 1)[0]
        assert (page.parent / path).exists(), f"{page.name} の {target} がない"


def chromium_ready() -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    with sync_playwright() as playwright:
        return Path(playwright.chromium.executable_path).exists()


@pytest.mark.skipif(not chromium_ready(), reason="Chromium がまだ入っていない")
def test_every_page_and_diagram_renders_without_errors():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        for html_page in PAGES:
            page.goto(html_page.as_uri())
            page.wait_for_timeout(100)
        # 全体図：どの流れを選んでも、手順の数だけ線が描ける
        page.goto((SITE / "architecture.html").as_uri())
        flows = page.locator(".flow-button")
        for index in range(flows.count()):
            flows.nth(index).click()
            steps = page.locator("#step-list .step").count()
            assert steps > 0
            assert page.locator("svg.wires path.wire").count() == steps
            flows.nth(index).click()
        # 詳細設計：どのタブのどの図も描ける
        page.goto((SITE / "detailed-design.html").as_uri())
        for tab in ("classes", "sequences", "states", "graphs"):
            page.locator(f'.tab[data-tab="{tab}"]').click()
            buttons = page.locator(f"#panel-{tab} .sub-tab")
            assert buttons.count() > 0
            for index in range(buttons.count()):
                buttons.nth(index).click()
                assert page.locator(f"#panel-{tab} .diagram-stage svg").count() == 1
        # 箱をドラッグすると線がついてきて、再読み込みで元に戻る
        page.locator('.tab[data-tab="states"]').click()
        page.locator("#panel-states .sub-tab").nth(1).click()
        edge = page.locator("#panel-states .state-edge").nth(1)
        before = edge.get_attribute("d")
        node = page.locator("#panel-states .state-node").first
        box = node.bounding_box()
        assert box is not None
        center_x = box["x"] + box["width"] / 2
        center_y = box["y"] + box["height"] / 2
        page.mouse.move(center_x, center_y)
        page.mouse.down()
        page.mouse.move(center_x + 80, center_y + 60, steps=5)
        page.mouse.up()
        assert node.get_attribute("transform")
        assert page.locator("#panel-states .state-edge").nth(1).get_attribute("d") != before
        page.reload()
        page.locator('.tab[data-tab="states"]').click()
        page.locator("#panel-states .sub-tab").nth(1).click()
        assert page.locator("#panel-states .state-node").first.get_attribute("transform") is None
        page.locator('.tab[data-tab="modules"]').click()
        assert page.locator("#panel-modules tbody tr").count() > 100
        browser.close()
    assert errors == []


def overlaps(first: dict, second: dict) -> bool:
    return (
        first["x"] < second["x"] + second["width"]
        and second["x"] < first["x"] + first["width"]
        and first["y"] < second["y"] + second["height"]
        and second["y"] < first["y"] + first["height"]
    )


@pytest.mark.skipif(not chromium_ready(), reason="Chromium がまだ入っていない")
def test_sequence_frame_labels_do_not_overlap_message_texts():
    """シーケンス図の枠（opt・loop など）の名前が、メッセージの文字や番号に重ならない（#31）。"""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        page.goto((SITE / "detailed-design.html").as_uri())
        page.locator('.tab[data-tab="sequences"]').click()
        buttons = page.locator("#panel-sequences .sub-tab")
        checked = 0
        for index in range(buttons.count()):
            buttons.nth(index).click()
            boxes = page.evaluate(
                """() => {
                  const svg = document.querySelector('#panel-sequences .diagram-stage svg');
                  const box = (element) => {
                    const rect = element.getBoundingClientRect();
                    return {x: rect.x, y: rect.y, width: rect.width, height: rect.height,
                            text: element.textContent};
                  };
                  return {
                    labels: [...svg.querySelectorAll('.seq-frame-label')].map(box),
                    texts: [...svg.querySelectorAll(
                      '.seq-text, .seq-number, .seq-number-bg')].map(box),
                  };
                }"""
            )
            for label in boxes["labels"]:
                checked += 1
                for text in boxes["texts"]:
                    assert not overlaps(label, text), (
                        f"{buttons.nth(index).inner_text()}：「{label['text']}」と「{text['text']}」が重なる"
                    )
        browser.close()
    assert checked >= 4  # 枠のある図が、少なくとも 4 つの枠を描いている


@pytest.mark.skipif(not chromium_ready(), reason="Chromium がまだ入っていない")
def test_sequence_self_arrow_texts_sit_right_of_the_arrow():
    """自分への矢印（self）の文字は、矢印の線の右に置き、線に重ねない（#35）。"""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 1000})
        page.goto((SITE / "detailed-design.html").as_uri())
        page.locator('.tab[data-tab="sequences"]').click()
        buttons = page.locator("#panel-sequences .sub-tab")
        checked = 0
        for index in range(buttons.count()):
            buttons.nth(index).click()
            pairs = page.evaluate(
                """() => {
                  const svg = document.querySelector('#panel-sequences .diagram-stage svg');
                  return [...svg.querySelectorAll('.seq-message')]
                    .filter((group) => group.querySelector('path.seq-arrow'))
                    .map((group) => {
                      const arrow = group.querySelector('path.seq-arrow').getBoundingClientRect();
                      const text = group.querySelector('.seq-text');
                      return {arrowRight: arrow.right, textLeft: text.getBoundingClientRect().left,
                              text: text.textContent};
                    });
                }"""
            )
            for pair in pairs:
                checked += 1
                assert pair["textLeft"] >= pair["arrowRight"], (
                    f"{buttons.nth(index).inner_text()}：「{pair['text']}」が矢印に重なる"
                )
        browser.close()
    assert checked >= 5
