import { describe, expect, it } from "vitest";
import type { BookSummary, IntakeState, RunDetail } from "../api/models";
import { currentStep, overviewPhases, yourTurnItems } from "./bookOverview";

/** 本の状態の作り物（要るところだけ） */
function summaryOf(overrides: Partial<BookSummary> = {}): BookSummary {
  return {
    book: { id: "b", name: "題", root: "/books/b", simulate: true, publish_slug: "b", created_at: "" },
    etag: "e",
    error: null,
    assets: [],
    finish: null,
    intake: { schema: {}, title: "" },
    revisions: null,
    settings: { auto_revise: true, etag: "s", publish_slug: "b", verify_code: false, verify_domains: [] },
    status: null,
    writing: null,
    ...overrides,
  } as BookSummary;
}

function intakeOf(overrides: Partial<IntakeState> = {}): IntakeState {
  return { versions: [], pending_questions: [], change: null, ...overrides } as unknown as IntakeState;
}

const committed = intakeOf({ versions: [{ number: 1, committed_at: "2026-12-01T00:00:00Z" }] } as never);

function status(graph: string, alive: boolean, extra: Record<string, unknown> = {}) {
  return {
    alive,
    graph,
    graph_label: graph,
    desired: alive ? "running" : "idle",
    next_graph: graph,
    next_graph_label: graph,
    design_version: graph === "plan" ? null : "v001",
    latest_run: { run_id: "r1", graph, graph_label: graph, status: alive ? "running" : "completed" },
    ...extra,
  } as unknown as BookSummary["status"];
}

const writing = (todo: number, needsHuman = 0) =>
  ({
    chapters: [{ id: "ch01" }, { id: "ch02" }],
    counts: { passed: 2 - todo - needsHuman, todo, needs_human: needsHuman },
    waiting: 0,
  }) as unknown as BookSummary["writing"];

describe("overviewPhases（本の概要のループの図のフェーズ。#358）", () => {
  it("新しい本は要件定義があなたの番で、ほかはまだ", () => {
    const phases = overviewPhases(summaryOf(), intakeOf());
    expect(phases.map((phase) => [phase.id, phase.state])).toEqual([
      ["requirements", "yours"],
      ["plan", "later"],
      ["write", "later"],
      ["finish", "later"],
      ["revise", "later"],
    ]);
  });

  it("実行が動いていれば、実行が今ここで、要件定義と計画は済み", () => {
    const summary = summaryOf({ status: status("write", true, { next_graph: "finish" }), writing: writing(1) });
    const states = Object.fromEntries(overviewPhases(summary, committed).map((phase) => [phase.id, phase.state]));
    expect(states).toEqual({ requirements: "done", plan: "done", write: "now", finish: "later", revise: "later" });
  });

  it("仕上げが済んだら修正が次（終わりはない）", () => {
    const summary = summaryOf({
      status: status("finish", false, { next_graph: "revise" }),
      writing: writing(0),
      finish: { status: "completed", completed_at: null, note: null },
    });
    const states = Object.fromEntries(overviewPhases(summary, committed).map((phase) => [phase.id, phase.state]));
    expect(states).toEqual({ requirements: "done", plan: "done", write: "done", finish: "done", revise: "next" });
  });

  it("先のフェーズが済んでいれば、章の記録がそろっていなくても前のフェーズは済み", () => {
    const summary = summaryOf({
      status: status("finish", false, { next_graph: "revise", design_version: null }),
      writing: writing(2),
      finish: { status: "completed", completed_at: null, note: null },
    });
    const states = Object.fromEntries(overviewPhases(summary, committed).map((phase) => [phase.id, phase.state]));
    expect(states).toMatchObject({ plan: "done", write: "done", finish: "done" });
  });

  it("実行と修正のフェーズには、中の輪（書く役 → 確かめる役 → 関門）がある", () => {
    const phases = overviewPhases(summaryOf(), intakeOf());
    expect(phases.find((phase) => phase.id === "write")?.loop?.map((step) => step.id)).toEqual([
      "write",
      "review",
      "gate",
    ]);
    expect(phases.find((phase) => phase.id === "revise")?.loop?.map((step) => step.id)).toEqual([
      "judge",
      "fix",
      "review",
      "gate",
    ]);
    expect(phases.find((phase) => phase.id === "plan")?.loop).toBeUndefined();
  });
});

describe("currentStep（今動いている役を、図の輪の段に読み替える）", () => {
  const detail = (graph: string, node: string, role: string | null) =>
    ({
      checkpoint: { current: { graph, node, span_id: "s", started_at: "" }, frames: [], step: 1, edge_counts: {} },
      graph: { entry: "write", roles: {}, graphs: { [graph]: { nodes: [{ id: node, role, kind: "agent" }] } } },
    }) as unknown as RunDetail;

  it.each([
    ["chapter", "writer", "writer", "write"],
    ["chapter", "content_reviewer", "content_reviewer", "review"],
    ["chapter", "citation_reviewer", "citation_reviewer", "review"],
    ["chapter", "code_verifier", "code_verifier", "review"],
    ["chapter", "gate", null, "gate"],
    ["revise", "judge", "revision_judge", "judge"],
    ["revision", "fixer", "fixer", "fix"],
    ["revision", "content_reviewer", "revision_content_reviewer", "review"],
    ["revision", "gate", null, "gate"],
  ])("%s の %s は %s", (graph, node, role, step) => {
    expect(currentStep(detail(graph, node, role))).toBe(step);
  });

  it("ノードの切れ目や、輪のないノードでは光らせない", () => {
    expect(currentStep(null)).toBeNull();
    expect(currentStep(detail("plan", "planner_outline", "planner_outline"))).toBeNull();
  });
});

describe("yourTurnItems（あなたの番。ui.md 5 節）", () => {
  it("何も待っていなければ空", () => {
    const summary = summaryOf({ status: status("write", true), writing: writing(1) });
    expect(yourTurnItems(summary, committed, "ok")).toEqual([]);
  });

  it("要件書がまだなら、要件定義を進める", () => {
    const items = yourTurnItems(summaryOf(), intakeOf(), "ok");
    expect(items.map((item) => item.id)).toEqual(["requirements"]);
    expect(items[0].link).toMatchObject({ to: "/books/$bookId/requirements" });
  });

  it("要件定義の質問・変更の進め方・修正項目の判断・素材・ログインを集める", () => {
    const summary = summaryOf({
      revisions: { counts: {} as never, unjudged: 0, yours: 2 },
      assets: [{ id: "icons", placed: false } as never, { id: "photo", placed: true } as never],
      writing: writing(0, 1),
    });
    const intake = intakeOf({
      versions: [{ number: 1 } as never],
      pending_questions: [{} as never, {} as never],
      change: { status: "assessed", decision: "" } as never,
    });
    const items = yourTurnItems(summary, intake, "missing");
    expect(items.map((item) => [item.id, item.count])).toEqual([
      ["login", null],
      ["questions", 2],
      ["change", null],
      ["revisions", 2],
      ["assets", 1],
    ]);
    expect(items.find((item) => item.id === "assets")?.anchor).toBe("assets");
    expect(items.find((item) => item.id === "login")?.link).toMatchObject({ to: "/settings" });
  });

  it("選び終えた変更と、確定した要件書は番にしない", () => {
    const intake = intakeOf({
      versions: [{ number: 1 } as never],
      change: { status: "applied", decision: "partial" } as never,
    });
    expect(yourTurnItems(summaryOf(), intake, "ok")).toEqual([]);
  });
});
