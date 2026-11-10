import {
  AlertTriangle,
  Bot,
  ChevronDown,
  ChevronRight,
  CircleCheck,
  Coins,
  Cpu,
  Footprints,
  Hourglass,
  Layers,
  Pause,
  PlayCircle,
  Timer,
} from "lucide-react";
import { type ReactNode, useMemo, useState } from "react";
import type { RunData } from "../api/useRunData";
import type { GraphDefinition, RunDetail, Span } from "../api/types";
import { GraphView } from "../components/graph/GraphView";
import { Pill } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { StatCard } from "../components/ui/StatCard";
import { formatClock, formatDuration, formatTokens, formatUsd, secondsBetween } from "../lib/format";
import { ATTR, type TimelineEvent, kindOf, recentEvents } from "../lib/spans";

const LIVE = new Set(["running", "waiting"]);
const EVENTS_SHOWN = 12;

const EVENT_LABEL: Record<TimelineEvent["kind"], string> = {
  edge: "進んだ",
  denied: "止めた",
  rate: "利用枠",
  skill: "スキル",
  violation: "取り決め違反",
  error: "エラー",
};
const EVENT_TONE: Record<TimelineEvent["kind"], string> = {
  edge: "text-slate-300",
  denied: "text-rose-300",
  rate: "text-amber-300",
  skill: "text-amber-300",
  violation: "text-rose-300",
  error: "text-rose-300",
};
const ATTENTION = new Set<TimelineEvent["kind"]>(["denied", "rate", "skill", "violation", "error"]);

/** 長いパスはファイル名だけにする（全文は行を押すと出る）。 */
function shortenPaths(text: string): string {
  return text.replace(/(?:\/[^\s/：:（）()、,]+){2,}\/([^\s/：:（）()、,]+)/g, "…/$1");
}

/** 実行の概要：上に数字、「今ここ」の帯、グラフ（幅いっぱい）、最近の出来事、セッションの表（たたむ）。
 *  いちばんよく見る「今どこまで進んだか」を、帯とグラフで答える。 */
export function OverviewPage({ data, now }: { data: RunData; now: number }) {
  const { detail, spans, metrics } = data;
  const graphs = detail?.graph?.graphs ?? {};
  const frames = detail?.checkpoint?.frames ?? [];
  const deepest = frames.at(-1)?.graph ?? detail?.graph?.entry ?? Object.keys(graphs)[0];
  const [chosen, setChosen] = useState<string | null>(null);
  const [follow, setFollow] = useState(true);
  const [selectedNode, setSelectedNode] = useState<string | null>(null);

  // 「いまの場所を追う」あいだは、いちばん深く動いているグラフを出す（状態に写さず、描画のたびに決める）
  const graphName = !follow && chosen && graphs[chosen] ? chosen : deepest;
  const graph = graphName ? graphs[graphName] : undefined;

  if (!detail) return null;
  const run = detail.run;
  const totals = metrics?.totals;
  const live = LIVE.has(run.status);
  const elapsed = secondsBetween(run.started_at, live ? null : (run.ended_at ?? run.updated_at), now);
  const current = detail.checkpoint?.current ?? null;
  // 追うあいだは、動いていれば今のノードに、終わっていれば最後に着いたノードに寄せる
  const endNode = !live && run.outcome && graph?.nodes.some((node) => node.id === run.outcome) ? run.outcome : null;
  const focusNode = !follow ? null : live && current && current.graph === graphName ? current.node : endNode;
  const skillProblems = Object.entries(metrics?.skills ?? {}).filter(([, skill]) =>
    skill.configured.some((name) => !skill.loaded.includes(name)),
  );
  const selectedDef = graph?.nodes.find((node) => node.id === selectedNode);
  const selectedRole = selectedDef?.role ? detail.graph?.roles[selectedDef.role] : undefined;
  const selectedOutcomes = selectedDef && graphName ? metrics?.outcomes[`${graphName}:${selectedDef.id}`] : undefined;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-[repeat(auto-fit,minmax(150px,1fr))] gap-3">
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
          label="入力"
          value={formatTokens(totals?.["gen_ai.usage.input_tokens"])}
          sub={`キャッシュ ${formatTokens(totals?.["gen_ai.usage.cache_read.input_tokens"])}`}
          accent="cyan"
        />
        <StatCard
          icon={Layers}
          label="出力"
          value={formatTokens(totals?.["gen_ai.usage.output_tokens"])}
          sub="トークン"
          accent="lime"
        />
        <StatCard icon={Coins} label="額（参考）" value={formatUsd(totals?.cost_usd)} sub="API 換算" accent="amber" />
      </div>

      <NowStrip detail={detail} spans={spans} now={now} />

      <Card
        title={
          <div className="flex flex-wrap items-center gap-1.5">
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
            <label className="flex items-center gap-1.5 text-[11px] whitespace-nowrap text-slate-400">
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
          <>
            <GraphView
              graph={graph}
              checkpoint={detail.checkpoint}
              metrics={metrics}
              spans={spans}
              now={now}
              onSelectNode={setSelectedNode}
              focusNodeId={focusNode}
              height={460}
            />
            <p className="px-2 pt-2 text-[11.5px] text-slate-500">
              光っている線が最後に通った道、実線は通ったことのある道、点線はまだ通っていない道です。ドラッグで動かし、右下の
              □ で全体を見られます。ノードを押すと、役と返した札の回数が出ます。
            </p>
          </>
        ) : (
          <EmptyState title="グラフの定義がまだ書かれていません" />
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

      <EventList spans={spans} />
      {spans.length > 0 && <AgentStrip spans={spans} />}
    </div>
  );
}

