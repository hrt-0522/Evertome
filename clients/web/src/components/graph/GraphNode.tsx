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
      ? "text-rose-300 ring-rose-400/30"
      : "text-lime-300 ring-lime-400/30";
    return (
      <div
        className={`flex h-12 w-[196px] items-center justify-center gap-2 rounded-full bg-white/[0.03] font-mono text-xs ring-1 ${tone} ${state === "visited" ? "bg-white/[0.07]" : ""}`}
      >
        <Handle type="target" position={Position.Left} />
        <Icon size={14} />
        {def.label || def.id}
      </div>
    );
  }

  const ring =
    state === "running"
      ? "ring-2 ring-cyan-300 running-node"
      : state === "active"
        ? "ring-1 ring-cyan-400/60"
        : state === "visited"
          ? "ring-1 ring-white/15"
          : "ring-1 ring-white/5 opacity-70";
  const accent =
    def.kind === "agent"
      ? "text-violet-300 bg-violet-400/10"
      : def.kind === "subgraph"
        ? "text-amber-300 bg-amber-400/10"
        : "text-slate-300 bg-white/5";

  return (
    <div
      className={`w-[196px] rounded-xl bg-[#0f1522]/90 px-3 py-2.5 backdrop-blur ${ring} ${selected ? "outline outline-1 outline-cyan-300/60" : ""}`}
    >
      <Handle type="target" position={Position.Left} />
      <div className="flex items-center gap-2">
        <div className={`grid h-6 w-6 shrink-0 place-items-center rounded-md ${accent}`}>
          <Icon size={13} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="truncate text-[12.5px] font-semibold text-slate-100">{def.label || def.id}</div>
          <div className="text-muted-foreground truncate text-[10px]">
            {t(`graph.kind.${def.kind}`)}
            {def.role ? ` · ${def.role}` : def.subgraph ? ` · ${def.subgraph}` : ""}
          </div>
        </div>
      </div>
      <div className="mt-2 flex items-center justify-between font-mono text-[10.5px] text-slate-400">
        {state === "running" && runningFor !== null ? (
          <span className="text-cyan-300">● {formatDuration(runningFor)}</span>
        ) : (
          <span>{visits > 0 ? `×${visits} · ${formatDuration(seconds)}` : "—"}</span>
        )}
        {lastOutcome && <span className="rounded bg-white/5 px-1.5 text-slate-300">{lastOutcome}</span>}
      </div>
      <Handle type="source" position={Position.Right} />
    </div>
  );
}
