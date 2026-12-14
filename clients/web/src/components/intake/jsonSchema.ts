import type { Schemas } from "../../api/models";

/**
 * 要件書の項目の形（JSON Schema）を読むための見方。
 *
 * API では自由な形（JsonSchemaDocument）として届く。画面が使うのは下の項目だけなので、
 * 読む側の見方としてここに置く（API の型を手で書き直すものではない。#352）。
 */
export interface JsonSchema {
  type?: string;
  title?: string;
  enum?: string[];
  /** 選択肢の言い方（値 → 言い方）。画面の言語で付ける（#460）。なければ値のまま */
  enumLabels?: Record<string, string>;
  items?: JsonSchema;
  properties?: Record<string, JsonSchema>;
  required?: string[];
  description?: string;
}

export function readJsonSchema(document: Schemas["JsonSchemaDocument"]): JsonSchema {
  return document as JsonSchema;
}
