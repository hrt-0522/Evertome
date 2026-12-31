"""問題のセット（モデルを比べるための決まった要件書。#523）。一度使ったバージョンは書き換えない。"""

import json
import shutil

import pytest

from evertome.evaluation.adapters.problem_sets import PACKAGED_ROOT, PackagedProblemSets
from evertome.evaluation.domain.problem_sets import ProblemSetError, parse_ref


def test_the_packaged_sets_are_listed_with_their_version_and_digest():
    sets = PackagedProblemSets().list()
    refs = [problem_set.ref for problem_set in sets]
    assert "git-basics@1" in refs
    git = PackagedProblemSets().get("git-basics@1")
    assert (git.id, git.version) == ("git-basics", 1)
    assert git.title and git.description
    assert git.requirements["title"]
    assert len(git.digest) == 64


def test_a_ref_names_the_set_and_its_version():
    assert parse_ref("git-basics@1") == ("git-basics", 1)
    for wrong in ("git-basics", "git-basics@v1", "Git@1", "git@0", "@1"):
        with pytest.raises(ProblemSetError):
            parse_ref(wrong)


def test_an_unknown_set_is_refused():
    with pytest.raises(ProblemSetError, match="問題のセット"):
        PackagedProblemSets().get("no-such-set@1")


def test_a_used_version_cannot_be_rewritten(tmp_path):
    """指紋の控え（digests.json）と合わないバージョンは読まない（比べられなくなるため）。"""
    root = tmp_path / "problem_sets"
    shutil.copytree(PACKAGED_ROOT, root)
    path = root / "git-basics" / "v1.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["requirements"]["title"] = "書き換えた題"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ProblemSetError, match="書き換え"):
        PackagedProblemSets(root).get("git-basics@1")


def test_every_packaged_version_has_its_digest_recorded():
    library = PackagedProblemSets()
    for problem_set in library.list():
        assert library.get(problem_set.ref).digest == problem_set.digest


# 見せ方の言葉。混ざると、道具が自分で考えたのか、要件に従っただけなのかが分からなくなる
PRESENTATION = (
    "図 グラフ スライダー 動く 動か 操作 アニメ 可視化 視覚 表示 見せ 手を動 体験 試せ 演習 コード"
)


def test_the_queue_set_says_nothing_about_how_to_show_things():
    """見せ方を道具が自分で考えるかを確かめる題材（#779）。"""
    queues = PackagedProblemSets().get("server-queues@1")
    assert "format" not in queues.requirements
    text = json.dumps(queues.requirements, ensure_ascii=False)
    assert [word for word in PRESENTATION.split() if word in text] == []
