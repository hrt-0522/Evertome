import { i18n } from "../i18n";
import { spanNoteText } from "../i18n/vocab";
import type { Span } from "../api/models";

export const ATTR = {
  kind: "graphloop.kind",
  graph: "graphloop.graph",
  node: "graphloop.node",
  nodeKind: "graphloop.node_kind",
  outcome: "graphloop.outcome",
  edge: "graphloop.edge",
  note: "graphloop.note",
  agent: "gen_ai.agent.name",
  tool: "gen_ai.tool.name",
  skill: "gen_ai.skill.name",
  input: "gen_ai.usage.input_tokens",
  output: "gen_ai.usage.output_tokens",
  cacheRead: "gen_ai.usage.cache_read.input_tokens",
  cacheCreation: "gen_ai.usage.cache_creation.input_tokens",
  cost: "graphloop.cost_usd",
  turns: "graphloop.num_turns",
  sessionLog: "graphloop.session_log",
  conversation: "gen_ai.conversation.id",
  skillsConfigured: "graphloop.skills.configured",
  skillsLoaded: "graphloop.skills.loaded",
  skillsUsed: "graphloop.skills.used",
  toolsLoaded: "graphloop.tools.loaded",
  waitUntil: "graphloop.wait.until",
  errorType: "error.type",
} as const;

export type SpanKind = "run" | "graph" | "node" | "agent" | "chat" | "tool" | "wait";

export function kindOf(span: Span): SpanKind {
  return (span.attributes[ATTR.kind] as SpanKind) ?? "node";
}

export function num(span: Span, key: string): number {
  return Number(span.attributes[key] ?? 0);
}

export interface SpanRow {
  span: Span;
  depth: number;
  running: boolean;
  hasChildren: boolean;
}

/**
 * 終わったスパンと、いま開いているスパンを合わせて木にし、表示する順に並べる。
 * 同じ ID があれば終わったほうを使う。
 */
export function buildRows(finished: Span[], open: Span[], collapsed: Set<string>, hidden: Set<SpanKind>): SpanRow[] {
  const byId = new Map<string, { span: Span; running: boolean }>();
  for (const span of open) byId.set(span.span_id, { span, running: true });
  for (const span of finished) byId.set(span.span_id, { span, running: false });

  const children = new Map<string | null, Span[]>();
  for (const { span } of byId.values()) {
    const parent = span.parent_span_id && byId.has(span.parent_span_id) ? span.parent_span_id : null;
    children.set(parent, [...(children.get(parent) ?? []), span]);
  }
  for (const list of children.values()) list.sort((a, b) => a.start_time.localeCompare(b.start_time));

  const rows: SpanRow[] = [];
  const visit = (parent: string | null, depth: number) => {
    for (const span of children.get(parent) ?? []) {
      const visible = !hidden.has(kindOf(span));
      const kids = children.get(span.span_id) ?? [];
      if (visible) {
        rows.push({ span, depth, running: byId.get(span.span_id)!.running, hasChildren: kids.length > 0 });
      }
      if (!collapsed.has(span.span_id)) visit(span.span_id, visible ? depth + 1 : depth);
    }
  };
  visit(null, 0);
  return rows;
}

export interface TimelineEvent {
  time: string;
  kind: "edge" | "denied" | "rate" | "skill" | "violation" | "error";
  text: string;
}

/** スパンの出来事から「最近の出来事」を作る（新しい順） */
export function recentEvents(spans: Span[], limit = 14): TimelineEvent[] {
  const events: TimelineEvent[] = [];
  for (const span of spans) {
    for (const event of span.events) {
      const attributes = event.attributes ?? {};
      if (event.name === "edge.taken") {
        const note = span.attributes[ATTR.note] ? ` · ${spanNoteText(span.attributes).slice(0, 60)}` : "";
        events.push({
          time: event.time,
          kind: "edge",
          text: i18n.t("timeline.edge", { edge: attributes.edge, outcome: attributes.outcome, note }),
        });
      } else if (event.name === "guard.denied") {
        if (kindOf(span) === "agent") {
          events.push({
            time: event.time,
            kind: "denied",
            text: i18n.t("timeline.denied", { tool: attributes.tool, reason: attributes.reason }),
          });
        }
      } else if (event.name === "rate_limited") {
        events.push({
          time: event.time,
          kind: "rate",
          text: i18n.t("timeline.rate", {
            action: attributes.action === "pause" ? i18n.t("timeline.pause") : i18n.t("timeline.wait"),
          }),
        });
      } else if (event.name === "skill.missing" || event.name === "skill.unused") {
        events.push({
          time: event.time,
          kind: "skill",
          text: i18n.t(event.name === "skill.missing" ? "timeline.skillMissing" : "timeline.skillUnused", {
            skills: (attributes.skills as string[] | undefined)?.join(", "),
          }),
        });
      } else if (event.name === "role.violation") {
        events.push({ time: event.time, kind: "violation", text: String(attributes.reason) });
      }
    }
    if (span.status === "error" && span.attributes[ATTR.errorType]) {
      events.push({
        time: span.end_time ?? span.start_time,
        kind: "error",
        text: `${span.name}：${span.attributes[ATTR.errorType]}`,
      });
    }
  }
  return events.sort((a, b) => b.time.localeCompare(a.time)).slice(0, limit);
}
