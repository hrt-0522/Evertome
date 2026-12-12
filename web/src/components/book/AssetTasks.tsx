import { CheckCircle2, CircleAlert } from "lucide-react";
import type { AssetTask } from "../../api/models";
import { Panel } from "../ui/Panel";

/** あなたがやること：設計書が求める素材を、どこから取ってきてどこに置くか。 */
export function AssetTasks({ assets }: { assets: AssetTask[] }) {
  if (assets.length === 0) return null;
  const left = assets.filter((asset) => !asset.placed).length;
  return (
    <Panel
      title={
        left ? `あなたがやること（素材を置く：残り ${left} 件）` : "あなたがやること（素材はすべて置かれています）"
      }
    >
      <ul className="space-y-4">
        {assets.map((asset) => (
          <AssetTaskItem key={asset.id} asset={asset} />
        ))}
      </ul>
      {left > 0 && (
        <p className="text-muted-foreground mt-4 text-[12px] leading-relaxed">
          置くまで、その素材を使う章は書かずに後回しにし、ほかの章を進めます（似たものを描いて代えません）。置いたら、後回しにした章に戻ります。
        </p>
      )}
    </Panel>
  );
}

function AssetTaskItem({ asset }: { asset: AssetTask }) {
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
            {asset.placed ? "" : "素材を置いてください："}
            {asset.title}
          </div>
          <div className="text-[12px] text-slate-400">
            {asset.purpose}（使う章：{asset.chapters.join("、")}）
          </div>
        </div>
      </div>
      <ol className="ml-6 list-decimal space-y-1 pl-4 text-[13px] leading-relaxed text-slate-300">
        <li>
          入手先：{" "}
          <a href={asset.source} target="_blank" rel="noreferrer" className="break-all text-cyan-300 underline">
            {asset.source}
          </a>
        </li>
        {asset.steps.map((step, index) => (
          <li key={index}>{step}</li>
        ))}
        <li>
          置く場所：<span className="font-mono text-[12px] break-all text-slate-200">{asset.folder}</span>
        </li>
      </ol>
      <div className="text-muted-foreground ml-6 text-[12px]">
        状態：
        {asset.placed ? (
          <span className="text-lime-300">
            置いた（{asset.files} に合うファイル {asset.placed_files} 個）
          </span>
        ) : (
          <span className="text-amber-300">まだ置かれていない（{asset.files} に合うファイルがない）</span>
        )}
      </div>
    </li>
  );
}
