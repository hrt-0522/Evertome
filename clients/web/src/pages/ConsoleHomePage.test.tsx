// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ConsoleHomePage } from "./ConsoleHomePage";

const loaded = vi.hoisted(() => ({ value: {} as Record<string, unknown> }));

vi.mock("@tanstack/react-router", async (original) => ({
  ...(await original<object>()),
  Link: ({ children }: { children: ReactNode }) => <a>{children}</a>,
}));
vi.mock("./BooksPage", () => ({ LoginNotice: () => null }));
vi.mock("./PlatformPage", () => ({
  PLATFORM_ICONS: { generation: "i", evaluation: "i", observability: "i", delivery: "i" },
}));
vi.mock("../api/hooks", () => ({
  useStatus: () => loaded.value.status,
  useBooks: () => ({ data: undefined, error: null }),
  useTraces: () => loaded.value.traces,
  useDailyUsage: () => loaded.value.usage,
}));

const NOTHING_FOUND = [
  "全部で 0 冊",
  /あなたの番はありません/,
  /動いている本はありません/,
  /失敗に終わった仕事はありません/,
];

describe("ConsoleHomePage", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        unobserve() {}
        disconnect() {}
      },
    );
  });

  it("読めるまでは、0 や「ありません」と言わない", () => {
    const waiting = { data: undefined, error: null };
    loaded.value = { status: waiting, usage: waiting, traces: { items: null, error: null } };
    render(<ConsoleHomePage />);
    for (const text of NOTHING_FOUND) expect(screen.queryByText(text)).toBeNull();
    expect(screen.queryByText("0")).toBeNull();
    expect(screen.queryByText("$0.00")).toBeNull();
    expect(screen.getAllByText("読み込み中…").length).toBeGreaterThan(0);
  });

  it("読めて何もなければ、ないと言う", () => {
    loaded.value = {
      status: { data: { items: [], your_turn: 0 }, error: null },
      usage: { data: { days: [] }, error: null },
      traces: { items: [], error: null },
    };
    render(<ConsoleHomePage />);
    for (const text of NOTHING_FOUND) expect(screen.getAllByText(text).length).toBeGreaterThan(0);
    expect(screen.queryByText("読み込み中…")).toBeNull();
  });

  it("読めなければ、理由を出す", () => {
    const failed = { data: undefined, error: "サーバーにつながりません" };
    loaded.value = { status: failed, usage: failed, traces: { items: null, error: null } };
    render(<ConsoleHomePage />);
    expect(screen.getAllByText("サーバーにつながりません").length).toBeGreaterThan(0);
  });
});
