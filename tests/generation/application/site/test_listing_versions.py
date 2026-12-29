"""要件書にある Python のバージョンすべてで掲載コードを動かし、検査役に記録を渡す（#742）。"""

import json

import pytest
from lesson_fixtures import lesson

from evertome.generation.adapters.fake.rendering import SimulatedRenderer
from evertome.generation.application import checks
from evertome.generation.application.site import listing_versions
from evertome.generation.domain.layout import BookPaths

REQUIREMENTS = {"platforms": ["Python 3.15.3（2026年12月）。3.12 系でも動く書き方", "Chrome 143.0"]}


class Runner:
    def __init__(self, stdout="9\n", error="", missing=()):
        self.stdout, self.error, self.missing = stdout, error, missing
        self.asked = []

    def run_versions(self, versions, policy, examples):
        self.asked.append((versions, [example["file"] for example in examples]))
        return [
            dict(wanted=v, actual="", runs=[])
            if v in self.missing
            else dict(
                wanted=v,
                actual=v,
                runs=[dict(file=e["file"], stdout=self.stdout, error=self.error) for e in examples],
            )
            for v in versions
        ]


@pytest.fixture
def paths(tmp_path):
    paths = BookPaths(tmp_path)
    directory = paths.code_dir / "ch01"
    directory.mkdir(parents=True)
    (directory / "queue.py").write_text("print(3 * 3)\n")
    (directory / "wave.py").write_text("import numpy as np\nprint(np.sum([1]))\n")
    return paths


DETAIL = dict(
    listings=[
        dict(file="queue.py", stdout="9"),
        dict(file="wave.py", stdout="1"),
        dict(file="total.sql", stdout="1"),
    ]
)


def check(paths, runner, requirements=REQUIREMENTS):
    return listing_versions.verify(paths, "ch01", DETAIL, requirements, runner, save=True)


def test_only_python_versions_are_read_from_the_requirements():
    assert listing_versions.wanted(REQUIREMENTS) == ["3.15.3", "3.12"]
    assert listing_versions.wanted({"platforms": ["Node.js 3.12", "Python（最新）"]}) == []
    assert listing_versions.wanted({}) == []
    # 使わないと書いたバージョンは動かさない。同じ系統は、細かく書いたほうだけを動かす
    text = (
        "Python 3.15（今の 3.15.3）。3.12 系でも動かす（3.13 以降で入った新しい書き方は使わない）"
    )
    assert listing_versions.wanted({"platforms": [text]}) == ["3.15.3", "3.12"]
    assert listing_versions.wanted({"platforms": ["Python 3.12 以上"]}) == ["3.12"]


def test_every_version_is_run_and_shown_to_the_reviewers(paths):
    runner = Runner()
    assert check(paths, runner) == []
    assert runner.asked == [(["3.15.3", "3.12"], ["queue.py"])]
    shown = listing_versions.section(paths, ["ch01", "ch02"])
    assert "Python 3.15.3" in shown and "Python 3.12" in shown
    assert "1 本すべて、期待した出力と一致（queue.py）" in shown
    assert "wave.py" in shown and "動かしていない" in shown  # NumPy が要る例は、動かしたと言わない
    assert "実行の記録として扱う" in shown
    assert "ch02" not in shown


def test_a_different_output_fails_the_chapter(paths):
    [first, second] = check(paths, Runner(stdout="10\n"))
    assert first.startswith("教材 ch01 queue.py") and "Python 3.15.3" in first and "10" in first
    assert "Python 3.12" in second
    assert "SyntaxError" in check(paths, Runner(error="SyntaxError: x"))[0]
    shown = listing_versions.section(paths, ["ch01"])
    assert "一致しない：queue.py（SyntaxError: x）" in shown and "すべて" not in shown


def test_a_missing_interpreter_is_recorded_not_failed(paths):
    assert check(paths, Runner(missing=["3.15.3"])) == []
    shown = listing_versions.section(paths, ["ch01"])
    assert "Python 3.15.3：この計算機に入っていないので動かしていない" in shown


def test_old_records_disappear_when_nothing_is_run(paths):
    check(paths, Runner())
    assert check(paths, Runner(), {"platforms": []}) == []
    assert listing_versions.section(paths, ["ch01"]) == ""


def test_records_of_changed_code_are_not_shown(paths):
    check(paths, Runner())
    (paths.code_dir / "ch01/queue.py").write_text("print(3 + 6)\n")
    assert "期待した出力と一致（" not in listing_versions.section(paths, ["ch01"])


def listed_chapter(tmp_path):
    """掲載コードが 1 本ある章。"""
    services = lesson(tmp_path)
    paths = services.paths
    path = paths.design_dir / "v001.json"
    design = json.loads(path.read_text())
    design["parts"][0]["chapters"][0]["listings"] = [dict(file="queue.py", stdout="9")]
    draft = paths.draft_path("ch01")
    text = draft.read_text().replace("<!--material:1.1:1-->", "<p>queue.py</p>")
    draft.write_text(text + "<pre><code>print(3 * 3)</code></pre>")
    code = paths.code_dir / "ch01/queue.py"
    code.parent.mkdir(parents=True, exist_ok=True)
    code.write_text("print(3 * 3)\n")
    return services, design


@pytest.mark.parametrize("save", [False, True])
def test_only_the_official_check_changes_the_records(tmp_path, save):
    """エージェントが動かす章コマンドは、同じ誤りを見つけるが、write/ の中を変えない（#750）。"""

    class Other(SimulatedRenderer):
        run_versions = Runner(stdout="10\n").run_versions

    services, design = listed_chapter(tmp_path)
    paths = services.paths
    record = listing_versions.record_path(paths, "ch01")
    record.parent.mkdir(parents=True)
    record.write_text("前の正式な検査の記録")
    before = {p: p.read_bytes() for p in paths.write_dir.rglob("*") if p.is_file()}

    problems = checks.check_chapter(
        paths,
        services.files,
        design,
        "ch01",
        [],
        Other(),
        save_measurements=save,
        requirements=REQUIREMENTS,
    )
    assert any("Python 3.15.3 で動かすと" in problem for problem in problems), problems
    after = {p: p.read_bytes() for p in paths.write_dir.rglob("*") if p.is_file()}
    assert (after != before) is save


def test_a_mismatch_in_the_reader_page_is_still_recorded(tmp_path):
    """読者の画面で出力が違っても、動かしたことは検査役に見せる。理由は先の 1 種類だけ（#759）。"""

    class Other(SimulatedRenderer):
        run_versions = Runner(stdout="10\n").run_versions

        def verify_programs(self, worker, examples):
            return ["queue.py の出力が不一致"]

    services, design = listed_chapter(tmp_path)
    problems = checks.check_chapter(
        services.paths,
        services.files,
        design,
        "ch01",
        [],
        Other(),
        save_measurements=True,
        requirements=REQUIREMENTS,
    )
    assert any("queue.py の出力が不一致" in problem for problem in problems)
    assert not any("で動かすと" in problem for problem in problems)
    shown = listing_versions.section(services.paths, ["ch01"])
    assert "Python 3.15.3" in shown and "一致しない：queue.py" in shown
