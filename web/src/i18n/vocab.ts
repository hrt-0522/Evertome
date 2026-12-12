import { i18n } from ".";
import graphsEnglish from "./locales/graphs.en.json";
import notesEnglish from "./locales/notes.en.json";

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

/**
 * 実行の待つわけ。日本語は記録の文（細かい理由が入る）、ほかの言語は code の言い方（#466）。
 * code のない前の記録は文のまま。
 */
export function waitReasonText(
  reason: string | null | undefined,
  code?: string | null,
  values?: Record<string, string>,
): string {
  if (!reason) return "";
  if (i18n.language === "ja" || !code) return reason;
  const key = `vocab.waitReason.${code}`;
  return i18n.exists(key) ? translate(key, values ?? {}) : reason;
}

/** ループの知らせ。code の言い方に、フェーズ（グラフの ID）の名前を差し込む。code がなければ文のまま（#466） */
export function loopMessageText(status: {
  message: string;
  message_code?: string | null;
  message_values?: Record<string, string>;
}): string {
  const code = status.message_code;
  const key = code ? `vocab.loopMessage.${code}` : null;
  if (!key || !i18n.exists(key)) return status.message;
  const values = Object.fromEntries(
    Object.entries(status.message_values ?? {}).map(([name, graph]) => [name, graphName(graph, graph)]),
  );
  return translate(key, values);
}

interface HistoryEntryWords {
  event: string;
  note: string;
  event_code: string | null;
  event_values: Record<string, string>;
  note_code: string | null;
  note_values: Record<string, string>;
}

/** 修正項目の履歴の出来事（足した・状態・書き直し）。code がなければ記録の文のまま（#466） */
export function historyEventName(entry: HistoryEntryWords): string {
  const code = entry.event_code;
  if (code === "added")
    return i18n.t("vocab.revisionEvent.added", { source: revisionSourceName(entry.event_values.source ?? "") });
  if (code === "rewrite") return i18n.t("vocab.revisionEvent.rewrite");
  if (code && i18n.exists(`vocab.revisionStatus.${code}`)) return revisionStatusName(code);
  return entry.event;
}

/** 履歴のメモ。決まった文（code あり）は言語の言い方、人や役が書いたメモは中身のまま */
export function historyNoteText(entry: HistoryEntryWords): string {
  const key = entry.note_code ? `vocab.revisionNote.${entry.note_code}` : null;
  return key && i18n.exists(key) ? translate(key, entry.note_values) : entry.note;
}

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

interface NoteDictionary {
  notes: Record<string, string>;
  words: Record<string, Record<string, string>>;
}

const NOTE_TEXT: Record<string, NoteDictionary> = { en: notesEnglish };

/** メモに入れた値：文字・数・並び・中に入ったメモ（domain/node_notes.py と同じ形） */
type NoteValue = string | number | boolean | null | NoteValue[] | { code: string; values: Record<string, NoteValue> };

function isNote(value: NoteValue): value is { code: string; values: Record<string, NoteValue> } {
  return typeof value === "object" && value !== null && !Array.isArray(value) && "code" in value;
}

function fill(dictionary: NoteDictionary, code: string, values: Record<string, NoteValue>): string | null {
  const template = dictionary.notes[code];
  if (template === undefined) return null;
  return template.replace(/\{(\w+)\}/g, (_, name: string) => noteValueText(dictionary, name, values[name] ?? ""));
}

function noteValueText(dictionary: NoteDictionary, name: string, value: NoteValue): string {
  if (isNote(value)) return fill(dictionary, value.code, value.values) ?? "";
  if (Array.isArray(value)) {
    const parts = value.map((part) => noteValueText(dictionary, name, part));
    return value.every((part) => isNote(part)) ? parts.join("") : parts.join(", ");
  }
  const text = String(value ?? "");
  if (name === "chapter_status") {
    if (text === "waiting_assets") return chapterStatusName("todo", ["asset"]);
    if (text === "failed") return dictionary.notes.chapter_failed ?? text;
    return chapterStatusName(text, null);
  }
  if (name === "item_status") return revisionStatusName(text);
  return dictionary.words[name]?.[text] ?? text;
}

/**
 * ループのノードの結果のメモと、章のメモ（#470）。日本語は記録の文、ほかの言語は code の言い方に
 * 値を差し込む（locales/notes.en.json）。code のないメモ（役が書いた文・前の記録）は文のまま。
 */
export function noteText(entry: {
  note: string;
  note_code?: string | null;
  note_values?: Record<string, unknown> | null;
}): string {
  const dictionary = NOTE_TEXT[i18n.language];
  if (!dictionary || !entry.note_code) return entry.note;
  return fill(dictionary, entry.note_code, (entry.note_values ?? {}) as Record<string, NoteValue>) ?? entry.note;
}

/** スパンに残したノードのメモ（graphloop.note・note_code・note_values） */
export function spanNoteText(attributes: Record<string, unknown>): string {
  const note = String(attributes["graphloop.note"] ?? "");
  const code = attributes["graphloop.note_code"];
  if (typeof code !== "string" || !code) return note;
  let values: Record<string, unknown> = {};
  try {
    values = JSON.parse(String(attributes["graphloop.note_values"] ?? "{}")) as Record<string, unknown>;
  } catch {
    return note;
  }
  return noteText({ note, note_code: code, note_values: values });
}
