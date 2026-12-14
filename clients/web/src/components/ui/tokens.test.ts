import { describe, expect, it } from "vitest";

// 見た目の決まり（デザイントークン）は styles.css の 1 か所だけ（#369、ADR 0051）。
// 部品が使う色の名前は、どれも styles.css に決めてあること（決めていない名前は、色が付かずに黙って抜ける）
const styles = Object.values(
  import.meta.glob<string>("../../styles.css", { query: "?raw", import: "default", eager: true }),
)[0];
const kit = import.meta.glob<string>("./*.tsx", { query: "?raw", import: "default", eager: true });
// 画面のすべてのソース（試験は除く）。色は意味の名前でだけ書く（#510、ADR 0094）
const sources = import.meta.glob<string>(
  ["../../**/*.tsx", "../../**/*.ts", "!../../**/*.test.*", "!../../lib/palette.ts"],
  {
    query: "?raw",
    import: "default",
    eager: true,
  },
);

/** Tailwind の色の名前（slate・cyan など）を直に使っているクラス。影（shadow-black）だけは許す */
const RAW_PALETTE =
  /(?<![\w-])(?:[a-z-]+:)*(?:bg|text|border|ring|divide|outline|decoration|placeholder|accent|from|to|via|fill|stroke)-(?:white|black|slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)(?:-\d+)?(?:\/[\w.[\]]+)?(?![\w-])/g;
/** 色の値を直に書いたもの（#0a0e16・rgba(…) など）。色は styles.css の変数で引く */
const RAW_VALUE = /#[0-9a-fA-F]{6}\b|rgba?\(\s*(?:255|148|100|34)\b/g;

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
  "success",
  "warning",
  "function",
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
      "hidden",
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

  it("ページと部品は、色の名前や値を直に書かない（意味の名前だけ）", () => {
    const found: string[] = [];
    for (const [path, source] of Object.entries(sources)) {
      for (const match of source.matchAll(RAW_PALETTE)) found.push(`${path}: ${match[0]}`);
      for (const match of source.matchAll(RAW_VALUE)) found.push(`${path}: ${match[0]}`);
    }
    expect(found).toEqual([]);
  });

  it("画面の地は明るい（暗い色の組は持たない）", () => {
    expect(styles).toMatch(/--background: #f4efe4;/);
    expect(styles).not.toMatch(/--background: #0a0e16;/);
  });
});
