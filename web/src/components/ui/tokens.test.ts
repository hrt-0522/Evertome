import { describe, expect, it } from "vitest";

// 見た目の決まり（デザイントークン）は styles.css の 1 か所だけ（#369、ADR 0051）。
// 部品が使う色の名前は、どれも styles.css に決めてあること（決めていない名前は、色が付かずに黙って抜ける）
const styles = Object.values(
  import.meta.glob<string>("../../styles.css", { query: "?raw", import: "default", eager: true }),
)[0];
const kit = import.meta.glob<string>("./*.tsx", { query: "?raw", import: "default", eager: true });

const SEMANTIC = [
  "background",
  "foreground",
  "primary",
  "secondary",
  "muted",
  "accent",
  "destructive",
  "border",
  "input",
  "ring",
  "card",
  "popover",
];

describe("デザイントークン", () => {
  it("意味の名前の色が、どれも決めてある", () => {
    for (const name of SEMANTIC) expect(styles).toMatch(new RegExp(`--color-${name}:`));
  });

  it("部品が使う色の名前は、どれも決めてある", () => {
    const used = new Set<string>();
    for (const source of Object.values(kit)) {
      for (const match of source.matchAll(/\b(?:bg|text|border|ring|outline|fill)-([a-z]+(?:-[a-z]+)?)(?=[\s/"'])/g)) {
        used.add(match[1]);
      }
    }
    const builtIn = new Set([
      "transparent",
      "current",
      "white",
      "black",
      "none",
      "sm",
      "xs",
      "base",
      "lg",
      "xl",
      "left",
      "right",
      "center",
      "pretty",
      "balance",
      "wrap",
      "clip",
      "clip-padding",
      "dashed",
      "2",
      "x",
      "y",
      "b",
      "l",
      "r",
      "t",
    ]);
    const undefinedNames = [...used].filter((name) => !builtIn.has(name) && !styles.includes(`--color-${name}:`));
    expect(undefinedNames).toEqual([]);
  });
});
