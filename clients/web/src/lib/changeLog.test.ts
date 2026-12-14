import { describe, expect, it } from "vitest";
import { changeText, publishedLabels } from "./changeLog";

describe("変更の記録の言葉（#239）", () => {
  it("章ごとに、足した・直した・消したと、まとまりの数を言う", () => {
    const base = { chapter_id: "ch01", number: 1, title: "はじめに", added: 2, removed: 1 };
    expect(changeText({ ...base, status: "changed" })).toBe("直した（+2・−1）");
    expect(changeText({ ...base, status: "added", removed: 0 })).toBe("足した（+2）");
    expect(changeText({ ...base, status: "removed", added: 0 })).toBe("消した（−1）");
  });

  it("その記録を出した公開の先を、名前で言う（同じ記録を両方に出せば両方）", () => {
    const deployment = (
      environment: "preview" | "production",
      version: string,
      status: "succeeded" | "failed" = "succeeded",
    ) => ({
      environment,
      book_version: version,
      status,
    });
    const history = [
      deployment("preview", "v1"),
      deployment("production", "v1"),
      deployment("preview", "v2", "failed"),
    ];
    expect(publishedLabels(history, "v1")).toEqual(["テスト公開に出した", "公開に出した"]);
    expect(publishedLabels(history, "v2")).toEqual([]);
  });
});
