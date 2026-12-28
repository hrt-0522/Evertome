"""台帳の候補の自動の振り分け：人には聞かず、振り分けで決め切る（#47 の A1）。"""

from pathlib import Path

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application.ledger import triage_candidates
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.ledger import LedgerCandidate, LedgerEntry
from evertome.generation.domain.triage import value_terms


def candidate(subject: str, value: str, avoid: list[str]) -> LedgerCandidate:
    return LedgerCandidate(kind="用語", subject=subject, value=value, avoid=avoid, basis="")


def book_with_text(tmp_path: Path, text: str) -> BookPaths:
    paths = BookPaths(tmp_path)
    draft = paths.manuscript_dir / "ch01" / "draft.html"
    draft.parent.mkdir(parents=True)
    draft.write_text(f"<html><body><p>{text}</p></body></html>", encoding="utf-8")
    paths.figures_dir.mkdir(parents=True, exist_ok=True)
    return paths


def statuses(paths: BookPaths) -> dict[str, tuple[str, str]]:
    return {
        entry.subject: (entry.status, entry.note)
        for entry in open_book(paths.root).ledger.all_entries()
    }


def test_candidates_that_follow_the_book_are_approved_without_asking(tmp_path):
    paths = book_with_text(tmp_path, "ツールを呼ぶ。ツールの結果。ツールを選ぶ。道具。")
    open_book(paths.root).ledger.merge(
        "仕上げ",
        [candidate("tool", "ツール", ["道具"])],  # 多数派（3 対 1）に合わせる
        status="candidate",
    )
    report = triage_candidates(open_book(paths.root))
    assert (len(report.approved), len(report.rejected)) == (1, 0)
    assert all(status == "decided" for status, _ in statuses(paths).values())


def test_finish_adds_wording_only_when_the_book_actually_varies(tmp_path):
    # 出てこない言い方を先回りして禁じる決まりは、合格した章を落とすだけになる
    paths = book_with_text(tmp_path, "評価スイートを使う。計算量は 3 回。")
    ledger = open_book(paths.root).ledger
    ledger.merge(
        "仕上げ",
        [
            candidate("新しい語", "評価スイート", ["評価の組"]),
            candidate("言い方だけ", "list は英字で書く", []),
            candidate("回数", "3 回", []).model_copy(update={"kind": "数値"}),
        ],
        status="candidate",
    )
    # 修正は本文をそろえたあとに候補を出すので、揺れが残っていないのが正しい
    ledger.merge("修正 R001", [candidate("直した語", "直した", ["直してない"])], status="candidate")
    triage_candidates(open_book(paths.root))
    result = statuses(paths)
    assert result["新しい語"][0] == "rejected" and "ぶれていない" in result["新しい語"][1]
    assert result["言い方だけ"][0] == "rejected"
    assert result["回数"][0] == "decided"  # 事実は、出てくる回数では決めない
    assert result["直した語"][0] == "decided"


def test_candidates_against_a_clear_majority_are_rejected_to_keep_the_book(tmp_path):
    # 原稿では「お客様」がはっきり多い（4 対 1）。少数派に寄せる候補は台帳に入れない
    paths = book_with_text(tmp_path, "お客様。" * 4 + "利用者の画面。")
    open_book(paths.root).ledger.merge(
        "仕上げ", [candidate("顧客", "利用者", ["お客様"])], status="candidate"
    )
    report = triage_candidates(open_book(paths.root))
    assert (len(report.approved), len(report.rejected)) == (0, 1)
    status, note = statuses(paths)["顧客"]
    assert status == "rejected" and "「お客様」が 4 回" in note and "「利用者」は 1 回" in note


def test_a_close_count_is_approved_to_unify_the_book(tmp_path):
    # 3 対 2 は両方使われている。決め打ちで統一する（本文をそろえる修正項目ができる）
    paths = book_with_text(tmp_path, "利用者。利用者。利用者。お客様。お客様。")
    open_book(paths.root).ledger.merge(
        "仕上げ", [candidate("顧客", "利用者", ["お客様"])], status="candidate"
    )
    report = triage_candidates(open_book(paths.root))
    assert len(report.approved) == 1
    assert statuses(paths)["顧客"][0] == "decided"


def test_opposite_candidates_used_equally_are_still_decided(tmp_path):
    paths = book_with_text(tmp_path, "やりとり。やりとり。やり取り。やり取り。")
    open_book(paths.root).ledger.merge(
        "仕上げ",
        [
            candidate("やりとり", "やりとり", ["やり取り"]),
            candidate("やり取り", "やり取り", ["やりとり"]),
        ],
        status="candidate",
    )
    triage_candidates(open_book(paths.root))
    result = sorted(status for status, _ in statuses(paths).values())
    assert result == ["decided", "rejected"]  # どちらかに決める。候補のまま残さない


