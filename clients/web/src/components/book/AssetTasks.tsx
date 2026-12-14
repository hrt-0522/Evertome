import { useTranslation } from "react-i18next";
import { CheckCircle2, CircleAlert } from "lucide-react";
import type { AssetTask } from "../../api/models";
import { Panel } from "../ui/Panel";

/** あなたがやること：設計書が求める素材を、どこから取ってきてどこに置くか。 */
export function AssetTasks({ assets }: { assets: AssetTask[] }) {
  const { t } = useTranslation();
  if (assets.length === 0) return null;
  const left = assets.filter((asset) => !asset.placed).length;
  return (
    <Panel title={left ? t("assets.left", { count: left }) : t("assets.allPlaced")}>
      <ul className="space-y-4">
        {assets.map((asset) => (
          <AssetTaskItem key={asset.id} asset={asset} />
        ))}
      </ul>
      {left > 0 && <p className="text-muted-foreground mt-4 text-[12px] leading-relaxed">{t("assets.note")}</p>}
    </Panel>
  );
}

function AssetTaskItem({ asset }: { asset: AssetTask }) {
  const { t } = useTranslation();
  return (
    <li className="space-y-2">
      <div className="flex items-start gap-2">
        {asset.placed ? (
          <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-lime-300" />
        ) : (
          <CircleAlert size={16} className="mt-0.5 shrink-0 text-amber-300" />
        )}
        <div className="min-w-0 flex-1">
          <div className="text-[14px] font-semibold text-slate-100">
            {asset.placed ? "" : t("assets.place")}
            {asset.title}
          </div>
          <div className="text-[12px] text-slate-400">
            {t("assets.usedBy", {
              purpose: asset.purpose,
              chapters: asset.chapters.join(t("assets.chapterSeparator")),
            })}
          </div>
        </div>
      </div>
      <ol className="ml-6 list-decimal space-y-1 pl-4 text-[13px] leading-relaxed text-slate-300">
        <li>
          {t("assets.source")}{" "}
          <a href={asset.source} target="_blank" rel="noreferrer" className="break-all text-cyan-300 underline">
            {asset.source}
          </a>
        </li>
        {asset.steps.map((step, index) => (
          <li key={index}>{step}</li>
        ))}
        <li>
          {t("assets.folder")}
          <span className="font-mono text-[12px] break-all text-slate-200">{asset.folder}</span>
        </li>
      </ol>
      <div className="text-muted-foreground ml-6 text-[12px]">
        {t("assets.state")}
        {asset.placed ? (
          <span className="text-lime-300">
            {t("assets.placed", { pattern: asset.files, count: asset.placed_files })}
          </span>
        ) : (
          <span className="text-amber-300">{t("assets.missing", { pattern: asset.files })}</span>
        )}
      </div>
    </li>
  );
}
