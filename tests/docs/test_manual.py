"""使い方（アプリに同梱した src/evertome/manual/ の下の Markdown）が、今の画面とずれていないか。

チャット欄のエージェントは、この文書を読んで画面のことを答える。画面の言葉が変わったのに
文書が古いままだと、ないボタンを案内してしまう。そこで次を確かめる。

- 「」で囲んだ言葉が、画面のソース（clients/web/src）かサーバーのソースに、そのままあるか
- 内部の値と画面の言葉の対応（reference/values.md）が、コードの対応と同じか
- 写真は、説明の文（代わりの文）が付き、images/ にあり、images/ の写真はどれも使われているか
  （写真は補助。文だけで分かるように書き、写真は scripts/take_manual_photos.py で撮る。ADR 0088）
"""

import re
import typing
from pathlib import Path

import pytest

from evertome.generation.domain.revisions import SOURCE_LABELS, STATUS_LABELS
from evertome.workflow.runtime.run_store import RunStatus

REPOSITORY = Path(__file__).resolve().parents[2]
MANUAL_DIR = REPOSITORY / "src" / "evertome" / "manual"
VALUES = MANUAL_DIR / "reference" / "values.md"
SOURCE_FOLDERS = [REPOSITORY / "clients" / "web" / "src", REPOSITORY / "src" / "evertome"]
SOURCE_SUFFIXES = {".ts", ".tsx", ".py"}

# 画面の札（clients/web/src/components/ui/Badge.tsx）。実行の状態の値と画面の言葉
RUN_STATUS_LABELS = {
    "running": "実行中",
    "waiting": "上限待ち",
    "paused": "一時停止",
    "completed": "完了",
    "stopped": "停止",
    "failed": "失敗",
}


def outer_quotes(text: str) -> list[str]:
    """いちばん外側の「」の中身を、出てくる順に返す（入れ子の「」は外側に含めたまま）。"""
    phrases: list[str] = []
    depth = 0
    start = 0
    for index, character in enumerate(text):
        if character == "「":
            if depth == 0:
                start = index + 1
            depth += 1
        elif character == "」" and depth:
            depth -= 1
            if depth == 0:
                phrases.append(text[start:index])
    return phrases


def collapse_spaces(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def source_text() -> str:
    """画面とサーバーのソースを 1 つの文字列にする。

    JSX の折り返しと Python の文字列の継ぎ目（"…" "…"）は、画面では 1 つの文になるので、
    空白の続きを 1 つにまとめ、継ぎ目の引用符を取ってからつなぐ。
    """
    contents = [
        path.read_text(encoding="utf-8")
        for folder in SOURCE_FOLDERS
        for path in sorted(folder.rglob("*"))
        if path.suffix in SOURCE_SUFFIXES and path.is_file()
    ]
    joined = "\n".join(contents)
    joined = re.sub(r"\"\s+\"", "", joined)
    joined = joined.replace('{" "}', " ")
    return collapse_spaces(joined)


@pytest.fixture(scope="module")
def manual() -> str:
    """使い方の全部のページを 1 つにつないだもの。"""
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(MANUAL_DIR.rglob("*.md")))


@pytest.fixture(scope="module")
def sources() -> str:
    return source_text()


def values_table() -> str:
    """内部の値と画面の言葉の表（reference/values.md の最初の節）。"""
    text = VALUES.read_text(encoding="utf-8")
    return text.split("## 内部の値と画面の言葉", 1)[1].split("\n## ", 1)[0]


def test_outer_quotes_keeps_nested_quotes() -> None:
    assert outer_quotes("「a「b」c」と「d」") == ["a「b」c", "d"]