def test_duplicates_and_opposites_are_rejected(tmp_path):
    paths = book_with_text(tmp_path, "やりとり。やりとり。やりとり。やり取り。")
    ledger = open_book(paths.root).ledger
    ledger.save(
        [
            LedgerEntry(
                kind="用語", subject="tool", value="ツール", avoid=[], basis="", decided_in="計画"
            )
        ]
    )
    ledger.merge(
        "仕上げ",
        [
            candidate("tool", "ツール", ["道具"]),  # 決定と同じ決めごと
            candidate("やりとり", "やりとり", ["やり取り"]),
            candidate("やり取り", "やり取り", ["やりとり"]),  # 正反対。原稿で少ないほう
        ],
        status="candidate",
    )
    report = triage_candidates(open_book(paths.root))
    result = statuses(paths)
    assert result["やりとり"][0] == "decided"
    assert result["やり取り"][0] == "rejected" and result["やり取り"][1]
    assert len(report.approved) == 1 and len(report.rejected) >= 1
    assert [
        entry.status
        for entry in open_book(paths.root).ledger.all_entries()
        if entry.subject == "tool"
    ] in (
        ["decided"],  # 台帳に入れるときに重なりを落とした
        ["decided", "rejected"],  # 振り分けで却下した
    )


def test_values_listing_terms_are_counted_term_by_term():
    assert value_terms("許可リスト、拒否リスト（権限の規則とは別）") == ["許可リスト", "拒否リスト"]
    assert value_terms("1 段目・2 段目・3 段目") == ["1 段目", "2 段目", "3 段目"]
    assert value_terms("漢数字で書く（一つ目）。個数は算用数字") is None
    assert value_terms("範囲は「〜」、並列は「・」") is None


def decided(subject: str, value: str, decided_in: str) -> LedgerEntry:
    return LedgerEntry(
        kind="用語", subject=subject, value=value, avoid=[], basis="", decided_in=decided_in
    )


def test_a_machine_decision_against_the_book_is_replaced(tmp_path):
    # 仕上げが少数派の「資格情報」を決定にしていた。原稿の多数派の候補に置き換える
    paths = book_with_text(tmp_path, "認証情報。" * 5 + "資格情報。")
    ledger = open_book(paths.root).ledger
    ledger.save([decided("credentials の訳", "資格情報", "仕上げ")])
    ledger.merge(
        "仕上げ", [candidate("credentials の訳語", "認証情報", ["資格情報"])], status="candidate"
    )
    report = triage_candidates(open_book(paths.root))
    assert len(report.approved) == 1 and len(report.replaced) == 1
    result = statuses(paths)
    assert result["credentials の訳語"][0] == "decided"
    assert (
        result["credentials の訳"][0] == "rejected"
        and "置き換えた" in result["credentials の訳"][1]
    )


def test_a_planned_decision_wins_over_a_conflicting_candidate(tmp_path):
    paths = book_with_text(tmp_path, "認証情報。" * 5 + "資格情報。")
    ledger = open_book(paths.root).ledger
    ledger.save([decided("credentials の訳", "資格情報", "計画")])
    ledger.merge(
        "仕上げ", [candidate("credentials の訳語", "認証情報", ["資格情報"])], status="candidate"
    )
    report = triage_candidates(open_book(paths.root))
    assert not report.replaced and len(report.rejected) == 1
    result = statuses(paths)
    assert result["credentials の訳"][0] == "decided"  # 台帳の決定が正
    assert (
        result["credentials の訳語"][0] == "rejected" and "矛盾" in result["credentials の訳語"][1]
    )


def test_nothing_is_left_as_a_candidate(tmp_path):
    paths = book_with_text(tmp_path, "お客様。" * 4 + "利用者。認証情報。資格情報。")
    ledger = open_book(paths.root).ledger
    ledger.save([decided("credentials の訳", "資格情報", "計画")])
    ledger.merge(
        "仕上げ",
        [
            candidate("顧客", "利用者", ["お客様"]),
            candidate("credentials の訳語", "認証情報", ["資格情報"]),
            candidate("新しい語", "評価スイート", ["評価の組"]),
        ],
        status="candidate",
    )
    triage_candidates(open_book(paths.root))
    assert open_book(paths.root).ledger.candidates() == []


def test_a_decision_whose_value_contains_the_avoided_phrase_conflicts(tmp_path):
    paths = book_with_text(tmp_path, "")
    ledger = open_book(paths.root).ledger
    ledger.save([decided("秘密の呼び方", "資格情報（書き込みの資格情報）", "仕上げ")])
    ledger.merge("仕上げ", [candidate("訳語", "認証情報", ["資格情報"])], status="candidate")
    entry_id = next(entry.id for entry in open_book(paths.root).ledger.candidates())
    assert [conflict.existing.subject for conflict in ledger.conflicts(entry_id)] == [
        "秘密の呼び方"
    ]
