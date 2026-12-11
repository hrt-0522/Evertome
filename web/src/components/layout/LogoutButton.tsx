import { LogOut } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../../api/client";

/**
 * ログアウト（#283）。ID 提供元でログインした画面だけに出す。この Mac の上の画面は
 * ログインを使わずに開けるので出さない。押すと、提供元の側のログインも終える。
 */
export function LogoutButton({ collapsed }: { collapsed: boolean }) {
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    api
      .session()
      .then((session) => setSignedIn(session.kind === "token"))
      .catch(() => setSignedIn(false));
  }, []);

  if (!signedIn) return null;
  return (
    <a
      href="/api/v1/session:logout"
      title="ログアウト（ID 提供元のログインも終える）"
      className="flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[12px] text-slate-500 hover:bg-white/5 hover:text-slate-300"
    >
      <LogOut size={16} className="shrink-0" />
      {!collapsed && "ログアウト"}
    </a>
  );
}
