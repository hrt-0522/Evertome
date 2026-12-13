import { describe, expect, it } from "vitest";
import { backupText, placeText, publishText, waitText } from "./statusBoard";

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
      waitText({
        kind: "quota",
        label: "利用枠の戻り待ち",
        until: "2026-12-12T15:00:00Z",
        reason: "上限",
        reason_code: null,
        reason_values: {},
      }),
    ).toMatch(/^利用枠の戻り待ち（.+まで）$/);
    expect(
      waitText({
        kind: "person",
        label: "あなたの番",
        until: null,
        reason: null,
        reason_code: null,
        reason_values: {},
      }),
    ).toBe("あなたの番");
  });
});

describe("控えと公開の言葉（#101）", () => {
  const backup = { state: "ok" as const, label: "済み", last_push_at: null, unpushed: 0, error: null };

  it("控えは、未設定・送っていない数・送れなかったを言い分ける", () => {
    expect(backupText({ ...backup, state: "none", label: "未設定" })).toBe("未設定");
    expect(backupText({ ...backup, state: "behind", label: "送っていない記録あり", unpushed: 3 })).toBe(
      "送っていない記録 3 件",
    );
    expect(backupText({ ...backup, state: "error", label: "送れなかった", error: "拒否" })).toBe("送れなかった");
    expect(backupText({ ...backup, last_push_at: "2026-12-11T00:00:00Z" })).toMatch(/^済み（.+）$/);
    expect(backupText(backup)).toBe("済み");
  });

  it("公開は、出した時刻と、そのあとに直した記録の数を言う", () => {
    const item = {
      target: "production" as const,
      label: "公開",
      deployed_at: null,
      book_version: null,
      changes_since: null,
    };
    expect(publishText(item)).toBe("まだ出していない");
    const out = { ...item, deployed_at: "2026-12-11T00:00:00Z", book_version: "a".repeat(40), changes_since: 0 };
    expect(publishText(out)).not.toMatch(/直した/);
    expect(publishText({ ...out, changes_since: 4 })).toMatch(/・あとで直した記録 4 件$/);
  });
});
