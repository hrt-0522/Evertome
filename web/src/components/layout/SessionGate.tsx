import { LockKeyhole } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { api, onUnauthenticated } from "../../api/client";

const errorText = (caught: unknown) => (caught instanceof Error ? caught.message : String(caught));

/**
 * 画面のログイン（#151）。この Mac の上で開いた画面は、鍵を入れずに使える（client.ts が
 * クッキーを受け取る）。外から開いて鍵がないときだけ、鍵を入れる画面を出す。
 */
export function SessionGate({ children }: { children: ReactNode }) {
  const [locked, setLocked] = useState(false);
  const [key, setKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => onUnauthenticated(() => setLocked(true)), []);

  if (!locked) return <>{children}</>;
  return (
    <main className="grid min-h-screen place-items-center p-6">
      <form
        aria-label="画面のログイン"
        className="glass w-full max-w-md space-y-3 rounded-2xl p-5"
        onSubmit={(event) => {
          event.preventDefault();
          setBusy(true);
          setError(null);
          api
            .login(key.trim())
            .then(() => window.location.reload())
            .catch((caught) => setError(errorText(caught)))
            .finally(() => setBusy(false));
        }}
      >
        <div className="flex items-center gap-3">
          <div className="grid h-9 w-9 place-items-center rounded-xl bg-cyan-400/10 text-cyan-300">
            <LockKeyhole size={17} />
          </div>
          <div className="text-[14px] font-semibold text-slate-100">入口の鍵を入れてください</div>
        </div>
        <p className="text-[12.5px] text-slate-400">
          この Mac の外から開いています。Mac
          で開いた画面の「入口の鍵」で、この端末用の鍵（入口：画面）を作り、下に貼ります。
        </p>
        <input
          aria-label="入口の鍵"
          type="password"
          autoComplete="off"
          className="w-full rounded-lg border border-white/10 bg-slate-950/60 px-2.5 py-1.5 font-mono text-[12.5px] text-slate-100"
          placeholder="tck_…"
          value={key}
          disabled={busy}
          onChange={(event) => setKey(event.target.value)}
        />
        <button
          type="submit"
          disabled={busy || !key.trim()}
          className="rounded-lg bg-cyan-600 px-3 py-1.5 text-[12.5px] text-white disabled:opacity-50"
        >
          {busy ? "確かめています…" : "ログイン"}
        </button>
        {error && <p className="text-[12px] text-rose-400">{error}</p>}
      </form>
    </main>
  );
}
