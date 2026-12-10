import { LockKeyhole } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { onUnauthenticated } from "../../api/client";

/**
 * 画面のログイン（#151、ADR 0044）。この Mac の上で開いた画面は、何も入れずに使える
 * （client.ts が POST /session:local でクッキーを受け取る）。外から開いたときのログインは
 * ID 提供元に任せる作り（#283）で足すので、それまではその旨だけを出す。
 */
export function SessionGate({ children }: { children: ReactNode }) {
  const [locked, setLocked] = useState(false);

  useEffect(() => onUnauthenticated(() => setLocked(true)), []);

  if (!locked) return <>{children}</>;
  return (
    <main className="grid min-h-screen place-items-center p-6">
      <section aria-label="画面のログイン" className="glass w-full max-w-md space-y-3 rounded-2xl p-5">
        <div className="flex items-center gap-3">
          <div className="grid h-9 w-9 place-items-center rounded-xl bg-cyan-400/10 text-cyan-300">
            <LockKeyhole size={17} />
          </div>
          <div className="text-[14px] font-semibold text-slate-100">ログインが要ります</div>
        </div>
        <p className="text-[12.5px] text-slate-400">
          この Mac の外から開いています。外からのログイン（ID 提供元でのログイン）はまだ用意していません。 いまは Mac
          の上で開いてください。
        </p>
      </section>
    </main>
  );
}
