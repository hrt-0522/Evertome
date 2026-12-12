import { TriangleAlert } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useServer } from "../../api/hooks";

// 起こし直すコマンド。API は返さない（動かしている場所で違うため。#148）ので、今の動かし方
// （Mac の launchd。README の「サーバーを再起動する」）のものを画面が持つ
const RESTART_COMMAND = "launchctl kickstart -k gui/$(id -u)/local.textbook-creator.server";

/** 道具を更新したあと、画面のサーバーが古いコードのまま動いていれば、起こし直すコマンドを出す。 */
export function ServerNotice() {
  // つながらないときは何も出さない（実行のタブの右の「接続していない」で分かる）。
  // サーバーが変わったら、知らせで読み直す（queries.ts）
  const { data: health } = useServer();
  const { t } = useTranslation();

  if (!health?.code_outdated) return null;
  return (
    <div
      role="alert"
      className="mb-4 flex items-start gap-3 rounded-xl bg-amber-400/10 px-4 py-3 ring-1 ring-amber-400/30"
    >
      <TriangleAlert size={16} className="mt-0.5 shrink-0 text-amber-300" />
      <div className="min-w-0 text-[13px] text-amber-100">
        <div>{t("serverNotice.outdated")}</div>
        <code className="mt-2 block overflow-x-auto rounded-md bg-black/40 px-2 py-1 font-mono text-[12px] whitespace-nowrap text-amber-50 select-all">
          {RESTART_COMMAND}
        </code>
      </div>
    </div>
  );
}
