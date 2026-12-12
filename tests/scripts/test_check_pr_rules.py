"""PR が Issue につながっているかの検査（scripts/check_pr_rules.py。#116）。"""

import importlib.util
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "check_pr_rules", REPOSITORY / "scripts" / "check_pr_rules.py"
)
assert spec and spec.loader
rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rules)


def test_a_linked_pull_request_has_no_problems():
    problems, number = rules.link_problems("docs/111-history-and-adr", "本文\n\nCloses #111\n")
    assert problems == [] and number == 111


def test_fixes_and_resolves_also_close_issues():
    assert rules.closing_issue_numbers("Fixes #3 and resolves #4, closed #5") == {3, 4, 5}


def test_a_branch_without_an_issue_number_is_a_problem():
    problems, number = rules.link_problems("feature/roles-page", "Closes #4")
    assert number is None
    assert any("ブランチ名" in problem for problem in problems)


def test_a_body_without_closes_is_a_problem():
    problems, _ = rules.link_problems("fix/30-judge-language", "直した")
    assert problems == ["PR の本文に Closes #番号 がありません"]


def test_the_branch_issue_must_be_one_the_body_closes():
    problems, _ = rules.link_problems("fix/30-judge-language", "Closes #31")
    assert problems == ["ブランチ名の Issue #30 が、本文で閉じる Issue（#31）に入っていません"]


def test_the_issue_must_exist_be_an_issue_and_be_open():
    assert rules.issue_problems(7, None) == ["Issue #7 が見つかりません"]
    assert rules.issue_problems(7, {"state": "open", "pull_request": {}}) == [
        "#7 は Issue ではなく PR です"
    ]
    assert rules.issue_problems(7, {"state": "closed"}) == ["Issue #7 は閉じています"]
    assert rules.issue_problems(7, {"state": "open"}) == []


# PR の題は squash のコミットの題になり、バージョンの決め方（コミットの type）にも使う（#401）
def test_a_conventional_title_has_no_problems():
    assert rules.title_problems("docs: 「1 PR 1 コミット」を直す") == []
    assert rules.title_problems("feat(web): 画面の名前を英語にする") == []
    assert rules.title_problems("feat(api)!: 返り値の形を変える") == []


def test_a_title_without_a_known_type_is_a_problem():
    (problem,) = rules.title_problems("画面の名前を英語にする")
    assert "<type>(<scope>): <要約>" in problem
    assert rules.title_problems("feature: 足す") != []
    assert rules.title_problems("feat(web):要約の前に空白がない") != []
    assert rules.title_problems("feat(web): ") != []
