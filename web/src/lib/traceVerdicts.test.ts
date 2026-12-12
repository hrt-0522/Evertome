import { describe, expect, it } from "vitest";
import type { ChapterRound, Span } from "../api/models";
import { verdictFor } from "./traceVerdicts";

function span(attributes: Record<string, unknown>): Span {
  return {
    trace_id: "t",
    span_id: "s",
    parent_span_id: null,
    name: "x",
    start_time: "2026-12-12T00:00:00Z",
    end_time: "2026-12-12T00:00:01Z",
    status: "ok",
    attributes: attributes as Span["attributes"],
    events: [],
    links: [],
  };
}

const FINDING = { location: "1.1", problem: "数が違う", fix: "3 にする" };
const ROUNDS: ChapterRound[] = [
  {
    attempt: 1,
    round: 1,
    writer_summary: "",
    content: { passed: false, summary: "", errors: [FINDING, FINDING] },
    citations: { passed: true, summary: "", errors: [] },
    verify: null,
  },
  {
    attempt: 1,
    round: 2,
    writer_summary: "",
    content: { passed: true, summary: "", errors: [] },
    citations: null,
    verify: null,
  },
];

describe("verdictFor（関門と検査役のスパンの横に、その周の判定を出す。#349）", () => {
  it("関門は合否と、その周の指摘の数", () => {
    const gate = (round: number, outcome: string) =>
      span({ "graphloop.node": "gate", "graphloop.outcome": outcome, "graphloop.context.round": round });
    expect(verdictFor(gate(1, "failed"), ROUNDS)).toEqual({ text: "関門：不合格（指摘 2）", passed: false });
    expect(verdictFor(gate(2, "passed"), ROUNDS)).toEqual({ text: "関門：合格", passed: true });
  });

  it("検査役は、その役の判定", () => {
    const agent = (role: string, round: number) =>
      span({ "graphloop.kind": "agent", "gen_ai.agent.name": role, "graphloop.context.round": round });
    expect(verdictFor(agent("content_reviewer", 1), ROUNDS)).toEqual({
      text: "内容の検査：不合格（指摘 2）",
      passed: false,
    });
    expect(verdictFor(agent("citation_reviewer", 1), ROUNDS)).toEqual({ text: "出典の検査：合格", passed: true });
    // 判定がまだない周・周の分からないスパン・ほかの役には出さない
    expect(verdictFor(agent("citation_reviewer", 2), ROUNDS)).toBeNull();
    expect(verdictFor(agent("writer", 1), ROUNDS)).toBeNull();
    expect(verdictFor(span({ "graphloop.node": "gate", "graphloop.outcome": "failed" }), ROUNDS)).toEqual({
      text: "関門：不合格",
      passed: false,
    });
  });
});
