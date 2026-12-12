import { describe, expect, it } from "vitest";
import { placeText, waitText } from "./statusBoard";

describe("状態の行の言葉（#379）", () => {
  it("今の場所は、章・ノード・役の名前で言う", () => {
    expect(placeText({ graph: "chapter", node: "write", label: "書く", role: "writer", chapter_id: "ch03" })).toBe(
      "ch03・書く（書く役）",
    );
    expect(placeText({ graph: "plan", node: "outline", label: "目次", role: null, chapter_id: null })).toBe("目次");
    expect(placeText(null)).toBe("ノードの切れ目");
  });

  it("利用枠の待ちは戻る時刻を添える", () => {
    expect(
      waitText({ kind: "quota", label: "利用枠の戻り待ち", until: "2026-12-12T15:00:00Z", reason: "上限" }),
    ).toMatch(/^利用枠の戻り待ち（.+まで）$/);
    expect(waitText({ kind: "person", label: "あなたの番", until: null, reason: null })).toBe("あなたの番");
  });
});
