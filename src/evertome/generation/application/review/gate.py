"""両フェーズの検査原本に版と実行位置を付け、周ごとの判定を記録する。"""

from evertome.generation.application.services import services_of
from evertome.generation.application.site import quality
from evertome.generation.domain.ports import RoundsRepository
from evertome.generation.domain.review.findings import Data, describe, findings, machine_findings
from evertome.generation.domain.review.routing import active, decide, restore
from evertome.workflow import NodeContext


def collect(
    node: NodeContext,
    rounds: RoundsRepository,
    key: str,
    problems: list[str],
    reviews: dict[str, Data | None],
) -> list[Data]:
    ctx = node.context
    attempt, number = int(ctx["attempt"]), int(ctx["round"])
    pages = ctx.get("pages") or [ctx["chapter_id"]]
    partial = ctx.get("revision_id") == key
    current = machine_findings(problems, "" if partial else key)
    for name, review in reviews.items():
        if review and not review.get("passed"):
            current.extend(findings(review, name))
    source = dict(
        run=node.run_id,
        design=ctx["design_version"],
        materials=ctx.get("materials_digest"),
        attempt=attempt,
        round=number,
        revision=ctx.get("revision_id"),
        pages=pages,
    )
    previous = restore([*ctx.get("returned", []), *ctx.get("review_issues", [])])
    issues = active(previous, current, pages, source)
    problems[:0] = [describe(e) for e in issues if partial or e["owner"] != "writer"]
    if reports := ctx.get("measurements"):
        services = services_of(node)
        evidence = quality.assess(
            services.paths,
            services.plan.latest_design() or {},
            reports,
            reviews["content"] or {},
            reviews["citations"] or {},
            problems,
            node.run_id,
            attempt,
            number,
            key if partial else None,
        )
        rounds.save_round_file(key, attempt, number, "quality", evidence)
    rounds.save_round_file(
        key,
        attempt,
        number,
        "routing",
        dict(
            source=source,
            previous=previous,
            issues=issues,
            action=decide(issues, problems, ctx.get("plan_returns", 0)).action,
        ),
    )
    return issues
