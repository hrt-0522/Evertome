import { LogOut } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useSession } from "../../api/hooks";
import { SHELL_LABELS } from "../../lib/router";

/**
 * ログアウト（#283）。ID 提供元でログインした画面だけに出す。この Mac の上の画面は
 * ログインを使わずに開けるので出さない。押すと、提供元の側のログインも終える。
 */
export function LogoutButton({ collapsed }: { collapsed: boolean }) {
  const { t } = useTranslation();
  const { data: session } = useSession();
  const signedIn = session?.kind === "token";

  if (!signedIn) return null;
  return (
    <a
      href="/api/v1/session:logout"
      title={t("shell.signOutHint")}
      className="text-muted-foreground flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[12px] hover:bg-white/5 hover:text-slate-300"
    >
      <LogOut size={16} className="shrink-0" />
      {!collapsed && SHELL_LABELS.signOut}
    </a>
  );
}
