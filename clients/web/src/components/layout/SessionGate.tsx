import { LockKeyhole, LogIn } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useEffect, useState, type ReactNode } from "react";
import { onUnauthenticated } from "../../api/http";

/** 外から開いた画面のログインを始める場所（サーバーが提供元に飛ばす。#283） */
export const loginUrl = (returnTo: string) => `/api/v1/session:login?return_to=${encodeURIComponent(returnTo)}`;

/** 提供元でのログインに失敗して戻ってきたときの理由（サーバーが ?login_error= に付ける） */
function takeLoginError(): string | null {
  const params = new URLSearchParams(window.location.search);
  const reason = params.get("login_error");
  if (reason !== null) {
    // 理由は 1 回だけ出す（読み込み直したら消える）
    window.history.replaceState(null, "", window.location.pathname);
  }
  return reason;
}

/**
 * 画面のログイン（#151・#283、ADR 0044）。この Mac の上で開いた画面は、何も入れずに使える
 * （client.ts が POST /session:local でクッキーを受け取る）。外から開いた画面は、ID 提供元で
 * ログインする（サーバーが提供元とやり取りし、ブラウザにはクッキーだけを返す）。
 */
export function SessionGate({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const [locked, setLocked] = useState(false);
  const [loginError] = useState(takeLoginError);
  // 提供元が設定されているか（資源のメタデータに提供元が載っているか）。null は確かめ中
  const [providerReady, setProviderReady] = useState<boolean | null>(null);

  useEffect(() => onUnauthenticated(() => setLocked(true)), []);
  useEffect(() => {
    if (!locked) return;
    fetch("/.well-known/oauth-protected-resource")
      .then((response) => (response.ok ? response.json() : {}))
      .then((metadata: { authorization_servers?: string[] }) =>
        setProviderReady((metadata.authorization_servers ?? []).length > 0),
      )
      .catch(() => setProviderReady(false));
  }, [locked]);

  if (!locked) return <>{children}</>;
  const returnTo = `${window.location.pathname}${window.location.search}`;
  return (
    <main className="grid min-h-screen place-items-center p-6">
      <section aria-label={t("session.section")} className="glass w-full max-w-md space-y-3 rounded-2xl p-5">
        <div className="flex items-center gap-3">
          <div className="bg-primary/10 text-primary grid h-9 w-9 place-items-center rounded-xl">
            <LockKeyhole size={17} />
          </div>
          <div className="text-foreground text-[14px] font-semibold">{t("session.required")}</div>
        </div>
        {loginError && (
          <p role="alert" className="bg-destructive/10 text-destructive rounded-lg px-3 py-2 text-[12.5px]">
            {t("session.failed", { error: loginError })}
          </p>
        )}
        {providerReady === false && <p className="text-muted-foreground text-[12.5px]">{t("session.noProvider")}</p>}
        {providerReady && (
          <>
            <p className="text-muted-foreground text-[12.5px]">{t("session.withProvider")}</p>
            <a
              href={loginUrl(returnTo)}
              className="bg-primary text-foreground hover:bg-primary inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-[12.5px]"
            >
              <LogIn size={14} /> {t("session.signIn")}
            </a>
          </>
        )}
      </section>
    </main>
  );
}
