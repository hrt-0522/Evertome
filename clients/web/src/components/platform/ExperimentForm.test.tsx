// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { ExperimentForm } from "./ExperimentForm";

const candidates = [
  { provider: "claude", family: "sonnet", model_id: "s", latest: true, roles: ["writer"], efforts: [], version: null },
  {
    provider: "codex",
    family: "Example",
    model_id: "c",
    latest: false,
    roles: ["content_reviewer", "writer"],
    efforts: ["high"],
    version: null,
  },
];
const load = vi
  .fn()
  .mockResolvedValue([
    { candidates, defaults: { production: { writer: "original", content_reviewer: "review" } }, errors: {} },
    { items: [{ ref: "set@1", title: "Set" }] },
  ]);
it("reviews choices, resets effort and shows saved IDs", async () => {
  const create = vi
    .fn()
    .mockResolvedValue({ books: [{ id: "created", resolved_models: { writer: "s", content_reviewer: "c" } }] });
  render(<ExperimentForm load={load} create={create} />);
  fireEvent.click(screen.getByText("実験を作成"));
  const writer = await screen.findByLabelText("writer 提供元");
  fireEvent.change(writer, { target: { value: "codex" } });
  fireEvent.change(screen.getByLabelText("writer 推論"), { target: { value: "high" } });
  fireEvent.change(writer, { target: { value: "claude" } });
  fireEvent.change(screen.getByLabelText("content_reviewer 提供元"), { target: { value: "codex" } });
  fireEvent.click(screen.getByText("構成を確認"));
  fireEvent.click(screen.getByText("この構成で作成"));
  expect(await screen.findByText("created")).toBeVisible();
  expect(create.mock.calls[0][0].overrides).toEqual({
    writer: { provider: "claude", family: "sonnet", policy: "latest" },
    content_reviewer: { provider: "codex", family: "Example", policy: "fixed", version: "c" },
  });
  expect(screen.queryByLabelText("writer 提供元")).toBeNull();
});
it("reports catalog failure", async () => {
  render(<ExperimentForm load={vi.fn().mockRejectedValue(new Error("private"))} />);
  fireEvent.click(screen.getByText("実験を作成"));
  expect(await screen.findByRole("alert")).toHaveTextContent("再取得");
  expect(screen.queryByText("private")).toBeNull();
});
