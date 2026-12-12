import { CheckCircle2, CircleAlert, CircleDashed } from "lucide-react";
import type { RunData } from "../api/useRunData";
import type { GraphDefinition, Metrics, RoleDescription } from "../api/models";

type SkillUsage = Metrics["skills"][string];
import { Pill } from "../components/ui/StatusBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState } from "../components/ui/EmptyState";

// グラフの名前を、画面のフェーズの名前にする（知らないグラフは名前のまま）
const PHASE_OF_GRAPH: Record<string, string> = {
  plan: "計画",
  write: "実行",
  chapter: "実行（章ごと）",
  finish: "仕上げ",
  revise: "修正",
  revision: "修正（項目ごと）",
};

/** claude-opus-5-5 → Opus 5.5 */
function modelLabel(model: string | null): string | null {
  if (!model) return null;
  const match = /^claude-([a-z]+)-(\d+)-(\d+)/.exec(model);
  if (!match) return model;
  return `${match[1][0].toUpperCase()}${match[1].slice(1)} ${match[2]}.${match[3]}`;
}

/** Bash(<長いパス>/python -m textbook_creator chapter --book .:*) のような許可を、短い名前にする。 */
function toolLabel(tool: string): string {
  if (!tool.startsWith("Bash(")) return tool;
  if (tool.includes("textbook_creator chapter")) return "Bash（機械の検査のコマンドだけ）";
  return "Bash（決まったコマンドだけ）";
}

interface RoleGroup {
  title: string;
  roles: { role: RoleDescription; label: string }[];
}

/** 役を、使われるグラフ（フェーズ）ごとに、グラフの中の順に並べる。どのグラフにもない役は最後に。 */
function groupRoles(graphs: Record<string, GraphDefinition>, roles: Record<string, RoleDescription>): RoleGroup[] {
  const placed = new Set<string>();
  const groups: RoleGroup[] = [];
  for (const graph of Object.values(graphs)) {
    const members = graph.nodes
      .filter((node) => node.kind === "agent" && node.role && roles[node.role] && !placed.has(node.role))
      .map((node) => {
        placed.add(node.role as string);
        return { role: roles[node.role as string], label: node.label || node.role || "" };
      });
    if (members.length) groups.push({ title: PHASE_OF_GRAPH[graph.name] ?? graph.name, roles: members });
  }
  const rest = Object.values(roles).filter((role) => !placed.has(role.name));
  if (rest.length) groups.push({ title: "その他", roles: rest.map((role) => ({ role, label: role.name })) });
  return groups;
}

/** 役とスキル：この実行のグラフで動く役（エージェント）の設定。フェーズごとに並べる。 */
export function RolesPage({ data }: { data: RunData }) {
  const roles = data.detail?.graph?.roles ?? {};
  const graphs = data.detail?.graph?.graphs ?? {};
  const skills = data.metrics?.skills ?? {};
  if (Object.keys(roles).length === 0) return <EmptyState title="役が登録されていません" />;

  return (
    <div className="space-y-6">
      <p className="text-[12.5px] text-slate-400">
        この実行のグラフで動くエージェント（役）の設定です。どの役も、許したツールしか使えず、守るパスは書き換えられません。
        画面の対話で動く役（要件定義・調査・右のチャット欄）は、グラフの外なのでここには出ません。
      </p>
      {groupRoles(graphs, roles).map((group) => (
        <section key={group.title} className="space-y-3">
          <h2 className="text-[13px] font-semibold tracking-wide text-slate-300">
            {group.title}
            <span className="text-muted-foreground ml-2 text-[11.5px] font-normal">{group.roles.length} 役</span>
          </h2>
          <div className="grid grid-cols-[repeat(auto-fill,minmax(320px,1fr))] gap-4">
            {group.roles.map(({ role, label }) => (
              <RoleCard key={role.name} role={role} label={label} usage={skills[role.name]} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

function RoleCard({ role, label, usage }: { role: RoleDescription; label: string; usage: SkillUsage | undefined }) {
  const model = modelLabel(role.model);
  return (
    <Panel
      className="min-w-0"
      title={
        <span className="flex min-w-0 flex-col">
          <span className="truncate text-slate-100">{label}</span>
          <span className="text-muted-foreground truncate font-mono text-[10.5px] font-normal">{role.name}</span>
        </span>
      }
      actions={
        model ? (
          <span className="shrink-0 whitespace-nowrap">
            <Pill tone="violet">{model}</Pill>
          </span>
        ) : null
      }
    >
      <div className="space-y-3 text-[12px]">
        {role.description && <p className="text-slate-300">{role.description}</p>}
        <div>
          <div className="text-muted-foreground mb-1 text-[11px]">許したツール</div>
          <div className="flex flex-wrap gap-1">
            {role.allowed_tools.map((tool) => (
              <span key={tool} title={tool} className="max-w-full truncate">
                <Pill>{toolLabel(tool)}</Pill>
              </span>
            ))}
          </div>
        </div>
        <Skills role={role} usage={usage} />
        <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1 text-[11px]">
          <Row
            term="権限"
            value={role.permission_mode === "dontAsk" ? "許したもの以外は聞かずに断る" : role.permission_mode}
          />
          <Row term="最大ターン・上限額" value={`${role.max_turns ?? "—"}・$${role.max_budget_usd ?? "—"}`} />
          <Row term="守るパス" value={role.protected_paths ?? "なし"} mono />
          <Row term="出力の形" value={role.output_schema ?? "—"} mono />
          <Row term="受け取る関数" value={role.output_handler ?? "—"} mono />
          <Row term="指示文" value={role.prompt ?? "—"} mono />
        </dl>
      </div>
    </Panel>
  );
}

function Row({ term, value, mono = false }: { term: string; value: string; mono?: boolean }) {
  return (
    <>
      <dt className="text-muted-foreground">{term}</dt>
      <dd className={`truncate text-slate-300 ${mono ? "font-mono" : ""}`} title={value}>
        {value}
      </dd>
    </>
  );
}

/** スキルが「設定 → 読み込み → 使用」まで届いたか。スキルのない役は 1 行で済ませる。 */
function Skills({ role, usage }: { role: RoleDescription; usage: SkillUsage | undefined }) {
  if (role.skills.length === 0) {
    return <div className="text-muted-foreground text-[11px]">スキル：なし</div>;
  }
  return (
    <div>
      <div className="text-muted-foreground mb-1 text-[11px]">スキル</div>
      <ul className="space-y-1">
        {role.skills.map((skill) => {
          const loaded = usage ? usage.loaded.includes(skill) : null;
          const used = usage ? usage.used.includes(skill) : null;
          const required = role.required_skills.includes(skill);
          const Icon = loaded === false ? CircleAlert : used ? CheckCircle2 : CircleDashed;
          const tone =
            loaded === false
              ? "text-rose-300"
              : used
                ? "text-lime-300"
                : required && usage
                  ? "text-amber-300"
                  : "text-slate-400";
          const label =
            usage === undefined
              ? "まだ動いていない"
              : loaded === false
                ? "読み込まれていない"
                : used
                  ? "使われた"
                  : required
                    ? "必須なのに使われていない"
                    : "読み込み済み・未使用";
          return (
            <li key={skill} className="flex min-w-0 items-center gap-2">
              <Icon size={13} className={`shrink-0 ${tone}`} />
              <span className="truncate font-mono text-slate-200">{skill}</span>
              {required && <Pill tone="amber">必須</Pill>}
              <span className={`ml-auto shrink-0 text-[11px] ${tone}`}>{label}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
