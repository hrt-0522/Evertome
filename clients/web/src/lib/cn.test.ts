import { describe, expect, it } from "vitest";
import { cn } from "./cn";

// クラスをつなぐ関数の振る舞いを押さえる（#459）。中身を clsx＋tailwind-merge から npm の cn に替えても、同じ結果を返すこと
describe("cn", () => {
  it("同じ役のクラスは後のものが勝つ", () => {
    expect(cn("px-2 py-1", "px-4")).toBe("py-1 px-4");
    expect(cn("bg-primary", "bg-destructive")).toBe("bg-destructive");
    expect(cn("rounded-md", "rounded-lg")).toBe("rounded-lg");
  });

  it("うちの色の名前と文字の大きさは、役が違うので両方残る", () => {
    expect(cn("text-sm", "text-muted-foreground")).toBe("text-sm text-muted-foreground");
    expect(cn("text-success", "text-xs")).toBe("text-success text-xs");
    expect(cn("border-border", "border-2")).toBe("border-border border-2");
  });

  it("うちの色の名前どうしは、後のものが勝つ", () => {
    expect(cn("text-muted-foreground", "text-warning")).toBe("text-warning");
    expect(cn("ring-ring/50", "ring-destructive/20")).toBe("ring-destructive/20");
  });

  it("状態つきのクラスは、同じ状態どうしだけで比べる", () => {
    expect(cn("hover:bg-muted", "hover:bg-accent", "bg-card")).toBe("hover:bg-accent bg-card");
    expect(cn("focus-visible:ring-3", "focus-visible:ring-ring/50")).toBe(
      "focus-visible:ring-3 focus-visible:ring-ring/50",
    );
  });

  it("条件・配列・オブジェクトの形を受け取り、偽のものは抜く", () => {
    const active = true;
    const disabled = false;
    expect(cn("a", active && "b", disabled && "c", undefined, null, ["d", ["e"]], { f: true, g: false })).toBe(
      "a b d e f",
    );
  });
});
