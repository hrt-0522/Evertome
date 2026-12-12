import { i18n } from ".";
import graphsEnglish from "./locales/graphs.en.json";

/**
 * サーバーが ID で返す言葉を、画面の言語で言う（#440、ADR 0078）。
 *
 * API は日本語の名前（`*_label`）と ID の両方を返す。CLI・MCP は日本語の名前をそのまま使い、
 * 画面は ID から辞書で引く。グラフ・ノード・矢印の名前はグラフの定義が日本語を持つので、
 * 英語だけを locales/graphs.en.json に置く（足りないものは tests/application/test_graph_dictionary.py が見つける）。
 */

interface GraphText {
  label: string;
  nodes: Record<string, string>;
  edges: Record<string, string>;
}

const GRAPH_TEXT: Record<string, Record<string, GraphText>> = { en: graphsEnglish };

function graphText(graph: string | null | undefined): GraphText | undefined {
  if (!graph) return undefined;
  return GRAPH_TEXT[i18n.language]?.[graph];
}

/** グラフ（フェーズ・仕事の単位）の名前。辞書になければサーバーの名前、それもなければ ID */
export function graphName(graph: string | null | undefined, fallback: string | null | undefined): string {
  return graphText(graph)?.label ?? fallback ?? graph ?? "";
}

/** ノードの名前（終わりのノードは実行の結果の名前にもなる） */
export function nodeName(
  graph: string | null | undefined,
  node: string | null | undefined,
  fallback: string | null | undefined,
): string {
  return (node ? graphText(graph)?.nodes[node] : undefined) ?? fallback ?? node ?? "";
}

/** 矢印の名前 */
export function edgeName(graph: string, source: string, on: string, fallback: string | null | undefined): string {
  return graphText(graph)?.edges[`${source}:${on}`] ?? fallback ?? "";
}

/** 組み立てたキーで引く（キーの型はあとで i18n.exists で確かめる） */
function translate(key: string, options?: Record<string, unknown>): string {
  return (i18n.t as unknown as (key: string, options?: Record<string, unknown>) => string)(key, options);
}

function pick(group: string, id: string | null | undefined, fallback?: string | null): string {
  if (!id) return fallback ?? "";
  const key = `${group}.${id}`;
  return i18n.exists(key) ? translate(key) : (fallback ?? id);
}

/** 章・表紙の状態。これからの章で素材を待っていれば「素材待ち」 */
export function chapterStatusName(status: string, waitingFor: readonly string[] | null | undefined): string {
  if (status === "todo" && waitingFor?.length) return i18n.t("vocab.chapterStatus.waitingAssets");
  return pick("vocab.chapterStatus", status);
}

export const revisionStatusName = (status: string) => pick("vocab.revisionStatus", status);
export const revisionSourceName = (source: string) => pick("vocab.revisionSource", source);
export const revisionKindName = (kind: string) => pick("vocab.revisionKind", kind);
export const resourceKindName = (kind: string) => pick("vocab.resourceKind", kind);
export const waitName = (kind: string) => pick("vocab.wait", kind);
export const backupName = (state: string) => pick("vocab.backup", state);
export const publishTargetName = (target: string) => pick("vocab.publishTarget", target);
export const yourTurnTitle = (id: string, fallback?: string) => pick("vocab.yourTurn", id, fallback);

/** 修正項目で選べるページの名前（表紙・第 N 章 題・付録 A 題） */
export function revisionPageName(page: {
  kind: string;
  number: string | null;
  title: string | null;
  label: string;
}): string {
  if (page.kind === "cover") return i18n.t("vocab.page.cover");
  if (page.kind === "chapter" || page.kind === "appendix")
    return i18n.t(`vocab.page.${page.kind}`, { number: page.number ?? "", title: page.title ?? "" });
  return page.label;
}

/** トレース（仕事の単位 1 つ）の名前：章や修正項目の試行。どちらでもなければグラフの試行 */
export function traceName(trace: {
  unit: string;
  chapter_id: string | null;
  revision_id: string | null;
  attempt: number | null;
  label: string;
}): string {
  const subject = trace.unit === "revision" ? trace.revision_id : trace.chapter_id;
  if (!subject) return i18n.t("vocab.trace.graph", { graph: graphName(trace.unit, trace.unit) });
  return trace.attempt === null
    ? i18n.t("vocab.trace.subject", { subject })
    : i18n.t("vocab.trace.attempt", { subject, attempt: trace.attempt });
}

/**
 * 失敗の文。日本語はサーバーの detail（値の入った細かい文）をそのまま見せ、ほかの言語は
 * code ごとの決まった文にする（値を差し込む文は #460）。
 */
export function problemMessage(code: string | null, detail: string): string {
  if (i18n.language === "ja" || !code) return detail;
  const key = `problem.${code}`;
  return i18n.exists(key) ? translate(key) : i18n.t("problem.unknown", { code });
}
