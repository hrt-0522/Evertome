import { describe, expect, it } from "vitest";
// 中身を文字として読む（Vite の ?raw）
const raw = Object.values(
  import.meta.glob<string>("./models.ts", { query: "?raw", import: "default", eager: true }),
)[0];

// 説明の文は見ない（「interface を足さない」と書いてあるため）
const source = raw.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");

// models.ts は schema.d.ts の型に名前を付けるだけ。形を手で書き足していないこと（#352）

describe("models.ts", () => {
  it("interface も、オブジェクトの形の型も書かない", () => {
    expect(source).not.toMatch(/\binterface\b/);
    expect(source).not.toMatch(/=\s*\{/);
    expect(source).not.toMatch(/&\s*\{/);
  });

  it("export する型は、どれも schema.d.ts の型から取る", () => {
    const exports = source.split("\n").filter((line: string) => line.startsWith("export type "));
    expect(exports.length).toBeGreaterThan(0);
    for (const line of exports) expect(line).toMatch(/^export type \w+ = (NonNullable<)?\w+\[/);
  });
});
