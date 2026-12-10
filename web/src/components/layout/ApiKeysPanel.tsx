import { KeySquare } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../../api/client";
import type { ApiKeyCreate, ApiKeyInfo, SessionInfo } from "../../api/types";
import { formatDateTime } from "../../lib/format";

const errorText = (caught: unknown) => (caught instanceof Error ? caught.message : String(caught));

const INPUT =
  "min-w-0 rounded-lg border border-white/10 bg-slate-950/60 px-2.5 py-1.5 text-[12.5px] text-slate-100 disabled:opacity-50";
const QUIET_BUTTON =
  "rounded-lg border border-white/10 px-3 py-1.5 text-[12.5px] text-slate-300 hover:bg-white/5 disabled:opacity-50";

const CLIENT_LABELS: Record<ApiKeyCreate["client"], string> = {
  web: "画面（ほかの端末のブラウザ）",
  desktop: "デスクトップ",
  mobile: "スマホ",
  cli: "CLI",
  mcp: "MCP",
};
const SCOPE_LABELS: Record<ApiKeyCreate["scopes"][number], string> = {
  read: "読む",
  operate: "本を作る操作",
  admin: "鍵・ログイン・公開・本を消す",
};
// 入口ごとの既定の範囲（docs/design/api.md 5 節。MCP は read と operate）
const DEFAULT_SCOPES: Record<ApiKeyCreate["client"], ApiKeyCreate["scopes"]> = {
  web: ["read", "operate"],
  desktop: ["read", "operate"],
  mobile: ["read", "operate"],
  cli: ["read", "operate"],
  mcp: ["read", "operate"],
};

/** 入口の鍵（#151）：ほかの端末・CLI・MCP が使う鍵の発行・一覧・取り消し。admin の鍵の画面だけに出す。 */
export function ApiKeysPanel() {
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [keys, setKeys] = useState<ApiKeyInfo[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [client, setClient] = useState<ApiKeyCreate["client"]>("web");
  const [scopes, setScopes] = useState<ApiKeyCreate["scopes"]>(DEFAULT_SCOPES.web);
  const [issued, setIssued] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const isAdmin = session?.key.scopes.includes("admin") ?? false;
  const load = useCallback(() => {
    api
      .apiKeys()
      .then((value) => {
        setKeys(value);
        setError(null);
      })
      .catch((caught) => setError(errorText(caught)));
  }, []);

  useEffect(() => {
    api
      .session()
      .then(setSession)
      .catch(() => setSession(null));
  }, []);
  useEffect(() => {
    if (isAdmin) load();
  }, [isAdmin, load]);

  if (!isAdmin) return null;

  const issue = () => {
    setBusy(true);
    api
      .createApiKey({ name: name.trim(), client, scopes, expires_in_days: null })
      .then((created) => {
        setIssued(created.value);
        setName("");
        load();
      })
      .catch((caught) => setError(errorText(caught)))
      .finally(() => setBusy(false));
  };
  const revoke = (key: ApiKeyInfo) => {
    api
      .deleteApiKey(key.id)
      .then(load)
      .catch((caught) => setError(errorText(caught)));
  };

  return (
    <section aria-label="入口の鍵" className="glass mb-5 space-y-3 rounded-2xl p-4">
      <div className="flex items-start gap-3">
        <div className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-cyan-400/10 text-cyan-300">
          <KeySquare size={17} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="text-[14px] font-semibold text-slate-100">入口の鍵</div>
          <div className="text-[12px] text-slate-500">
            ほかの端末の画面・スマホ・CLI・MCP がこのサーバーを使うための鍵です。この Mac
            の画面は鍵なしで使えます。鍵の値は作ったときに 1 回だけ出ます。
          </div>
        </div>
      </div>
      <ul className="space-y-1">
        {keys.map((key) => (
          <li key={key.id} className="flex items-center gap-3 text-[12.5px] text-slate-300" data-api-key={key.name}>
            <span className="min-w-0 flex-1 truncate">
              {key.name}（{CLIENT_LABELS[key.client]}・{key.scopes.map((scope) => SCOPE_LABELS[scope]).join("・")}）
            </span>
            <span className="text-[11.5px] text-slate-500">
              最後に使った {key.last_used_at ? formatDateTime(key.last_used_at) : "まだ"}
            </span>
            {!key.local_screen && session?.key.id !== key.id && (
              <button type="button" className={QUIET_BUTTON} onClick={() => revoke(key)}>
                取り消す
              </button>
            )}
          </li>
        ))}
      </ul>
      <form
        className="flex flex-wrap items-center gap-2 rounded-xl border border-white/5 p-3"
        onSubmit={(event) => {
          event.preventDefault();
          issue();
        }}
      >
        <input
          aria-label="鍵の名前"
          className={`${INPUT} flex-1`}
          placeholder="鍵の名前（例：iPhone の画面）"
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <select
          aria-label="入口"
          className={INPUT}
          value={client}
          onChange={(event) => {
            const value = event.target.value as ApiKeyCreate["client"];
            setClient(value);
            setScopes(DEFAULT_SCOPES[value]);
          }}
        >
          {Object.entries(CLIENT_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
        {(Object.keys(SCOPE_LABELS) as ApiKeyCreate["scopes"]).map((scope) => (
          <label key={scope} className="flex items-center gap-1 text-[12px] text-slate-400">
            <input
              type="checkbox"
              checked={scopes.includes(scope)}
              onChange={(event) =>
                setScopes((previous) =>
                  event.target.checked ? [...previous, scope] : previous.filter((item) => item !== scope),
                )
              }
            />
            {SCOPE_LABELS[scope]}
          </label>
        ))}
        <button
          type="submit"
          disabled={busy || !name.trim() || scopes.length === 0}
          className="rounded-lg bg-cyan-600 px-3 py-1.5 text-[12.5px] text-white disabled:opacity-50"
        >
          鍵を作る
        </button>
      </form>
      {issued && (
        <div className="space-y-1 rounded-xl bg-amber-400/10 p-3 text-[12.5px] text-amber-100">
          <div>この値は今しか出ません。使う端末に控えてください。</div>
          <code className="block font-mono break-all text-slate-100" data-issued-key>
            {issued}
          </code>
        </div>
      )}
      {error && <p className="text-[12px] text-rose-400">{error}</p>}
    </section>
  );
}
