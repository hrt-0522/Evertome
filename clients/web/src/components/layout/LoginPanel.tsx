import { KeyRound } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useState } from "react";
import { api } from "../../api/client";
import { useAgentLogin, useStore } from "../../api/hooks";
import type { LoginStatus } from "../../api/models";
import { queryKeys } from "../../api/queries";
import { formatDateTime } from "../../lib/format";

const errorText = (caught: unknown) => (caught instanceof Error ? caught.message : String(caught));

const INPUT =
  "min-w-0 flex-1 rounded-lg border border-border bg-popover px-2.5 py-1.5 font-mono text-[12.5px] text-foreground disabled:opacity-50";
const QUIET_BUTTON =
  "rounded-lg border border-border px-3 py-1.5 text-[12.5px] text-foreground hover:bg-muted disabled:opacity-50";

/**
 * アプリのログイン：エージェントが使う長期トークン（claude setup-token で作るサブスクリプションのもの）。
 * ターミナルの claude のログインとは分けて、アプリ専用に保存する。トークンの値は画面に戻らない。
 */
export function LoginPanel() {
  // ループがログインで失敗したら、知らせ（server.updated）で読み直して画面にも出す
  const { t } = useTranslation();
  const login = useAgentLogin();
  const status = login.data;
  const store = useStore();
  const setStatus = (value: LoginStatus) => store(queryKeys.agentLogin(), value);
  const [actionError, setError] = useState<string | null>(null);
  const error = actionError ?? login.error;
  const [editing, setEditing] = useState(false);
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState<"save" | "verify" | "clear" | null>(null);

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
    return error ? <div className="text-destructive text-[12px]">{error}</div> : null;
  }
  const needsToken = status.state !== "ok";
  const showForm = editing || status.state === "missing" || status.state === "failed";
  const tone =
    status.state === "ok"
      ? "bg-success/10 text-success"
      : status.state === "renew_soon"
        ? "bg-warning/10 text-warning"
        : "bg-destructive/10 text-destructive";

  return (
    <section aria-label={t("login.section")} className="glass space-y-3 rounded-2xl p-4">
      <div className="flex items-start gap-3">
        <div className={`grid h-9 w-9 shrink-0 place-items-center rounded-xl ${tone}`}>
          <KeyRound size={17} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-foreground text-[14px] font-semibold">
            {t("login.headline")}
            <span data-login-state={status.state}>{t(`login.state.${status.state}`)}</span>
          </div>
          <div className="text-muted-foreground text-[12px]">
            {t("login.about")}
            {status.configured && (
              <>
                {" "}
                {t("login.savedAndExpires", {
                  saved: formatDateTime(status.saved_at),
                  expires: formatDateTime(status.expires_hint),
                })}
              </>
            )}
          </div>
          {status.failure_message && (
            <div className="text-destructive mt-1 text-[12px]">
              {formatDateTime(status.failed_at)}：{status.failure_message}
            </div>
          )}
          {status.checked_at && (
            <div className={`mt-1 text-[12px] ${status.check_ok ? "text-success" : "text-warning"}`}>
              {t("login.checked", { time: formatDateTime(status.checked_at), message: status.check_message })}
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
              title={t("login.verifyHint")}
            >
              {busy === "verify" ? t("login.verifying") : t("login.verify")}
            </button>
            {!showForm && (
              <button type="button" className={QUIET_BUTTON} onClick={() => setEditing(true)}>
                {t("login.replace")}
              </button>
            )}
          </div>
        )}
      </div>
      {showForm && (
        <form
          className="border-border space-y-2 rounded-xl border p-3"
          onSubmit={(event) => {
            event.preventDefault();
            void run("save", () => api.saveLoginToken(token));
          }}
        >
          <ol className="text-muted-foreground list-decimal space-y-1 pl-5 text-[12.5px]">
            <li>
              {t("login.stepRunBefore")} <code className="text-foreground font-mono">claude setup-token</code>{" "}
              {t("login.stepRunAfter")}
            </li>
            <li>
              {t("login.stepPasteBefore")}
              <code className="font-mono">sk-ant-oat01-</code>
              {t("login.stepPasteAfter")}
            </li>
          </ol>
          <label className="text-muted-foreground flex items-center gap-2 text-[12.5px]">
            <span className="w-24 shrink-0">{t("login.token")}</span>
            <input
              aria-label={t("login.tokenLabel")}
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
              className="bg-primary text-foreground rounded-lg px-3 py-1.5 text-[12.5px] disabled:opacity-50"
            >
              {busy === "save" ? t("login.saving") : t("login.save")}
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
                {t("login.cancel")}
              </button>
            )}
            {status.configured && (
              <button
                type="button"
                className={QUIET_BUTTON}
                disabled={busy !== null}
                onClick={() => void run("clear", api.clearLoginToken)}
              >
                {t("login.remove")}
              </button>
            )}
          </div>
          {needsToken && status.state !== "missing" && (
            <p className="text-muted-foreground text-[11.5px]">{t("login.neverStops")}</p>
          )}
        </form>
      )}
      {error && <p className="text-destructive text-[12px]">{error}</p>}
    </section>
  );
}
