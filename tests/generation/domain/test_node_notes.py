"""ノードの結果のメモと章のメモを、言い方の code と値で残す（#470、ADR 0083）。

英語は画面の辞書 clients/web/src/i18n/locales/notes.en.json が code で引く。
言い方を足したら辞書にも足す。
"""

import json
import re
from pathlib import Path

import pytest

from evertome.generation.domain.node_notes import NOTES, WORDS, from_stored, note, noted

ROOT = Path(__file__).parents[3]
DICTIONARY = ROOT / "clients/web/src/i18n/locales/notes.en.json"
JAPANESE = re.compile(r"[぀-ヿ㐀-鿿！-｠]")
PLACEHOLDER = re.compile(r"\{(\w+)\}")


@pytest.fixture(scope="module")
def english() -> dict:
    return json.loads(DICTIONARY.read_text(encoding="utf-8"))


def test_text_fills_values_lists_words_and_nested_notes():
    waiting = note("write_waiting", chapters=["ch02", "ch03"])
    picked = note("write_picked", chapter="ch01", title="はじめに", attempt=2, waiting=waiting)
    assert picked.text() == "ch01 はじめに（2 回目の試行）（素材待ちで後回し：ch02、ch03）"
    failed = note("write_recorded_failed", chapter="ch01", chapter_status="needs_human", reason="x")
    assert failed.text() == "ch01 → 要確認（x）"
    assert note("write_none_left", waiting="").text() == "これからの章はない"


def test_noted_keeps_code_and_values_for_the_screen():
    result = noted(
        "revise_fixed",
        item="R-001",
        ledger=note(
            "revise_ledger",
            added=1,
            conflicts=0,
            triage=note("triage", approved=1, rejected=0, replaced=""),
            items=0,
        ),
    )
    assert result["note"].startswith("R-001 → 直した（台帳の候補 1 件")
    assert result["note_code"] == "revise_fixed"
    assert result["note_values"]["ledger"]["code"] == "revise_ledger"
    assert result["note_values"]["ledger"]["values"]["triage"]["code"] == "triage"
    json.dumps(result["note_values"])  # 記録に残せる形


def test_stored_note_comes_back():
    original = note("write_waiting", chapters=["ch02"])
    nested = note("write_none_left", waiting=original)
    assert from_stored(nested.stored()) == nested
    assert from_stored({"code": "nothing", "values": {}}) is None
    assert from_stored(None) is None


def test_unknown_code_is_refused():
    with pytest.raises(KeyError):
        note("nothing")


@pytest.mark.parametrize("code", sorted(NOTES))
def test_every_note_has_english_with_the_same_values(code, english):
    text = english["notes"].get(code)
    assert text, f"{code} の英語がない"
    assert not JAPANESE.search(text), f"{code} の英語に日本語がある：{text}"
    assert set(PLACEHOLDER.findall(text)) == set(PLACEHOLDER.findall(NOTES[code])), code


def test_dictionary_has_no_unknown_notes(english):
    assert set(english["notes"]) == set(NOTES)


def test_every_word_has_english(english):
    for name, words in WORDS.items():
        if name in ("chapter_status", "item_status"):
            continue  # 画面の vocab（chapterStatusName・revisionStatusName）が引く
        assert set(english["words"][name]) == set(words), name
        assert not any(JAPANESE.search(text) for text in english["words"][name].values())


# ノードの結果と章のメモに、日本語の文を直に書いていないか（決まった文は NOTES に置く）
SOURCES = [
    *sorted((ROOT / "src/evertome/generation/application").rglob("*.py")),
    *sorted((ROOT / "src/evertome/generation/adapters").rglob("*.py")),
]
LITERAL_NOTE = re.compile(
    r"(?:\bnote=\s*\(?\s*f?\"|chapter\.note\s*\+?=\s*f?\")[^\"\n]*[぀-ヿ一-鿿]"
)


def test_node_results_do_not_write_japanese_sentences_directly():
    found = [
        f"{path.relative_to(ROOT)}:{number}"
        for path in SOURCES
        if "simulated" not in path.name
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if LITERAL_NOTE.search(line)
    ]
    assert not found, f"決まった文は domain/node_notes.py の NOTES に置く：{found}"
