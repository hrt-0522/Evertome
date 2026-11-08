import json

from textbook_creator.engine.runtime import CompositeNotifier, FileNotifier
from textbook_creator.engine.runtime.notify import applescript_string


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