/** グラフのノードの、画面に出す名前（定義の label。なければ ID）。 */
function nodeLabel(graph: GraphDefinition | undefined, nodeId: string): string {
  return graph?.nodes.find((node) => node.id === nodeId)?.label || nodeId;
}

/** 今のグラフで、いちばん新しく終わった関数のノードのメモ（「束 12/16：13 件」など）。 */
function latestNote(spans: Span[], graphName: string): string | null {
  let latest: Span | null = null;
  for (const span of spans) {
    if (span.attributes[ATTR.graph] !== graphName || !span.end_time || !span.attributes[ATTR.note]) continue;
    if (kindOf(span) === "agent") continue;
    if (!latest || span.end_time > (latest.end_time ?? "")) latest = span;
  }
  return latest ? String(latest.attributes[ATTR.note]) : null;
}

/** 「今ここ」の帯：今どのノードで、何をしているか（直前の関数のノードのメモを添える）。 */
function NowStrip({ detail, spans, now }: { detail: RunDetail; spans: Span[]; now: number }) {
  const run = detail.run;
  const graphs = detail.graph?.graphs ?? {};
  const current = detail.checkpoint?.current ?? null;

  if (run.status === "waiting") {
    return (
      <Strip tone="amber" icon={<Hourglass size={16} />} title="待っています">
        利用枠の上限のため{run.wait_until ? `、${formatClock(run.wait_until)} まで` : ""}待っています。
        {run.wait_reason ? `（${run.wait_reason}）` : ""}
      </Strip>
    );
  }
  if (LIVE.has(run.status) && current) {
    const note = latestNote(spans, current.graph);
    return (
      <Strip
        tone="cyan"
        icon={<PlayCircle size={16} className="blink" />}
        title="今ここ"
        trailing={`${formatDuration(secondsBetween(current.started_at, null, now))} 前から`}
      >
        <span className="font-medium text-cyan-100">{nodeLabel(graphs[current.graph], current.node)}</span>
        {note && <span className="text-cyan-200/80">　{note}</span>}
      </Strip>
    );
  }
  if (LIVE.has(run.status)) {
    return (
      <Strip tone="cyan" icon={<PlayCircle size={16} />} title="今ここ">
        次のノードに移っているところです
      </Strip>
    );
  }
  if (run.status === "completed") {
    const ending = run.outcome ? nodeLabel(graphs[run.graph], run.outcome) : "終わりました";
    return (
      <Strip
        tone="lime"
        icon={<CircleCheck size={16} />}
        title="終わりました"
        trailing={run.ended_at ? formatClock(run.ended_at) : undefined}
      >
        {ending}
      </Strip>
    );
  }
  return (
    <Strip tone="slate" icon={<Pause size={16} />} title={run.status === "failed" ? "失敗しました" : "止まっています"}>
      {run.error ?? "画面の Start で続きから動かせます"}
    </Strip>
  );
}

const STRIP_TONE = {
  cyan: "bg-cyan-400/10 text-cyan-200 ring-cyan-400/25",
  amber: "bg-amber-400/10 text-amber-200 ring-amber-400/25",
  lime: "bg-lime-400/10 text-lime-200 ring-lime-400/25",
  slate: "bg-white/[0.04] text-slate-300 ring-white/10",
};

