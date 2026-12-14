import { nodeName } from "../i18n/vocab";
import { useTranslation } from "react-i18next";
import { i18n } from "../i18n";
import { CheckCircle2, CircleAlert, CircleDashed } from "lucide-react";
import type { RunData } from "../api/useRunData";
import type { GraphDefinition, Metrics, RoleDescription } from "../api/models";

type SkillUsage = Metrics["skills"][string];
import { Pill } from "../components/ui/StatusBadge";
import { Panel } from "../components/ui/Panel";
import { EmptyState } from "../components/ui/EmptyState";

// グラフの名前を、画面のフェーズの名前にする（知らないグラフは名前のまま）
const PHASES_WITH_NAMES = new Set(["plan", "write", "chapter", "finish", "revise", "revision"]);

function phaseOfGraph(name: string): string {
  return PHASES_WITH_NAMES.has(name)
    ? i18n.t(`roles.phase.${name as "plan" | "write" | "chapter" | "finish" | "revise" | "revision"}`)
    : name;
}

/** claude-opus-5-5 → Opus 5.5 */
function modelLabel(model: string | null): string | null {
  if (!model) return null;
  const match = /^claude-([a-z]+)-(\d+)-(\d+)/.exec(model);
  if (!match) return model;
  return `${match[1][0].toUpperCase()}${match[1].slice(1)} ${match[2]}.${match[3]}`;
}

/** Bash(<長いパス>/python -m evertome chapter --book .:*) のような許可を、短い名前にする。 */
function toolLabel(tool: string): string {
  if (!tool.startsWith("Bash(")) return tool;
  if (tool.includes("evertome chapter")) return i18n.t("roles.bashCheck");
  return i18n.t("roles.bashFixed");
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
        return {
          role: roles[node.role as string],
          label: nodeName(graph.name, node.id, node.label || node.role || ""),
        };
      });
    if (members.length) groups.push({ title: phaseOfGraph(graph.name), roles: members });
  }
  const rest = Object.values(roles).filter((role) => !placed.has(role.name));
  if (rest.length)
    groups.push({ title: i18n.t("roles.other"), roles: rest.map((role) => ({ role, label: role.name })) });
  return groups;
}

/** 役とスキル：この実行のグラフで動く役（エージェント）の設定。フェーズごとに並べる。 */
export function RolesPage({ data }: { data: RunData }) {
  const { t } = useTranslation();
  const roles = data.detail?.graph?.roles ?? {};
  const graphs = data.detail?.graph?.graphs ?? {};
  const skills = data.metrics?.skills ?? {};
  if (Object.keys(roles).length === 0) return <EmptyState title={t("roles.empty")} />;

  return (
    <div className="space-y-6">
      <p className="text-muted-foreground text-[12.5px]">{t("roles.about")}</p>
      {groupRoles(graphs, roles).map((group) => (
        <section key={group.title} className="space-y-3">
          <h2 className="text-foreground text-[13px] font-semibold tracking-wide">
            {group.title}
            <span className="text-muted-foreground ml-2 text-[11.5px] font-normal">
              {t("roles.count", { count: group.roles.length })}
            </span>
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
  const { t } = useTranslation();
  const model = modelLabel(role.model);
  return (
    <Panel
      className="min-w-0"
      title={
        <span className="flex min-w-0 flex-col">
          <span className="text-foreground truncate">{label}</span>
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
        {role.description && <p className="text-foreground">{role.description}</p>}
        <div>
          <div className="text-muted-foreground mb-1 text-[11px]">{t("roles.tools")}</div>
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
            term={t("roles.permission")}
            value={role.permission_mode === "dontAsk" ? t("roles.dontAsk") : role.permission_mode}
          />
          <Row
            term={t("roles.limits")}
            value={t("roles.limitsValue", { turns: role.max_turns ?? "—", budget: role.max_budget_usd ?? "—" })}
          />
          <Row term={t("roles.protected")} value={role.protected_paths ?? t("roles.none")} mono />
          <Row term={t("roles.outputSchema")} value={role.output_schema ?? "—"} mono />
          <Row term={t("roles.outputHandler")} value={role.output_handler ?? "—"} mono />
          <Row term={t("roles.prompt")} value={role.prompt ?? "—"} mono />
        </dl>
      </div>
    </Panel>
  );
}

function Row({ term, value, mono = false }: { term: string; value: string; mono?: boolean }) {
  return (
    <>
      <dt className="text-muted-foreground">{term}</dt>
      <dd className={`text-foreground truncate ${mono ? "font-mono" : ""}`} title={value}>
        {value}
      </dd>
    </>
  );
}

/** スキルが「設定 → 読み込み → 使用」まで届いたか。スキルのない役は 1 行で済ませる。 */
function Skills({ role, usage }: { role: RoleDescription; usage: SkillUsage | undefined }) {
  const { t } = useTranslation();
  if (role.skills.length === 0) {
    return <div className="text-muted-foreground text-[11px]">{t("roles.noSkills")}</div>;
  }
  return (
    <div>
      <div className="text-muted-foreground mb-1 text-[11px]">{t("roles.skills")}</div>
      <ul className="space-y-1">
        {role.skills.map((skill) => {
          const loaded = usage ? usage.loaded.includes(skill) : null;
          const used = usage ? usage.used.includes(skill) : null;
          const required = role.required_skills.includes(skill);
          const Icon = loaded === false ? CircleAlert : used ? CheckCircle2 : CircleDashed;
          const tone =
            loaded === false
              ? "text-destructive"
              : used
                ? "text-success"
                : required && usage
                  ? "text-warning"
                  : "text-muted-foreground";
          const label =
            usage === undefined
              ? t("roles.skill.notRun")
              : loaded === false
                ? t("roles.skill.notLoaded")
                : used
                  ? t("roles.skill.used")
                  : required
                    ? t("roles.skill.requiredUnused")
                    : t("roles.skill.unused");
          return (
            <li key={skill} className="flex min-w-0 items-center gap-2">
              <Icon size={13} className={`shrink-0 ${tone}`} />
              <span className="text-foreground truncate font-mono">{skill}</span>
              {required && <Pill tone="amber">{t("roles.required")}</Pill>}
              <span className={`ml-auto shrink-0 text-[11px] ${tone}`}>{label}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
