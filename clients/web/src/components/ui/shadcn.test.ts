import { describe, expect, it } from "vitest";
import { Button } from "@/components/ui/button";

// shadcn/ui の基本の部品は、shadcn の CLI で入れたままの形で持つ（#400、ADR 0080）。
// CLI の設定（components.json）と、CLI が出す形（import の先・クラスの書き方）から外れていないことを確かめる。
// 上流との中身の差は、ネットにつないで `npm run ui:diff` で見る（ここでは外に出ない）
const SHADCN_PARTS = [
  "alert",
  "badge",
  "button",
  "card",
  "dialog",
  "dropdown-menu",
  "input",
  "sheet",
  "table",
  "tabs",
  "textarea",
];

const raw = (files: Record<string, string>) =>
  Object.fromEntries(Object.entries(files).map(([path, text]) => [path.split("/").pop()!, text]));
const rootFiles = raw(
  import.meta.glob<string>(
    ["../../../components.json", "../../../tsconfig.json", "../../../.prettierignore", "../../../package.json"],
    {
      query: "?raw",
      import: "default",
      eager: true,
    },
  ),
);
const parts = raw(import.meta.glob<string>("./*.tsx", { query: "?raw", import: "default", eager: true }));

describe("shadcn の CLI の設定", () => {
  it("components.json は Base UI 版・style-vega で、置き場所は今のまま", () => {
    const config = JSON.parse(rootFiles["components.json"]);
    expect(config.style).toBe("base-vega");
    expect(config.tsx).toBe(true);
    expect(config.rsc).toBe(false);
    expect(config.tailwind.css).toBe("src/styles.css");
    expect(config.iconLibrary).toBe("lucide");
    expect(config.aliases).toMatchObject({ components: "@/components", ui: "@/components/ui", utils: "@/lib/cn" });
  });

  it("CLI が出す @/ の import が、型の検査でもビルドでも src/ を指す", () => {
    const tsconfig = JSON.parse(rootFiles["tsconfig.json"]);
    expect(tsconfig.compilerOptions.paths).toEqual({ "@/*": ["./src/*"] });
    expect(Button).toBeTypeOf("function");
  });

  it("CLI で入れた部品は prettier で書き直さない（上流との差に整形の差が混ざらないように）", () => {
    const ignored = rootFiles[".prettierignore"].split("\n").map((line) => line.trim());
    for (const name of SHADCN_PARTS) expect(ignored).toContain(`src/components/ui/${name}.tsx`);
  });
});

describe("上流との差を見る道具", () => {
  it("npm run ui:diff は CLI で入れた部品を全部見る", () => {
    const diff: string = JSON.parse(rootFiles["package.json"]).scripts["ui:diff"];
    expect(
      diff
        .match(/for part in ([a-z -]+);/)?.[1]
        .trim()
        .split(" "),
    ).toEqual(SHADCN_PARTS);
  });
});

describe.each(SHADCN_PARTS)("CLI で入れた部品 %s", (name) => {
  const source = parts[`${name}.tsx`];

  it("cn は npm の cn から、ほかの部品は @/components/ui から読む（CLI の出す形）", () => {
    expect(source).toContain('import { cn } from "cn"');
    expect(source).not.toMatch(/from "\.\.?\//);
  });

  it("クラスの文字に、手で置き換えた跡（前後の空白）がない", () => {
    const classStrings = [...source.matchAll(/"([^"\n]*(?:bg-|text-|px-|rounded)[^"\n]*)"/g)].map((match) => match[1]);
    for (const classes of classStrings) expect(classes).toBe(classes.trim());
  });
});
