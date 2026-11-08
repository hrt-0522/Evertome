import { CheckCircle2, CircleAlert, CircleDashed } from "lucide-react";
import type { RunData } from "../api/useRunData";
import { Pill } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";

/** 役の設定と、スキルが「設定 → 読み込み → 使用」まで届いたか */
export function RolesPage({ data }: { data: RunData }) {
  const roles = data.detail?.graph?.roles ?? {};
  const skills = data.metrics?.skills ?? {};
  if (Object.keys(roles).length === 0) return <EmptyState title="役が登録されていません" />;

  return (
    <div className="grid gap-4 lg:grid-cols-2 2xl:grid-cols-3">
      {Object.values(roles).map((role) => {
        const usage = skills[role.name];
        return (
          <Card
            key={role.name}
            title={<span className="font-mono">{role.name}</span>}
            actions={role.model ? <Pill tone="violet">{role.model}</Pill> : null}
          >
            <div className="space-y-3 text-[12px]">
              {role.description && <p className="text-slate-400">{role.description}</p>}
              <div>
                <div className="mb-1 text-[11px] text-slate-500">スキル</div>
                {role.skills.length === 0 ? (
                  <span className="text-slate-500">なし</span>
                ) : (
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
                        <li key={skill} className="flex items-center gap-2">
                          <Icon size={13} className={tone} />
                          <span className="font-mono text-slate-200">{skill}</span>
                          {required && <Pill tone="amber">必須</Pill>}
                          <span className={`ml-auto text-[11px] ${tone}`}>{label}</span>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
              <div>
                <div className="mb-1 text-[11px] text-slate-500">許したツール</div>
                <div className="flex flex-wrap gap-1">
                  {role.allowed_tools.map((tool) => (
                    <Pill key={tool}>{tool}</Pill>
                  ))}
                </div>
              </div>
              <dl className="grid grid-cols-2 gap-x-3 gap-y-1 font-mono text-[11px]">
                <dt className="text-slate-500">権限モード</dt>
                <dd className="text-slate-300">{role.permission_mode}</dd>
                <dt className="text-slate-500">設定の読み先</dt>
                <dd className="text-slate-300">{role.setting_sources.join(", ")}</dd>
                <dt className="text-slate-500">最大ターン / 上限額</dt>
                <dd className="text-slate-300">
                  {role.max_turns ?? "—"} / ${role.max_budget_usd ?? "—"}
                </dd>
                <dt className="text-slate-500">守るパス</dt>
                <dd className="truncate text-slate-300">{role.protected_paths ?? "なし"}</dd>
                <dt className="text-slate-500">出力の形 / 受け取り</dt>
                <dd className="truncate text-slate-300">
                  {role.output_schema ?? "—"} / {role.output_handler ?? "—"}
                </dd>
                <dt className="text-slate-500">指示文</dt>
                <dd className="truncate text-slate-300">{role.prompt ?? "—"}</dd>
              </dl>
            </div>
          </Card>
        );
      })}
    </div>
  );
}
