import type { Schemas } from "../../api/models";
import { readJsonSchema, type JsonSchema } from "./jsonSchema";

/**
 * 要件書の形を画面の言語で言う（#460、ADR 0081）。日本語は分野の設定の schema のまま。
 * ほかの言語は、同じ分野の設定が持つ言い方（translations）で、項目の名前・説明・選択肢の言い方・
 * 最初の質問・検査の文を置き換える。要件書の中身（値）は本の言語のまま。
 */
export interface LocalizedSpec {
  title: string;
  schema: JsonSchema;
  /** 会話の文。分野の設定の最初の質問なら、その言語の言い方にする */
  message: (text: string) => string;
  /** 確定を止めている検査の結果を、その言語の文にする */
  problems: (details: Schemas["RequirementsProblem"][]) => string[];
}

function fill(template: string, values: Record<string, string>): string {
  return template.replace(/\{\{(\w+)\}\}/g, (_, name: string) => values[name] ?? "");
}

export function localizeSpec(spec: Schemas["IntakeSpecInfo"], language: string): LocalizedSpec {
  const schema = readJsonSchema(spec.schema);
  const text = spec.translations?.[language];
  if (!text) {
    return {
      title: spec.title,
      schema,
      message: (message) => message,
      problems: (details) => details.map((d) => d.text),
    };
  }
  const properties = Object.fromEntries(
    Object.entries(schema.properties ?? {}).map(([key, field]) => {
      const names = text.fields[key];
      return [
        key,
        {
          ...field,
          title: names?.title ?? field.title,
          description: names?.description ?? field.description,
          enumLabels: text.options[key] ?? field.enumLabels,
        },
      ];
    }),
  );
  const localized: JsonSchema = { ...schema, properties };
  const fieldTitle = (key: string) => properties[key]?.title ?? key;
  return {
    title: text.title,
    schema: localized,
    message: (message) => (message === spec.first_message ? text.first_message : message),
    problems: (details) =>
      details.map((detail) => {
        const template = text.problems[detail.code];
        if (!template) return detail.text;
        const values =
          detail.code === "missing"
            ? { ...detail.values, field: fieldTitle(detail.values.field ?? "") }
            : detail.values;
        return fill(template, values);
      }),
  };
}