def test_quoted_phrases_exist_in_sources(manual: str, sources: str) -> None:
    # 中身のない「」は、書き方の説明（「」で囲んだ言葉は…）に出てくるだけなので除く
    phrases = [phrase for phrase in dict.fromkeys(outer_quotes(manual)) if phrase.strip()]
    assert len(phrases) > 200, "「」の言葉が少なすぎる（取り出し方が壊れている）"
    missing = [phrase for phrase in phrases if collapse_spaces(phrase) not in sources]
    problem = "画面のソースにない言葉（画面が変わったか、書き間違い）："
    assert not missing, problem + "\n" + "\n".join(missing)


def test_quotes_are_balanced(manual: str) -> None:
    assert manual.count("「") == manual.count("」")


IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")


def manual_images() -> list[tuple[Path, str, Path]]:
    """使い方の写真（書いたページ、説明の文、写真の場所）。"""
    found = []
    for page in sorted(MANUAL_DIR.rglob("*.md")):
        for alt, target in IMAGE.findall(page.read_text(encoding="utf-8")):
            found.append((page, alt, (page.parent / target).resolve()))
    return found


def test_manual_images_have_text_and_exist() -> None:
    images = manual_images()
    assert images, "写真の取り出し方が壊れている"
    for page, alt, path in images:
        where = page.relative_to(MANUAL_DIR)
        assert len(alt) >= 10, f"{where}：写真に、何が写っているかの文を付ける（{path.name}）"
        assert "「" not in alt, f"{where}：写真の説明の文に「」を使わない（{path.name}）"
        assert path.is_file(), f"{where}：写真がない（{path.name}）"
        assert path.is_relative_to(MANUAL_DIR / "images"), f"{where}：写真は images/ に置く"


def test_every_manual_photo_is_used() -> None:
    used = {path for _, _, path in manual_images()}
    unused = [p.name for p in (MANUAL_DIR / "images").glob("*.png") if p.resolve() not in used]
    assert not unused, f"どのページにも使われていない写真（消すか、ページに貼る）：{unused}"


def test_readme_photo_is_a_manual_photo() -> None:
    readme = (REPOSITORY / "README.md").read_text(encoding="utf-8")
    targets = [target for _, target in IMAGE.findall(readme)]
    assert targets, "README の先頭の写真がない"
    for target in targets:
        assert target.startswith("src/evertome/manual/images/"), target
        assert (REPOSITORY / target).is_file(), target


def test_run_status_labels_match_badge() -> None:
    """画面の実行の状態の名前は日本語の辞書（ja.ts の runStatus）が正本（#435）。"""
    assert set(RUN_STATUS_LABELS) == set(typing.get_args(RunStatus))
    dictionary = (REPOSITORY / "clients/web/src/i18n/locales/ja.ts").read_text(encoding="utf-8")
    block = re.search(r"\n  runStatus: \{(.*?)\n  \}", dictionary, re.DOTALL)
    assert block, "ja.ts に runStatus がない"
    written = dict(re.findall(r'(\w+): "([^"]+)"', block.group(1)))
    assert written == RUN_STATUS_LABELS


@pytest.mark.parametrize(
    ("row_name", "labels"),
    [
        ("実行の状態", RUN_STATUS_LABELS),
        ("修正項目の状態", STATUS_LABELS),
        ("修正項目の出どころ", SOURCE_LABELS),
    ],
)
def test_value_mapping_matches_code(row_name: str, labels: dict[str, str]) -> None:
    rows = [line for line in values_table().splitlines() if line.startswith(f"| {row_name}")]
    assert len(rows) == 1, f"reference/values.md に「{row_name}」の行がない"
    written = dict(re.findall(r"([a-z_]+) →「([^」]+)」", rows[0]))
    assert written == labels


def test_no_description_of_removed_polling(manual: str) -> None:
    """数秒おきの問い合わせは #150 でなくした。画面と使い方に説明が残っていないこと（#361）。"""
    removed = ["秒ごとに読み直します", "読み直す間隔は"]
    leftovers = [phrase for phrase in removed if phrase in manual or phrase in source_text()]
    assert not leftovers, f"なくした問い合わせの説明が残っている：{leftovers}"
