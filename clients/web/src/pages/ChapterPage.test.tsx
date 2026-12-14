// @vitest-environment jsdom
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { ChapterRound } from "../api/models";
import { accessibilityViolations } from "../test/axe";
import { ChapterRounds } from "./ChapterPage";

const ROUNDS: ChapterRound[] = [
  {
    attempt: 1,
    round: 1,
    writer_summary: "数を書いた",
    content: {
      passed: false,
      summary: "",
      errors: [{ location: "2.1", problem: "数が違う", fix: "3 にする" }],
    },
    citations: { passed: true, summary: "", errors: [] },
    verify: null,
  },
  { attempt: 1, round: 2, writer_summary: "", content: null, citations: null, verify: null },
];

describe("ChapterRounds", () => {
  it("周ごとに、検査の合否と合格を止めた指摘を出す", () => {
    render(<ChapterRounds rounds={ROUNDS} />);
    const first = screen.getByRole("region", { name: "試行 1・周 1" });
    expect(within(first).getByText("内容の検査：不合格")).toBeTruthy();
    expect(within(first).getByText("出典の検査：合格")).toBeTruthy();
    expect(within(first).getByText(/数が違う/)).toBeTruthy();
    // コードの検証を入れていない本では、その行を出さない
    expect(within(first).queryByText(/コードの検証/)).toBeNull();
    const second = screen.getByRole("region", { name: "試行 1・周 2" });
    expect(within(second).getByText("内容の検査：まだ")).toBeTruthy();
  });

  it("試行がなければ、そう言う", () => {
    render(<ChapterRounds rounds={[]} />);
    expect(screen.getByText("まだ試行がありません")).toBeTruthy();
  });

  it("見やすさの検査を通る", async () => {
    const { container } = render(<ChapterRounds rounds={ROUNDS} />);
    expect(await accessibilityViolations(container)).toEqual([]);
  });
});
