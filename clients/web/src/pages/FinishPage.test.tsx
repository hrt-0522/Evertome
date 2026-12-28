// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { BookSummary } from "../api/models";
import { FinishPage } from "./FinishPage";

vi.mock("../api/hooks", () => ({ useFinish: () => ({ data: { report: null, state: null }, error: null }) }));

function summary(alive: boolean, graph: string) {
  return { book: { id: "book" }, status: { alive, graph } } as unknown as BookSummary;
}

describe("FinishPage", () => {
  it("仕上げが動いているあいだは、仕上げていると言う", () => {
    render(<FinishPage summary={summary(true, "finish")} />);
    expect(screen.getByText("仕上げています")).toBeTruthy();
    expect(screen.queryByText("まだ仕上げていません")).toBeNull();
  });

  it("まだ始まっていなければ、始まり方を言う", () => {
    render(<FinishPage summary={summary(true, "write")} />);
    expect(screen.getByText("まだ仕上げていません")).toBeTruthy();
  });
});
