"""本をまたいだ状態（#379）：あなたの番・待ち・今の場所を、本のまとめと要件定義の状態から決める。"""

from textbook_creator.application import status
from textbook_creator.delivery.domain.deployments import (
    Deployment,
    DeploymentAction,
    DeploymentStatus,
)
from textbook_creator.delivery.domain.publishing import PublishTarget
from textbook_creator.domain.versioning import BackupStatus


def summary_of(**overrides):
    base = {
        "book": {"id": "b", "name": "題"},
        "assets": [],
        "revisions": None,
        "writing": None,
        "status": None,
    }
    return {**base, **overrides}


def intake_of(**overrides):
    return {"versions": [{"number": 1}], "pending_questions": [], "change": None, **overrides}


def loop(graph="write", alive=True, latest=None):
    return {
        "desired": "running" if alive else "idle",
        "alive": alive,
        "graph": graph,
        "graph_label": "実行",
        "next_graph": graph,
        "next_graph_label": "実行",
        "latest_run": latest,
    }


def test_nothing_waits_on_you_when_the_requirements_are_done():
    assert status.your_turn(summary_of(), intake_of()) == []


def test_without_a_committed_requirements_document_you_go_on_with_it():
    items = status.your_turn(summary_of(), intake_of(versions=[]))
    assert [item["id"] for item in items] == ["requirements"]


def test_collect_questions_change_revisions_and_assets_in_order():
    summary = summary_of(
        revisions={"yours": 2},
        assets=[{"id": "icons", "placed": False}, {"id": "photo", "placed": True}],
    )
    intake = intake_of(pending_questions=[{}, {}], change={"status": "assessed", "decision": ""})
    items = status.your_turn(summary, intake)
    assert [(item["id"], item["count"]) for item in items] == [
        ("questions", 2),
        ("change", None),
        ("revisions", 2),
        ("assets", 1),
    ]
    assert all(item["title"] for item in items)


def test_a_chosen_change_or_one_being_applied_is_not_your_turn():
    for change in (
        {"status": "applied", "decision": "partial"},
        {"status": "applying", "decision": ""},
        {"status": "assessed", "decision": "whole"},
    ):
        assert status.your_turn(summary_of(), intake_of(change=change)) == []


def test_a_failed_change_comes_back_to_you():
    change = {"status": "apply_failed", "decision": "partial"}
    assert [item["id"] for item in status.your_turn(summary_of(), intake_of(change=change))] == [
        "change"
    ]


def test_the_current_place_names_the_node_role_and_chapter():
    detail = {
        "graph": {
            "graphs": {
                "chapter": {
                    "nodes": [
                        {"id": "write", "label": "書く", "role": "writer"},
                        {"id": "gate", "label": "関門", "role": None},
                    ]
                }
            }
        },
        "checkpoint": {
            "frames": [
                {"graph": "write", "node": "chapters", "context": {}},
                {"graph": "chapter", "node": "write", "context": {"chapter_id": "ch03"}},
            ],
            "current": {"graph": "chapter", "node": "write"},
        },
    }
    assert status.current_place(detail) == {
        "graph": "chapter",
        "node": "write",
        "label": "書く",
        "role": "writer",
        "chapter_id": "ch03",
    }


def test_no_place_between_nodes_or_without_a_checkpoint():
    assert status.current_place(None) is None
    assert status.current_place({"checkpoint": {"frames": [], "current": None}}) is None


def test_waits_name_the_quota_until_time_your_turn_and_assets():
    latest = {"status": "waiting", "wait_until": "2026-12-12T15:00:00+00:00", "wait_reason": "上限"}
    summary = summary_of(
        status=loop(latest=latest),
        writing={"waiting": 2, "counts": {"needs_human": 1}},
    )
    turn = [{"id": "revisions", "title": "修正項目を判断する", "count": 1}]
    waits = status.waits(summary, turn)
    assert [(wait["kind"], wait["until"]) for wait in waits] == [
        ("quota", "2026-12-12T15:00:00+00:00"),
        ("person", None),
        ("assets", None),
    ]


def test_assets_as_your_turn_count_as_waiting_for_assets_not_for_a_person():
    turn = [{"id": "assets", "title": "素材を置く", "count": 1}]
    assert [wait["kind"] for wait in status.waits(summary_of(), turn)] == ["assets"]


