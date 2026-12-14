// @vitest-environment jsdom
import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { OverviewPhase, YourTurnItem } from "../../lib/bookOverview";
import { runLink } from "../../lib/router";
import { accessibilityViolations } from "../../test/axe";
import { renderWithRouter } from "../../test/router";
import { LoopDiagram } from "./LoopDiagram";
import { YourTurnPanel } from "./YourTurnPanel";

const PHASES: OverviewPhase[] = [
  {
    id: "requirements",
    title: "要件定義",
    state: "done",
    summary: "要件書のバージョン 1",
    action: "要件書を見る・変える",
  },
  { id: "plan", title: "計画", state: "done", summary: "設計書 v001 が確定しています。", action: "設計書を見る" },
  {
    id: "write",
    title: "実行",
    state: "now",
    summary: "2 章のうち、合格 1・これから 1。",
    action: "動いている様子を見る",
    link: runLink("b", "r1"),
    loop: [
      { id: "write", label: "書く役", about: "章を書く（執筆）" },
      { id: "review", label: "確かめる役", about: "内容・出典を検査する" },
      { id: "gate", label: "関門", about: "合否を決める" },
    ],
    loopBack: "関門で不合格なら、指摘を渡して書く役に戻ります。",
  },
  {
    id: "finish",
    title: "仕上げ",
    state: "later",
    summary: "本を部ごとに通して読みます。",
    action: "実行のあとに始めます",
  },
  { id: "revise", title: "修正", state: "later", summary: "直し続けます。", action: "実行のあとに使えます" },
];

describe("ループの図（#358、ui.md 6 節）", () => {
  it("フェーズを順に並べ、動いているフェーズと役を「今ここ」にする", async () => {
    const { container } = renderWithRouter(
      <LoopDiagram phases={PHASES} step="review" traceLink={runLink("b", "r1", "trace")} />,
    );
    const phases = await screen.findByRole("list", { name: "フェーズ（詳しい図）" });
    const items = within(phases)
      .getAllByRole("listitem")
      .filter((item) => item.dataset.phase);
    expect(items.map((item) => item.dataset.phase)).toEqual(["requirements", "plan", "write", "finish", "revise"]);
    const now = items.find((item) => item.getAttribute("aria-current") === "step");
    expect(now?.dataset.phase).toBe("write");

    // 実行の中の輪は文でも読める。今の役を光らせ、押すとトレースへ
    const loop = within(now as HTMLElement).getByRole("list", { name: "実行の中の輪" });
    const steps = within(loop).getAllByRole("listitem");
    expect(steps.map((step) => step.dataset.step)).toEqual(["write", "review", "gate"]);
    expect(steps[1].getAttribute("aria-current")).toBe("step");
    expect(within(steps[1]).getByRole("link")).toHaveAttribute("href", "/books/b/runs/r1/trace");
    expect(within(now as HTMLElement).getByText("関門で不合格なら、指摘を渡して書く役に戻ります。")).toBeVisible();
    expect(await accessibilityViolations(container)).toEqual([]);
  });

  it("フェーズの状態を文字でも出す（色だけに頼らない）", async () => {
    renderWithRouter(<LoopDiagram phases={PHASES} step={null} />);
    const phases = await screen.findByRole("list", { name: "フェーズ（詳しい図）" });
    expect(within(phases).getAllByText("済み")).toHaveLength(2);
    expect(within(phases).getByText("今ここ")).toBeVisible();
  });
});

describe("あなたの番（#358、ui.md 5 節）", () => {
  const ITEMS: YourTurnItem[] = [
    {
      id: "questions",
      title: "要件定義の質問に答える",
      count: 2,
      link: { to: "/books/$bookId/requirements", params: { bookId: "b" } } as never,
    },
    { id: "assets", title: "素材を置く", count: 1, anchor: "assets" },
  ];

  it("待っているものを数と一緒に並べ、押すとそこへ行く", async () => {
    const { container } = renderWithRouter(<YourTurnPanel items={ITEMS} />);
    const panel = await screen.findByRole("region", { name: "あなたの番" });
    const links = within(panel).getAllByRole("link");
    expect(links.map((link) => link.getAttribute("href"))).toEqual(["/books/b/requirements", "#assets"]);
    expect(within(panel).getByText("要件定義の質問に答える")).toBeVisible();
    expect(within(panel).getByText("2 件")).toBeVisible();
    expect(await accessibilityViolations(container)).toEqual([]);
  });

  it("待っているものがなければ、そう書く", async () => {
    renderWithRouter(<YourTurnPanel items={[]} />);
    const panel = await screen.findByRole("region", { name: "あなたの番" });
    expect(within(panel).getByText(/あなたを待っているものはありません/)).toBeVisible();
  });
});