function Strip({
  tone,
  icon,
  title,
  trailing,
  children,
}: {
  tone: keyof typeof STRIP_TONE;
  icon: ReactNode;
  title: string;
  trailing?: string;
  children: ReactNode;
}) {
  return (
    <div className={`flex items-center gap-3 rounded-2xl px-4 py-3 text-[13px] ring-1 ${STRIP_TONE[tone]}`}>
      {icon}
      <span className="shrink-0 font-semibold">{title}</span>
      <span className="min-w-0 flex-1 truncate">{children}</span>
      {trailing && <span className="shrink-0 font-mono text-[12px] opacity-80">{trailing}</span>}
    </div>
  );
}

/** 最近の出来事：幅いっぱいの一覧。1 行に時刻・種類・短い説明。行を押すと全文が出る。 */
function EventList({ spans }: { spans: Span[] }) {
  const events = useMemo(() => recentEvents(spans, 200), [spans]);
  const [onlyAttention, setOnlyAttention] = useState(false);
  const [showAll, setShowAll] = useState(false);
  const [opened, setOpened] = useState<string | null>(null);
  const filtered = onlyAttention ? events.filter((event) => ATTENTION.has(event.kind)) : events;
  const shown = showAll ? filtered : filtered.slice(0, EVENTS_SHOWN);
  const attentionCount = events.filter((event) => ATTENTION.has(event.kind)).length;

  return (
    <Card
      title="最近の出来事"
      actions={
        <div className="flex items-center gap-1 text-[11.5px]">
          {[
            { value: false, label: `すべて ${events.length}` },
            { value: true, label: `注意 ${attentionCount}` },
          ].map((option) => (
            <button
              key={option.label}
              type="button"
              onClick={() => setOnlyAttention(option.value)}
              className={`rounded-full px-2.5 py-0.5 ring-1 ${
                onlyAttention === option.value
                  ? "bg-cyan-400/15 text-cyan-200 ring-cyan-400/40"
                  : "text-slate-400 ring-white/10 hover:text-slate-200"
              }`}
            >
              {option.label}
            </button>
          ))}
        </div>
      }
      bodyClassName="px-2 py-2"
    >
      {shown.length === 0 ? (
        <div className="px-2 py-1 text-[12px] text-slate-500">
          {onlyAttention ? "注意の出来事はありません" : "まだありません"}
        </div>
      ) : (
        <ol>
          {shown.map((event, index) => {
            const key = `${event.time}-${index}`;
            const open = opened === key;
            return (
              <li key={key}>
                <button
                  type="button"
                  onClick={() => setOpened(open ? null : key)}
                  className="grid w-full grid-cols-[64px_84px_minmax(0,1fr)] items-baseline gap-2 rounded-lg px-2 py-1 text-left text-[12px] hover:bg-white/[0.03]"
                >
                  <span className="font-mono text-[11px] text-slate-500">{formatClock(event.time)}</span>
                  <span className={`truncate ${EVENT_TONE[event.kind]}`}>{EVENT_LABEL[event.kind]}</span>
                  <span
                    className={`${open ? "break-all whitespace-pre-wrap" : "truncate"} ${ATTENTION.has(event.kind) ? EVENT_TONE[event.kind] : "text-slate-300"}`}
                    title={open ? undefined : event.text}
                  >
                    {open ? event.text : shortenPaths(event.text)}
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
      )}
      {filtered.length > EVENTS_SHOWN && (
        <button
          type="button"
          onClick={() => setShowAll(!showAll)}
          className="mt-1 ml-2 text-[11.5px] text-cyan-300 hover:text-cyan-200"
        >
          {showAll ? "少なく見る" : `もっと見る（あと ${filtered.length - EVENTS_SHOWN} 件）`}
        </button>
      )}
    </Card>
  );
}

/** 直近のエージェントのセッションを、トークンと時間で並べる（ふだんはたたんでおく） */
function AgentStrip({ spans }: { spans: Span[] }) {
  const [open, setOpen] = useState(false);
  const agents = spans
    .filter((span) => kindOf(span) === "agent")
    .slice(-8)
    .reverse();
  if (agents.length === 0) return null;
  return (
    <Card
      title={
        <button type="button" onClick={() => setOpen(!open)} className="flex items-center gap-1.5">
          {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          直近のエージェントのセッション（{agents.length}）
        </button>
      }
      bodyClassName={open ? "overflow-x-auto p-0" : "hidden"}
    >
      <table className="w-full min-w-[560px] text-[12px]">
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
