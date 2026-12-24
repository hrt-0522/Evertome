"""採用または却下された計画を進捗へ転記する。保存は呼出元のロック下で一括。"""

from evertome.generation.domain.book import Progress
from evertome.generation.domain.evidence import fingerprint
from evertome.generation.domain.node_notes import note, put_note
from evertome.generation.domain.review.findings import Data


def record_plan(
    progress: Progress, run: str, ctx: Data, approved: Data | None, failures: list[Data]
) -> None:
    for key in ctx["tickets"]:
        chapter = progress.find(key)
        ticket = chapter.review_return = dict(
            ctx["tickets"][key], history=list(ctx["tickets"][key]["history"])
        )
        ticket["history"].append(
            dict(run=run, issues=ticket["issues"], errors=failures, design=ctx["parent"])
        )
        if approved:
            ticket.update(state="approved", design=fingerprint(approved))
        else:
            ticket["state"] = "held"
            put_note(
                chapter,
                note(
                    "plan_rejected",
                    reason=chapter.note,
                    errors=[e["problem"] for e in failures],
                ),
            )