def test_a_row_gathers_phase_place_waits_set_aside_and_your_turn():
    summary = summary_of(
        status=loop(),
        writing={"waiting": 0, "counts": {"needs_human": 3}},
        revisions={"yours": 1},
    )
    row = status.book_status(summary, intake_of(), None)
    assert row["book_id"] == "b" and row["title"] == "題"
    assert row["phase"] == "write" and row["phase_label"] == "実行" and row["alive"] is True
    assert row["place"] is None
    assert row["set_aside"] == 3
    assert [item["id"] for item in row["your_turn"]] == ["revisions"]
    assert [wait["kind"] for wait in row["waits"]] == ["person"]


def test_the_board_filters_by_wait_but_counts_your_turn_over_all_books():
    turn = [{"count": 2}, {"count": None}]
    waiting = {"book_id": "a", "waits": [{"kind": "person"}], "your_turn": turn}
    calm = {"book_id": "b", "waits": [], "your_turn": []}
    board = status.board([waiting, calm], wait="person")
    assert [row["book_id"] for row in board["items"]] == ["a"]
    assert board["your_turn"] == 2
    everything = status.board([waiting, calm], wait=None)
    assert [row["book_id"] for row in everything["items"]] == ["a", "b"]


# ---- 控えと公開（#101） ----


def test_backup_without_a_remote_is_not_set_up():
    backup = status.backup_facts(BackupStatus())
    assert backup["state"] == "none" and backup["label"] == "未設定"


def test_backup_with_records_left_to_send_is_behind():
    backup = status.backup_facts(
        BackupStatus(remote_url="https://github.com/o/b.git", last_push_at="t", unpushed=3)
    )
    assert (backup["state"], backup["unpushed"], backup["last_push_at"]) == ("behind", 3, "t")


def test_backup_that_failed_to_send_keeps_the_reason():
    backup = status.backup_facts(
        BackupStatus(remote_url="https://github.com/o/b.git", last_error="拒否", unpushed=1)
    )
    assert (backup["state"], backup["error"]) == ("error", "拒否")


def test_backup_all_sent_is_done():
    backup = status.backup_facts(BackupStatus(remote_url="https://github.com/o/b.git"))
    assert backup["state"] == "ok" and backup["label"] == "済み"


def deployment(target, version, *, slug="hon", finished="2026-12-11T00:00:01+00:00", ok=True):
    return Deployment(
        id=f"{target}-{version}",
        environment=target,
        slug=slug,
        book_id="b",
        release_id="r" * 64,
        book_version=version,
        action=DeploymentAction.DEPLOY,
        started_at="2026-12-11T00:00:00+00:00",
        finished_at=finished,
        status=DeploymentStatus.SUCCEEDED if ok else DeploymentStatus.FAILED,
    )


def test_publish_facts_show_what_is_out_and_the_changes_after_it():
    history = [
        deployment(PublishTarget.PREVIEW, "v1"),
        deployment(PublishTarget.PRODUCTION, "v1", finished="2026-12-11T09:00:00+00:00"),
        deployment(PublishTarget.PREVIEW, "v2", finished="2026-12-12T09:00:00+00:00"),
        deployment(PublishTarget.PREVIEW, "v3", ok=False),
        deployment(PublishTarget.PRODUCTION, "x", slug="other"),
    ]
    since = {"v1": 5, "v2": 1}
    targets = status.publish_facts(history, "hon", since.get)
    assert [
        (item["target"], item["label"], item["book_version"], item["changes_since"])
        for item in targets
    ] == [("preview", "テスト公開", "v2", 1), ("production", "公開", "v1", 5)]
    assert targets[1]["deployed_at"] == "2026-12-11T09:00:00+00:00"


def test_publish_facts_for_a_book_never_published_are_empty():
    targets = status.publish_facts([], "hon", lambda version: 0)
    assert [(item["deployed_at"], item["changes_since"]) for item in targets] == [
        (None, None),
        (None, None),
    ]
    assert (
        status.publish_facts([deployment(PublishTarget.PREVIEW, "v1")], "", {}.get)[0][
            "deployed_at"
        ]
        is None
    )  # 公開用の名前がなければ出していない
