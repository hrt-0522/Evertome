"""使い方（src/evertome/manual/）に、画面の全部が書いてあるか（#485）。

画面にページやボタンを足したのに使い方を書き忘れると、人もチャット欄のエージェントも、その操作を
知らないままになる。そこで、画面のソースから次を取り出し、使い方に書いてあるかを確かめる。

- 画面の URL（routes.tsx）が、全部「画面ごとの部品」（reference/screens.md）にあるか
- 押せるもの（ボタン・リンク・タブなど）の言葉が、全部どこかのページにあるか
- 場所の名前（左のメニュー・タブの英語）が、全部「画面の言葉」（reference/ui-labels.md）にあるか
- 「画面の言葉」の日本語と英語の組が、画面の辞書（ja.ts・en.ts）と同じか
- 使い方のページが全部、トップ（index.md）からたどれ、ページの中のリンクが切れていないか
"""

import re
from pathlib import Path

import pytest
from web_sources import controls, place_names, read_dictionary, screen_paths

REPOSITORY = Path(__file__).resolve().parents[2]
MANUAL_DIR = REPOSITORY / "src" / "evertome" / "manual"

# 押せるものの言葉のうち、使い方に書かなくてよいもの（読み上げ用の名前・押している最中の短い表示）。
# 足すときは、なぜ書かなくてよいかを添える。
NOT_DOCUMENTED = {
    "chat.listSeparator": "区切りの読点",
    "intake.valueSeparator": "区切りの読点",
    "versions.loading": "読んでいる最中の表示",
    "versions.sending": "送っている最中の表示",
    "chapters.loadingMore": "読んでいる最中の表示",
    "traces.loadingMore": "読んでいる最中の表示",
    "login.verifying": "確かめている最中の表示",
    "login.saving": "保存している最中の表示",
    "run.tabs": "タブの並びの読み上げ用の名前",
    "chapter.tabs": "タブの並びの読み上げ用の名前",
    "session.section": "欄の読み上げ用の名前",
    "shell.navigation": "メニューの読み上げ用の名前",
    "shell.breadcrumbs": "パンくずの読み上げ用の名前",
    "loop.phases": "フェーズの帯の読み上げ用の名前",
    "loop.phasesDetail": "詳しい図の読み上げ用の名前",
    "bookConsole.kpis": "数字の欄の読み上げ用の名前",
    "bookConsole.chaptersBar": "内訳の帯の読み上げ用の名前",
    "platformSummary.kpis": "基盤の数字の欄の読み上げ用の名前",
    "span.list": "スパンの木の読み上げ用の名前",
    "span.expand": "開け閉めの矢印の読み上げ用の名前",
    "span.collapse": "開け閉めの矢印の読み上げ用の名前",
    "resources.removeNamed": "「×」の読み上げ用の名前",
    "revise.askTitle": "「チャットで相談する」に重ねたときの説明",
    "shell.signOutHint": "「Sign out」に重ねたときの説明",
    "login.verifyHint": "「確かめる」に重ねたときの説明",
    "change.partialHint": "「一部を直す」に重ねたときの説明",
    "evaluation.target": "「採点するもの」の選択の読み上げ用の名前",
}


def manual_pages() -> dict[Path, str]:
    return {path: path.read_text(encoding="utf-8") for path in sorted(MANUAL_DIR.rglob("*.md"))}


@pytest.fixture(scope="module")
def pages() -> dict[Path, str]:
    return manual_pages()


@pytest.fixture(scope="module")
def manual_text(pages: dict[Path, str]) -> str:
    return re.sub(r"\s+", " ", "\n".join(pages.values()))


def test_every_screen_path_is_in_the_screen_reference():
    screens = (MANUAL_DIR / "reference" / "screens.md").read_text(encoding="utf-8")
    paths = screen_paths()
    assert len(paths) > 15, f"画面の URL の取り出し方が壊れている：{paths}"
    missing = [path for path in paths if f"`{path}`" not in screens and path != "/"]
    assert not missing, "reference/screens.md にない画面：\n" + "\n".join(missing)


def test_every_control_label_is_documented(manual_text: str):
    dictionary = read_dictionary("ja")
    found = controls()
    assert len(found) > 150, "押せるものの取り出し方が壊れている"
    missing = []
    for control in found:
        if control.key in NOT_DOCUMENTED:
            continue
        assert control.key in dictionary, f"{control.component} の鍵 {control.key} が辞書にない"
        pieces = [piece.strip() for piece in re.split(r"\{\{\w+\}\}", dictionary[control.key])]
        if not all(re.sub(r"\s+", " ", piece) in manual_text for piece in pieces if piece):
            missing.append(f"{control.component}：{control.key}「{dictionary[control.key]}」")
    assert not missing, "使い方に書いていない、押せるものの言葉：\n" + "\n".join(missing)


def test_not_documented_keys_still_exist():
    dictionary = read_dictionary("ja")
    gone = [key for key in NOT_DOCUMENTED if key not in dictionary]
    assert not gone, f"もう辞書にない鍵が NOT_DOCUMENTED に残っている：{gone}"


def test_every_place_name_is_in_the_label_table():
    labels = (MANUAL_DIR / "reference" / "ui-labels.md").read_text(encoding="utf-8")
    listed = set(re.findall(r"^\| ([A-Z][\w ]+?) \|", labels, re.MULTILINE))
    missing = [name for name in place_names() if name not in listed and name != "Menu"]
    assert not missing, f"reference/ui-labels.md の場所の名前の表にない：{missing}"


def test_label_pairs_match_the_dictionaries():
    japanese = read_dictionary("ja")
    english = read_dictionary("en")
    pairs = {(japanese[key], english[key]) for key in japanese if key in english}
    labels = (MANUAL_DIR / "reference" / "ui-labels.md").read_text(encoding="utf-8")
    table = labels.split("## ボタンと欄", 1)[1]
    rows = re.findall(r"^\| (.+?) \| (.+?) \|$", table, re.MULTILINE)
    rows = [row for row in rows if row != ("日本語", "English") and not row[0].startswith("---")]
    assert len(rows) > 50
    wrong = [f"{ja} | {en}" for ja, en in rows if (ja, en) not in pairs]
    assert not wrong, "画面の辞書と合わない組：\n" + "\n".join(wrong)


def test_every_page_is_reachable_from_the_index(pages: dict[Path, str]):
    reached: set[Path] = set()
    queue = [MANUAL_DIR / "index.md"]
    while queue:
        page = queue.pop()
        if page in reached:
            continue
        reached.add(page)
        for target in re.findall(r"\]\(([^)#\s]+\.md)(?:#[^)]*)?\)", pages[page]):
            queue.append((page.parent / target).resolve())
    unreachable = [str(path.relative_to(MANUAL_DIR)) for path in pages if path not in reached]
    assert not unreachable, f"index.md からたどれないページ：{unreachable}"


def test_links_between_pages_resolve(pages: dict[Path, str]):
    broken = []
    for page, text in pages.items():
        for target in re.findall(r"\]\(([^)#\s:]+)(?:#[^)]*)?\)", text):
            if not (page.parent / target).resolve().exists():
                broken.append(f"{page.relative_to(MANUAL_DIR)} → {target}")
    assert not broken, "リンク先がない：\n" + "\n".join(broken)
