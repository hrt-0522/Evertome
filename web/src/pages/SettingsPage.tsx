import { Server } from "lucide-react";
import { useServer } from "../api/hooks";
import { PublishSettingsPanel } from "../components/book/PublishPanel";
import { LoginPanel } from "../components/layout/LoginPanel";
import { formatDateTime } from "../lib/format";
import { SHELL_LABELS } from "../lib/router";

/**
 * 全体の設定（#360、docs/design/ui.md 2 節）：全部の本で共通のもの。
 * エージェントのログイン・公開の設定・サーバーの状態。
 */
export function SettingsPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <div>
        <h1 className="text-xl font-semibold text-slate-100">{SHELL_LABELS.settings}</h1>
        <p className="text-muted-foreground text-[13px]">
          全部の本で共通の設定です。本ごとの設定は、本の中の「Settings」にあります。
        </p>
      </div>
      <LoginPanel />
      <PublishSettingsPanel />
      <ServerStatus />
    </div>
  );
}

/** サーバーの状態：API のバージョン・本を置くフォルダ・起こした時刻・古いコードのままか。 */
function ServerStatus() {
  const { data: server, error } = useServer();
  return (
    <section aria-label="サーバーの状態" className="glass space-y-3 rounded-2xl p-4">
      <div className="flex items-center gap-3">
        <div className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-violet-400/10 text-violet-300">
          <Server size={17} />
        </div>
        <div className="text-[14px] font-semibold text-slate-100">サーバーの状態</div>
      </div>
      {error && <p className="text-[12px] text-rose-400">{error}</p>}
      {server && (
        <dl className="grid grid-cols-[10rem_1fr] gap-x-3 gap-y-1 text-[12.5px]">
          <dt className="text-muted-foreground">API のバージョン</dt>
          <dd className="font-mono text-slate-200">{server.api_version}</dd>
          <dt className="text-muted-foreground">本を置くフォルダ</dt>
          <dd className="font-mono break-all text-slate-200">{server.books_dir}</dd>
          <dt className="text-muted-foreground">起こした時刻</dt>
          <dd className="text-slate-200">{formatDateTime(new Date(server.started_at * 1000).toISOString())}</dd>
          <dt className="text-muted-foreground">コード</dt>
          <dd className={server.code_outdated ? "text-amber-200" : "text-slate-200"}>
            {server.code_outdated ? "更新前の古いコードで動いています（上の案内で起こし直します）" : "最新"}
          </dd>
        </dl>
      )}
    </section>
  );
}
