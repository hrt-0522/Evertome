import json
import platform
import subprocess

from textbook_creator.adapters.notify import MacNotifier, applescript_string
from textbook_creator.application.loops import DomainApp
from textbook_creator.entrypoints.bootstrap import make_runner
from textbook_creator.workflow.model import Registry
from textbook_creator.workflow.runtime import CompositeNotifier, FileNotifier, RunnerSettings


class Broken:
    def notify(self, title, message, run_id=None):
        raise RuntimeError("通知の仕組みが壊れている")


def test_file_notifier_keeps_every_notice(tmp_path):
    path = tmp_path / "runs" / "notifications.jsonl"
    notifier = CompositeNotifier([Broken(), FileNotifier(path)])
    notifier.notify("book：待っています", "11/10 09:00 まで", "r1")
    record = json.loads(path.read_text().splitlines()[0])
    assert (record["title"], record["run_id"]) == ("book：待っています", "r1")


def test_applescript_strings_are_escaped():
    assert applescript_string('a "b" \\ c') == '"a \\"b\\" \\\\ c"'


def mac_titles(notifier) -> list[str]:
    return [n.title for n in notifier.notifiers if isinstance(n, MacNotifier)]


def test_mac_notifier_shows_the_given_title(monkeypatch):
    scripts = []
    monkeypatch.setattr(subprocess, "run", lambda args, **kwargs: scripts.append(args[-1]))
    MacNotifier("Textbook Creator").notify("plan：完了", "終わりました")
    assert 'with title "Textbook Creator" subtitle "plan：完了"' in scripts[0]


def make_app(tmp_path, settings: RunnerSettings) -> DomainApp:
    return DomainApp(
        name="使う側の名前",
        project_root=tmp_path,
        build_registry=Registry,
        settings=settings,
        entry_graph="plan",
    )


def test_title_is_the_app_name_when_not_given(tmp_path, monkeypatch):
    monkeypatch.setattr(platform, "system", lambda: "Darwin")
    runner = make_runner(make_app(tmp_path, RunnerSettings(runs_dir=tmp_path / "runs")))
    assert mac_titles(runner.notifier) == ["使う側の名前"]


def test_given_title_wins_over_the_app_name(tmp_path, monkeypatch):
    monkeypatch.setattr(platform, "system", lambda: "Darwin")
    settings = RunnerSettings(runs_dir=tmp_path / "runs", notification_title="見出し")
    runner = make_runner(make_app(tmp_path, settings))
    assert mac_titles(runner.notifier) == ["見出し"]
