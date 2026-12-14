import { describe, expect, it } from "vitest";
import type { Schemas } from "../../api/models";
import { localizeSpec } from "./localizedSpec";

const spec = {
  title: "要件書",
  schema: {
    type: "object",
    properties: {
      theme: { type: "string", title: "テーマ", description: "何についての本か" },
      style: { type: "string", title: "文体", enum: ["です・ます", "だ・である"] },
    },
    required: ["theme"],
  },
  first_message: "どんな本ですか。",
  translations: {
    en: {
      title: "Requirements doc",
      first_message: "What book?",
      fields: { theme: { title: "Theme", description: "What the book is about" }, style: { title: "Style" } },
      options: { style: { "です・ます": "Polite", "だ・である": "Plain" } },
      problems: { missing: "“{{field}}” is empty", scope_overlap: "In both: {{items}}" },
    },
  },
} as unknown as Schemas["IntakeSpecInfo"];

describe("要件書の形を画面の言語で言う（#460）", () => {
  it("英語なら、項目の名前・説明・選択肢・最初の質問を分野の設定の英語にする", () => {
    const english = localizeSpec(spec, "en");
    expect(english.title).toBe("Requirements doc");
    expect(english.schema.properties?.theme.title).toBe("Theme");
    expect(english.schema.properties?.theme.description).toBe("What the book is about");
    expect(english.schema.properties?.style.enumLabels).toEqual({ "です・ます": "Polite", "だ・である": "Plain" });
    expect(english.schema.required).toEqual(["theme"]);
    expect(english.message("どんな本ですか。")).toBe("What book?");
    expect(english.message("エージェントの答え")).toBe("エージェントの答え");
  });

  it("検査の結果は code と値から言い直す。英語がない code は日本語の文のまま", () => {
    const english = localizeSpec(spec, "en");
    expect(
      english.problems([
        { code: "missing", values: { field: "theme" }, text: "「テーマ」が埋まっていません" },
        { code: "scope_overlap", values: { items: "A" }, text: "両方にある：A" },
        { code: "other", values: {}, text: "ほかの検査" },
      ]),
    ).toEqual(["“Theme” is empty", "In both: A", "ほかの検査"]);
  });

  it("日本語なら、サーバーの形と文のまま", () => {
    const japanese = localizeSpec(spec, "ja");
    expect(japanese.title).toBe("要件書");
    expect(japanese.schema.properties?.theme.title).toBe("テーマ");
    expect(
      japanese.problems([{ code: "missing", values: { field: "theme" }, text: "「テーマ」が埋まっていません" }]),
    ).toEqual(["「テーマ」が埋まっていません"]);
  });
});
