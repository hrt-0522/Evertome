import { AlertTriangle, Bot, ChevronRight, Coins, Cpu, Footprints, Hourglass, Layers, Timer } from "lucide-react";
import { useMemo, useState } from "react";
import type { RunData } from "../api/useRunData";
import { GraphView } from "../components/graph/GraphView";
import { KIND_STYLE } from "../components/trace/Waterfall";
import { Pill } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { StatCard } from "../components/ui/StatCard";
import { formatClock, formatDuration, formatTokens, formatUsd, secondsBetween } from "../lib/format";
import { ATTR, type TimelineEvent, kindOf, recentEvents } from "../lib/spans";

const LIVE = new Set(["running", "waiting"]);

const EVENT_TONE: Record<TimelineEvent["kind"], string> = {
  edge: "text-cyan-300",
  denied: "text-rose-300",
  rate: "text-amber-300",
  skill: "text-amber-300",
  violation: "text-rose-300",
  error: "text-rose-300",
};

export function OverviewPage({ data, now }: { data: RunData; now: number }) {
  const { detail, spans, metrics } = data;
  const graphs = detail?.graph?.graphs ?? {};
  const frames = detail?.checkpoint?.frames ?? [];
  const deepest = frames.at(-1)?.graph ?? detail?.graph?.entry ?? Object.keys(graphs)[0];
  const [chosen, setChosen] = useState<string | null>(null);
  const [follow, setFollow] = useState(true);
  const [selectedNode, setSelectedNode] = useState<string | null>(null);

  // 「今のグラフを追う」あいだは、いちばん深く動いているグラフを出す（状態に写さず、描画のたびに決める）
  const graphName = !follow && chosen && graphs[chosen] ? chosen : deepest;
  const graph = graphName ? graphs[graphName] : undefined;
  const events = useMemo(() => recentEvents(spans), [spans]);

  if (!detail) return null;
  const run = detail.run;
  const totals = metrics?.totals;
  const live = LIVE.has(run.status);
  const elapsed = secondsBetween(run.started_at, live ? null : (run.ended_at ?? run.updated_at), now);
  const openSpans = (detail.live?.open_spans ?? []).filter((span) =>
    ["agent", "tool", "wait", "node"].includes(kindOf(span)),
  );
  const skillProblems = Object.entries(metrics?.skills ?? {}).filter(([, skill]) =>
    skill.configured.some((name) => !skill.loaded.includes(name)),
  );
  const selectedDef = graph?.nodes.find((node) => node.id === selectedNode);
  const selectedRole = selectedDef?.role ? detail.graph?.roles[selectedDef.role] : undefined;
  const selectedOutcomes = selectedDef && graphName ? metrics?.outcomes[`${graphName}:${selectedDef.id}`] : undefined;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <StatCard
          icon={Timer}
          label="経過"
          value={formatDuration(elapsed)}
          sub={`待ち ${formatDuration(totals?.wait_seconds ?? 0)}`}
          accent="cyan"
        />
        <StatCard
          icon={Footprints}
          label="ステップ"
          value={String(detail.checkpoint?.step ?? 0)}
          sub={`深さ ${frames.length}`}
          accent="slate"
        />
        <StatCard
          icon={Bot}
          label="セッション"
          value={String(totals?.count ?? 0)}
          sub={`失敗 ${totals?.errors ?? 0}`}
          accent="violet"
        />
        <StatCard
          icon={Cpu}
          label="入力トークン"
          value={formatTokens(totals?.["gen_ai.usage.input_tokens"])}
          sub={`うちキャッシュ読み ${formatTokens(totals?.["gen_ai.usage.cache_read.input_tokens"])}`}
          accent="cyan"
        />
        <StatCard
          icon={Layers}
          label="出力トークン"
          value={formatTokens(totals?.["gen_ai.usage.output_tokens"])}
          accent="lime"
        />
        <StatCard
          icon={Coins}
          label="額（API 換算・参考）"
          value={formatUsd(totals?.cost_usd)}
          sub="サブスクリプションでは請求されない"
          accent="amber"
        />
      </div>

      <div className="grid gap-4 xl:grid-cols-[1fr_340px]">
        <Card
          title={
            <div className="flex items-center gap-1.5">
              {frames.map((frame, index) => (
                <span key={`${frame.graph}-${index}`} className="flex items-center gap-1.5">
                  {index > 0 && <ChevronRight size={12} className="text-slate-600" />}
                  <button
                    type="button"
                    onClick={() => {
                      setFollow(false);
                      setChosen(frame.graph);
                    }}
                    className={`rounded-md px-1.5 py-0.5 font-mono text-[11.5px] ${frame.graph === graphName ? "bg-cyan-400/10 text-cyan-200" : "text-slate-400 hover:text-slate-200"}`}
                  >
                    {frame.graph}
                    <span className="text-slate-500">.{frame.node}</span>
                  </button>
                </span>
              ))}
              {frames.length === 0 && <span>{graphName}</span>}
            </div>
          }
          actions={
            <>
              <select
                value={graphName}
                onChange={(event) => {
                  setFollow(false);
                  setChosen(event.target.value);
                }}
                className="rounded-md bg-white/5 px-2 py-1 font-mono text-[11px] text-slate-300 ring-1 ring-white/10"
              >
                {Object.keys(graphs).map((name) => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </select>
              <label className="flex items-center gap-1.5 text-[11px] text-slate-400">
                <input
                  type="checkbox"
                  checked={follow}
                  onChange={(event) => setFollow(event.target.checked)}
                  className="accent-cyan-400"
                />
                いまの場所を追う
              </label>
            </>
          }
          bodyClassName="p-2"
        >
          {graph ? (
            <GraphView
              graph={graph}
              checkpoint={detail.checkpoint}
              metrics={metrics}
              spans={spans}
              now={now}
              onSelectNode={setSelectedNode}
              height={500}
            />
          ) : (
            <EmptyState title="グラフの定義がまだ書かれていません" />
          )}
        </Card>

        <div className="space-y-4">
          <Card title="いま動いているもの">
            {openSpans.length === 0 ? (
              <div className="text-[12px] text-slate-500">
                {live ? "ノードの切り替わり中" : "動いているものはありません"}
              </div>
            ) : (
              <ul className="space-y-2">
                {openSpans.map((span) => {
                  const kind = kindOf(span);
                  return (
                    <li key={span.span_id} className="flex items-center gap-2 text-[12px]">
                      <span
                        className={`h-2 w-2 shrink-0 rounded-full ${KIND_STYLE[kind].dot} ${kind === "agent" ? "blink" : ""}`}
                      />
                      <span className="min-w-0 flex-1 truncate text-slate-200" title={span.name}>
                        {span.name}
                      </span>
                      <span className="font-mono text-[11px] text-cyan-300">
                        {formatDuration(secondsBetween(span.start_time, null, now))}
                      </span>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>

          {selectedDef && (
            <Card
              title={`ノード：${selectedDef.label || selectedDef.id}`}
              actions={
                <button
                  type="button"
                  className="text-[11px] text-slate-500 hover:text-slate-300"
                  onClick={() => setSelectedNode(null)}
                >
                  閉じる
                </button>
              }
            >
              <div className="space-y-2 text-[12px] text-slate-300">
                <div className="flex flex-wrap gap-1.5">
                  <Pill tone="violet">{selectedDef.kind}</Pill>
                  {selectedDef.role && <Pill tone="cyan">役 {selectedDef.role}</Pill>}
                  {selectedDef.function && <Pill>{selectedDef.function}</Pill>}
                  {selectedDef.subgraph && <Pill tone="amber">→ {selectedDef.subgraph}</Pill>}
                </div>
                <div>
                  <div className="mb-1 text-[11px] text-slate-500">返す札と回数</div>
                  <div className="flex flex-wrap gap-1.5">
                    {selectedDef.outcomes.map((outcome) => (
                      <Pill key={outcome} tone={selectedOutcomes?.[outcome] ? "lime" : "slate"}>
                        {outcome} ×{selectedOutcomes?.[outcome] ?? 0}
                      </Pill>
                    ))}
                  </div>
                </div>
                {selectedRole && (
                  <div className="text-[11.5px] text-slate-400">
                    {selectedRole.description}
                    <div className="mt-1 font-mono text-[10.5px] text-slate-500">
                      ツール {selectedRole.allowed_tools.length} · スキル {selectedRole.skills.join(", ") || "なし"}
                    </div>
                  </div>
                )}
              </div>
            </Card>
          )}

          {skillProblems.length > 0 && (
            <Card
              title={
                <span className="flex items-center gap-1.5 text-amber-200">
                  <AlertTriangle size={14} /> スキルの取りこぼし
                </span>
              }
            >
              <ul className="space-y-1 text-[12px]">
                {skillProblems.map(([role, skill]) => (
                  <li key={role} className="text-slate-300">
                    <span className="font-medium">{role}</span>：
                    <span className="font-mono text-amber-200">
                      {skill.configured.filter((name) => !skill.loaded.includes(name)).join(", ")}
                    </span>{" "}
                    が読み込まれていない
                  </li>
                ))}
              </ul>
            </Card>
          )}

          <Card title="最近の出来事" bodyClassName="max-h-[300px] overflow-y-auto px-4 py-3">
            {events.length === 0 ? (
              <div className="text-[12px] text-slate-500">まだありません</div>
            ) : (
              <ol className="space-y-1.5">
                {events.map((event, index) => (
                  <li key={`${event.time}-${index}`} className="grid grid-cols-[58px_1fr] gap-2 text-[11.5px]">
                    <span className="font-mono text-slate-500">{formatClock(event.time)}</span>
                    <span className={`break-words ${EVENT_TONE[event.kind]}`}>
                      {event.kind === "rate" ? <Hourglass size={11} className="mr-1 inline" /> : null}
                      {event.text}
                    </span>
                  </li>
                ))}
              </ol>
            )}
          </Card>
        </div>
      </div>
      {spans.length > 0 && <AgentStrip spans={spans} />}
    </div>
  );
}

/** 直近のエージェントのセッションを、トークンと時間で並べる */
function AgentStrip({ spans }: { spans: RunData["spans"] }) {
  const agents = spans
    .filter((span) => kindOf(span) === "agent")
    .slice(-8)
    .reverse();
  if (agents.length === 0) return null;
  return (
    <Card title="直近のエージェントのセッション" bodyClassName="p-0">
      <table className="w-full text-[12px]">
        <thead className="text-[11px] text-slate-500">
          <tr className="border-b border-white/5">
            <th className="px-4 py-2 text-left font-medium">役</th>
            <th className="px-3 text-left font-medium">ノード</th>
            <th className="px-3 text-left font-medium">札</th>
            <th className="px-3 text-right font-medium">時間</th>
            <th className="px-3 text-right font-medium">ターン</th>
            <th className="px-3 text-right font-medium">入力</th>
            <th className="px-4 text-right font-medium">出力</th>
          </tr>
        </thead>
        <tbody className="font-mono text-slate-300">
          {agents.map((span) => (
            <tr key={span.span_id} className="border-b border-white/[0.03]">
              <td className="px-4 py-1.5 font-sans text-slate-200">{String(span.attributes[ATTR.agent] ?? "")}</td>
              <td className="px-3">{String(span.attributes[ATTR.node] ?? "")}</td>
              <td className={`px-3 ${span.status === "error" ? "text-rose-300" : ""}`}>
                {String(span.attributes[ATTR.outcome] ?? span.status ?? "")}
              </td>
              <td className="px-3 text-right">{formatDuration(secondsBetween(span.start_time, span.end_time))}</td>
              <td className="px-3 text-right">{String(span.attributes[ATTR.turns] ?? "—")}</td>
              <td className="px-3 text-right">{formatTokens(Number(span.attributes[ATTR.input] ?? 0))}</td>
              <td className="px-4 text-right">{formatTokens(Number(span.attributes[ATTR.output] ?? 0))}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}
