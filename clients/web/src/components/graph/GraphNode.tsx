import { useTranslation } from "react-i18next";
import { Handle, type NodeProps, Position } from "@xyflow/react";
import { Bot, Boxes, CircleStop, FunctionSquare } from "lucide-react";
import type { GraphNode as GraphNodeDef } from "../../api/models";
import { formatDuration } from "../../lib/format";

export type NodeState = "running" | "active" | "visited" | "idle";

export interface FlowNodeData extends Record<string, unknown> {
  def: GraphNodeDef;
  state: NodeState;
  visits: number;
  seconds: number;
  lastOutcome: string | null;
  runningFor: number | null;
}

const ICONS = { agent: Bot, function: FunctionSquare, subgraph: Boxes, end: CircleStop };

export function GraphNodeView({ data, selected }: NodeProps) {
  const { t } = useTranslation();
  const { def, state, visits, seconds, lastOutcome, runningFor } = data as FlowNodeData;
  const Icon = ICONS[def.kind];

  if (def.kind === "end") {
    const tone = /fail|error|blocked|stop/i.test(def.id)
      ? "text-destructive ring-destructive/30"
      : "text-success ring-success/30";
    return (
      <div
        className={`bg-muted flex h-12 w-[196px] items-center justify-center gap-2 rounded-full font-mono text-xs ring-1 ${tone} ${state === "visited" ? "bg-accent" : ""}`}
      >
        <Handle type="target" position={Position.Left} />
        <Icon size={14} />
        {def.label || def.id}
      </div>
    );
  }

  const ring =
    state === "running"
      ? "ring-2 ring-primary running-node"
      : state === "active"
        ? "ring-1 ring-primary/60"
        : state === "visited"
          ? "ring-1 ring-border"
          : "ring-1 ring-border opacity-70";
  const accent =
    def.kind === "agent"
      ? "text-function bg-function/10"
      : def.kind === "subgraph"
        ? "text-warning bg-warning/10"
        : "text-foreground bg-muted";

  return (
    <div
      className={`bg-card/90 w-[196px] rounded-xl px-3 py-2.5 backdrop-blur ${ring} ${selected ? "outline-primary/60 outline outline-1" : ""}`}
    >
      <Handle type="target" position={Position.Left} />
      <div className="flex items-center gap-2">
        <div className={`grid h-6 w-6 shrink-0 place-items-center rounded-md ${accent}`}>
          <Icon size={13} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-foreground truncate text-[12.5px] font-semibold">{def.label || def.id}</div>
          <div className="text-muted-foreground truncate text-[10px]">
            {t(`graph.kind.${def.kind}`)}
            {def.role ? ` · ${def.role}` : def.subgraph ? ` · ${def.subgraph}` : ""}
          </div>
        </div>
      </div>
      <div className="text-muted-foreground mt-2 flex items-center justify-between font-mono text-[10.5px]">
        {state === "running" && runningFor !== null ? (
          <span className="text-primary">● {formatDuration(runningFor)}</span>
        ) : (
          <span>{visits > 0 ? `×${visits} · ${formatDuration(seconds)}` : "—"}</span>
        )}
        {lastOutcome && <span className="bg-muted text-foreground rounded px-1.5">{lastOutcome}</span>}
      </div>
      <Handle type="source" position={Position.Right} />
    </div>
  );
}
