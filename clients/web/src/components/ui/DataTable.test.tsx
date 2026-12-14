// @vitest-environment jsdom
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { accessibilityViolations } from "../../test/axe";
import { DataTable, dataColumns } from "./DataTable";

// 一覧の表（TanStack Table。#371、ADR 0053）：列の見出しで並べ替え、探す欄で絞り込む

interface Run {
  id: string;
  graph: string;
  tokens: number;
}

const RUNS: Run[] = [
  { id: "r1", graph: "write", tokens: 300 },
  { id: "r2", graph: "plan", tokens: 1200 },
  { id: "r3", graph: "revise", tokens: 50 },
];

const column = dataColumns<Run>();
const COLUMNS = [
  column.accessor("graph", { header: "グラフ" }),
  column.accessor("tokens", { header: "トークン", meta: { align: "right" } }),
  column.display({ id: "open", header: () => <span className="sr-only">開く</span>, cell: () => "→" }),
];

const firstColumn = () =>
  screen
    .getAllByRole("row")
    .slice(1)
    .map((row) => within(row).getAllByRole("cell")[0].textContent);

describe("DataTable", () => {
  it("表の名前・列の見出し・行が出て、axe の違反がない", async () => {
    const { container } = render(
      <DataTable label="実行の一覧" data={RUNS} columns={COLUMNS} getRowId={(run) => run.id} />,
    );
    expect(screen.getByRole("table", { name: "実行の一覧" })).toBeInTheDocument();
    expect(screen.getAllByRole("columnheader").map((header) => header.textContent)).toEqual([
      "グラフ",
      "トークン",
      "開く",
    ]);
    expect(firstColumn()).toEqual(["write", "plan", "revise"]);
    expect(await accessibilityViolations(container)).toEqual([]);
  });

  it("見出しのボタンで並べ替え、向きを aria-sort で伝える", async () => {
    render(<DataTable label="実行の一覧" data={RUNS} columns={COLUMNS} />);
    const tokens = screen.getByRole("columnheader", { name: /トークン/ });
    expect(tokens).not.toHaveAttribute("aria-sort");
    await userEvent.click(within(tokens).getByRole("button"));
    expect(tokens).toHaveAttribute("aria-sort");
    const first = firstColumn();
    await userEvent.click(within(tokens).getByRole("button"));
    expect(firstColumn()).toEqual([...first].reverse());
    // 並べ替えられない列（表示だけの列）にはボタンがない
    expect(within(screen.getByRole("columnheader", { name: "開く" })).queryByRole("button")).toBeNull();
  });

  it("はじめの並びを決められる", () => {
    render(
      <DataTable label="実行の一覧" data={RUNS} columns={COLUMNS} initialSorting={[{ id: "tokens", desc: true }]} />,
    );
    expect(firstColumn()).toEqual(["plan", "write", "revise"]);
    expect(screen.getByRole("columnheader", { name: /トークン/ })).toHaveAttribute("aria-sort", "descending");
  });

  it("探す欄で絞り込み、件数を出す", async () => {
    render(<DataTable label="実行の一覧" data={RUNS} columns={COLUMNS} searchLabel="グラフで探す" />);
    await userEvent.type(screen.getByRole("searchbox", { name: "グラフで探す" }), "pl");
    expect(firstColumn()).toEqual(["plan"]);
    expect(screen.getByRole("status")).toHaveTextContent("1 件");
  });

  it("行に data- の属性を付けられる", () => {
    const { container } = render(
      <DataTable label="実行の一覧" data={RUNS} columns={COLUMNS} rowData={(run) => ({ "data-run": run.id })} />,
    );
    expect(container.querySelectorAll("[data-run]")).toHaveLength(3);
  });

  it("行がないときは、空のときの文を出す", () => {
    render(<DataTable label="実行の一覧" data={[]} columns={COLUMNS} empty="まだ実行がありません" />);
    expect(screen.getByText("まだ実行がありません")).toBeInTheDocument();
  });
});
