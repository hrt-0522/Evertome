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
          <CheckCircle2 size={16} className="text-success mt-0.5 shrink-0" />
        ) : (
          <CircleAlert size={16} className="text-warning mt-0.5 shrink-0" />
        )}
        <div className="min-w-0 flex-1">
          <div className="text-foreground text-[14px] font-semibold">
            {asset.placed ? "" : t("assets.place")}
            {asset.title}
          </div>
          <div className="text-muted-foreground text-[12px]">
            {t("assets.usedBy", {
              purpose: asset.purpose,
              chapters: asset.chapters.join(t("assets.chapterSeparator")),
            })}
          </div>
        </div>
      </div>
      <ol className="text-foreground ml-6 list-decimal space-y-1 pl-4 text-[13px] leading-relaxed">
        <li>
          {t("assets.source")}{" "}
          <a href={asset.source} target="_blank" rel="noreferrer" className="text-primary break-all underline">
            {asset.source}
          </a>
        </li>
        {asset.steps.map((step, index) => (
          <li key={index}>{step}</li>
        ))}
        <li>
          {t("assets.folder")}
          <span className="text-foreground font-mono text-[12px] break-all">{asset.folder}</span>
        </li>
      </ol>
      <div className="text-muted-foreground ml-6 text-[12px]">
        {t("assets.state")}
        {asset.placed ? (
          <span className="text-success">
            {t("assets.placed", { pattern: asset.files, count: asset.placed_files })}
          </span>
        ) : (
          <span className="text-warning">{t("assets.missing", { pattern: asset.files })}</span>
        )}
      </div>
    </li>
  );
}
