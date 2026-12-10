import { KeyRound } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../../api/client";
import type { LoginStatus } from "../../api/types";
import { formatDateTime } from "../../lib/format";
import { useReloadOn } from "../../api/useEvents";

const errorText = (caught: unknown) => (caught instanceof Error ? caught.message : String(caught));

const INPUT =
  "min-w-0 flex-1 rounded-lg border border-white/10 bg-slate-950/60 px-2.5 py-1.5 font-mono text-[12.5px] text-slate-100 disabled:opacity-50";
const QUIET_BUTTON =
  "rounded-lg border border-white/10 px-3 py-1.5 text-[12.5px] text-slate-300 hover:bg-white/5 disabled:opacity-50";

const HEADLINE: Record<LoginStatus["state"], string> = {
  missing: "まだ入れていません。入れるまで、エージェントは動けません",
  ok: "入れてあります",
  renew_soon: "もうすぐ切れる目安です。早めに入れ直してください",
  failed: "使えませんでした。トークンを入れ直してください",
};

/**
 * アプリのログイン：エージェントが使う長期トークン（claude setup-token で作るサブスクリプションのもの）。
 * ターミナルの claude のログインとは分けて、アプリ専用に保存する。トークンの値は画面に戻らない。
 */
export function LoginPanel() {
  const [status, setStatus] = useState<LoginStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState<"save" | "verify" | "clear" | null>(null);

  const load = useCallback(() => {
    api
      .loginStatus()
      .then((value) => {
        setStatus(value);
        setError(null);
      })
      .catch((caught) => setError(errorText(caught)));
  }, []);

  useEffect(() => {
    load();
  }, [load]);
  // ループがログインで失敗したら、画面にも出す
  useReloadOn({ types: ["server.updated"] }, load);

  const run = async (kind: "save" | "verify" | "clear", action: () => Promise<LoginStatus>) => {
    setBusy(kind);
    setError(null);
    try {
      setStatus(await action());
      if (kind === "save") {
        setToken("");
        setEditing(false);
      }
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setBusy(null);
    }
  };

  if (!status) {
    return error ? <div className="mb-4 text-[12px] text-rose-300">{error}</div> : null;
  }
  const needsToken = status.state !== "ok";
  const showForm = editing || status.state === "missing" || status.state === "failed";
  const tone =
    status.state === "ok"
      ? "bg-emerald-400/10 text-emerald-300"
      : status.state === "renew_soon"
        ? "bg-amber-400/10 text-amber-200"
        : "bg-rose-500/10 text-rose-200";

  return (
    <section aria-label="アプリのログイン" className="glass mb-5 space-y-3 rounded-2xl p-4">
      <div className="flex items-start gap-3">
        <div className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl ${tone}`}>
          <KeyRound size={17} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-[14px] font-semibold text-slate-100">
            アプリのログイン：<span data-login-state={status.state}>{HEADLINE[status.state]}</span>
          </div>
          <div className="text-[12px] text-slate-500">
            エージェントは、ターミナルの claude とは別の、このアプリ専用のログインで動きます。
            {status.configured && (
              <>
                {" "}
                保存 {formatDateTime(status.saved_at)}・切れる目安 {formatDateTime(status.expires_hint)}
              </>
            )}
          </div>
          {status.failure_message && (
            <div className="mt-1 text-[12px] text-rose-300">
              {formatDateTime(status.failed_at)}：{status.failure_message}
            </div>
          )}
          {status.checked_at && (
            <div className={`mt-1 text-[12px] ${status.check_ok ? "text-emerald-300" : "text-amber-200"}`}>
              確かめた結果（{formatDateTime(status.checked_at)}）：{status.check_message}
            </div>
          )}
        </div>
        {status.configured && (
          <div className="flex shrink-0 gap-2">
            <button
              type="button"
              className={QUIET_BUTTON}
              disabled={busy !== null}
              onClick={() => void run("verify", api.verifyLogin)}
              title="軽いモデルに短い問い合わせを 1 回して確かめます（利用枠を少し使います）"
            >
              {busy === "verify" ? "確かめています…" : "確かめる"}
            </button>
            {!showForm && (
              <button type="button" className={QUIET_BUTTON} onClick={() => setEditing(true)}>
                入れ直す
              </button>
            )}
          </div>
        )}
      </div>
      {showForm && (
        <form
          className="space-y-2 rounded-xl border border-white/5 p-3"
          onSubmit={(event) => {
            event.preventDefault();
            void run("save", () => api.saveLoginToken(token));
          }}
        >
          <ol className="list-decimal space-y-1 pl-5 text-[12.5px] text-slate-400">
            <li>
              ターミナルで <code className="font-mono text-slate-200">claude setup-token</code>{" "}
              を実行し、ブラウザで許可します（ターミナルの claude のログインは変わりません）。
            </li>
            <li>
              表示されたトークン（<code className="font-mono">sk-ant-oat01-</code>
              で始まる 1 行）を下に貼って保存します。1 年ほど使えます。
            </li>
          </ol>
          <label className="flex items-center gap-2 text-[12.5px] text-slate-400">
            <span className="w-24 shrink-0">トークン</span>
            <input
              aria-label="長期トークン"
              type="password"
              autoComplete="off"
              className={INPUT}
              value={token}
              disabled={busy !== null}
              placeholder="sk-ant-oat01-…"
              onChange={(event) => setToken(event.target.value)}
            />
          </label>
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={busy !== null || !token.trim()}
              className="rounded-lg bg-cyan-600 px-3 py-1.5 text-[12.5px] text-white disabled:opacity-50"
            >
              {busy === "save" ? "保存しています…" : "保存"}
            </button>
            {editing && (
              <button
                type="button"
                className={QUIET_BUTTON}
                onClick={() => {
                  setEditing(false);
                  setToken("");
                }}
              >
                やめる
              </button>
            )}
            {status.configured && (
              <button
                type="button"
                className={QUIET_BUTTON}
                disabled={busy !== null}
                onClick={() => void run("clear", api.clearLoginToken)}
              >
                消す
              </button>
            )}
          </div>
          {needsToken && status.state !== "missing" && (
            <p className="text-[11.5px] text-slate-500">
              ループはログイン待ちのあいだも止まりません。入れ直すと、10 分以内に続きから動きます。
            </p>
          )}
        </form>
      )}
      {error && <p className="text-[12px] text-rose-400">{error}</p>}
    </section>
  );
}
