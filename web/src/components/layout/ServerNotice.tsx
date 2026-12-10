import { TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type ServerHealth } from "../../api/client";

const INTERVAL_MS = 10_000;

// 起こし直すコマンド。API は返さない（動かしている場所で違うため。#148）ので、今の動かし方
// （Mac の launchd。README の「サーバーを再起動する」）のものを画面が持つ
const RESTART_COMMAND = "launchctl kickstart -k gui/$(id -u)/local.textbook-creator.server";

/** 道具を更新したあと、画面のサーバーが古いコードのまま動いていれば、起こし直すコマンドを出す。 */
export function ServerNotice() {
  const [health, setHealth] = useState<ServerHealth | null>(null);

  useEffect(() => {
    let alive = true;
    const load = () =>
      api
        .health()
        .then((value) => alive && setHealth(value))
        .catch(() => undefined); // つながらないときは、左下の「接続していない」で分かる
    load();
    const timer = window.setInterval(load, INTERVAL_MS);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, []);

  if (!health?.code_outdated) return null;
  return (
    <div
      role="alert"
      className="mb-4 flex items-start gap-3 rounded-xl bg-amber-400/10 px-4 py-3 ring-1 ring-amber-400/30"
    >
      <TriangleAlert size={16} className="mt-0.5 shrink-0 text-amber-300" />
      <div className="min-w-0 text-[13px] text-amber-100">
        <div>
          画面のサーバーが、道具を更新する前の古いコードで動いています。ターミナルで次のコマンドを実行して、サーバーを起こし直してください。そのあと、このページを読み込み直します。
        </div>
        <code className="mt-2 block overflow-x-auto rounded-md bg-black/40 px-2 py-1 font-mono text-[12px] whitespace-nowrap text-amber-50 select-all">
          {RESTART_COMMAND}
        </code>
      </div>
    </div>
  );
}
