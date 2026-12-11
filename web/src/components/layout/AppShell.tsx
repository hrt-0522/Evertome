import {
  Activity,
  BarChart3,
  BookOpen,
  Bot,
  FileText,
  Gauge,
  GitBranch,
  LayoutGrid,
  Link2,
  ListTree,
  MessageCircle,
  MessagesSquare,
  PanelLeftClose,
  PanelLeftOpen,
  PlaySquare,
  Sparkles,
  Table2,
  Waypoints,
  Wrench,
  BookMarked,
} from "lucide-react";
import { useEffect, type ReactNode } from "react";
import { type Tab, docsHref, bookHref, runHref } from "../../lib/router";
import { useStoredBoolean } from "../../lib/storage";
import { type PaneWidthRule, ResizeHandle, usePaneWidth } from "../ui/ResizeHandle";
import { CHAT_INSERT, ChatPanel, useChatOpen, useChatWidth } from "./ChatPanel";
import { LogoutButton } from "./LogoutButton";
import { ServerNotice } from "./ServerNotice";

const NAV_WIDTH: PaneWidthRule = {
  storageKey: "textbook-creator.nav.width",
  defaultWidth: 240,
  minWidth: 180,
  maxWidth: 420,
  maxScreenFraction: 0.3,
};

const TAB_META: Record<Tab, { label: string; icon: typeof Activity }> = {
  overview: { label: "概要", icon: Waypoints },
  trace: { label: "トレース", icon: ListTree },
  metrics: { label: "メトリクス", icon: BarChart3 },
  roles: { label: "役とスキル", icon: Bot },
  domain: { label: "本の状態", icon: Table2 },
};

export type Section =
  "books" | "book" | "intake" | "docs" | "runs" | "run" | "outputs" | "finish" | "revise" | "ledger" | "links";

interface AppShellProps {
  section: Section;
  bookId?: string;
  bookName?: string;
  runId?: string;
  tab?: Tab;
  connected?: boolean;
  header?: ReactNode;
  children: ReactNode;
}

export function AppShell(props: AppShellProps) {
  const { section, bookId, bookName, runId, tab, connected, header, children } = props;
  const [chatOpen, setChatOpen] = useChatOpen();
  const [chatWidth, setChatWidth] = useChatWidth();
  const [navCollapsed, setNavCollapsed] = useStoredBoolean("textbook-creator.nav.collapsed", false);
  const [navWidth, setNavWidth] = usePaneWidth(NAV_WIDTH);
  // ページがチャットに文を入れたら、欄を開く（入れるのは欄の中の入力欄）
  useEffect(() => {
    const open = () => setChatOpen(true);
    window.addEventListener(CHAT_INSERT, open);
    return () => window.removeEventListener(CHAT_INSERT, open);
  }, [setChatOpen]);
  return (
    <div className="flex min-h-screen">
      <aside
        style={navCollapsed ? undefined : { width: navWidth }}
        className={`sticky top-0 flex h-screen shrink-0 flex-col border-r border-white/5 bg-black/20 py-5 backdrop-blur transition-[width] ${
          navCollapsed ? "w-14 px-2" : "px-3"
        }`}
      >
        {!navCollapsed && (
          <ResizeHandle
            rule={NAV_WIDTH}
            width={navWidth}
            onResize={setNavWidth}
            side="right"
            label="メニューの幅を変える"
          />
        )}
        <a href="#/" className="mb-6 flex items-center gap-2 px-1.5" title="Textbook Creator">
          <div className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-gradient-to-br from-cyan-400 to-violet-500 text-slate-950">
            <GitBranch size={17} strokeWidth={2.5} />
          </div>
          {!navCollapsed && (
            <div>
              <div className="text-sm font-semibold tracking-wide text-slate-100">Textbook Creator</div>
              <div className="text-[10px] text-slate-500">本をつくるループ</div>
            </div>
          )}
        </a>
        <nav className="flex flex-col gap-1 text-[13px]">
          <NavItem collapsed={navCollapsed} href="#/" active={section === "books"} icon={LayoutGrid} label="本の一覧" />
          {bookId && (
            <>
              {navCollapsed ? (
                <div className="mx-2 my-3 border-t border-white/10" />
              ) : (
                <div className="mt-4 mb-1 truncate px-2 text-[11px] font-medium text-slate-400" title={bookName}>
                  {bookName ?? bookId}
                </div>
              )}
              <NavItem
                collapsed={navCollapsed}
                href={bookHref(bookId)}
                active={section === "book"}
                icon={Gauge}
                label="状態と操作"
              />
              <NavItem
                collapsed={navCollapsed}
                href={bookHref(bookId, "intake")}
                active={section === "intake"}
                icon={MessagesSquare}
                label="要件定義"
              />
              <NavItem
                collapsed={navCollapsed}
                href={docsHref(bookId)}
                active={section === "docs"}
                icon={FileText}
                label="設計書"
              />
              <NavItem
                collapsed={navCollapsed}
                href={bookHref(bookId, "runs")}
                active={section === "runs"}
                icon={PlaySquare}
                label="実行の一覧"
              />
              <NavItem
                collapsed={navCollapsed}
                href={bookHref(bookId, "outputs")}
                active={section === "outputs"}
                icon={BookOpen}
                label="成果物"
              />
              <NavItem
                collapsed={navCollapsed}
                href={bookHref(bookId, "finish")}
                active={section === "finish"}
                icon={Sparkles}
                label="仕上げ"
              />
              <NavItem
                collapsed={navCollapsed}
                href={bookHref(bookId, "revise")}
                active={section === "revise"}
                icon={Wrench}
                label="修正"
              />
              <NavItem
                collapsed={navCollapsed}
                href={bookHref(bookId, "ledger")}
                active={section === "ledger"}
                icon={BookMarked}
                label="決めごと台帳"
              />
              <NavItem
                collapsed={navCollapsed}
                href={bookHref(bookId, "links")}
                active={section === "links"}
                icon={Link2}
                label="参照したリンク"
              />
            </>
          )}
          {bookId && runId && (
            <>
              {navCollapsed ? (
                <div className="mx-2 my-3 border-t border-white/10" title={runId} />
              ) : (
                <div className="mt-4 mb-1 truncate px-2 font-mono text-[10px] text-slate-500" title={runId}>
                  {runId}
                </div>
              )}
              {(Object.keys(TAB_META) as Tab[]).map((key) => (
                <NavItem
                  collapsed={navCollapsed}
                  key={key}
                  href={runHref(bookId, runId, key)}
                  active={tab === key}
                  icon={TAB_META[key].icon}
                  label={TAB_META[key].label}
                />
              ))}
            </>
          )}
        </nav>
        <div className="mt-auto flex flex-col gap-3">
          {runId && (
            <div
              className="flex items-center gap-2 px-2 text-[11px] text-slate-500"
              title={connected ? "ライブ接続中" : "接続していない"}
            >
              <span
                className={`h-2 w-2 shrink-0 rounded-full ${connected ? "bg-lime-400 shadow-[0_0_8px_#a3e635]" : "bg-slate-600"}`}
              />
              {!navCollapsed && (connected ? "ライブ接続中" : "接続していない")}
            </div>
          )}
          <button
            type="button"
            onClick={() => setChatOpen(!chatOpen)}
            title={chatOpen ? "チャットを閉じる" : "チャットを開く（使い方を聞く・修正を頼む）"}
            className={`flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] transition-colors ${
              chatOpen
                ? "bg-cyan-400/10 text-cyan-200 ring-1 ring-cyan-400/20"
                : "text-slate-300 hover:bg-white/5 hover:text-slate-100"
            }`}
          >
            <MessageCircle size={16} className="shrink-0" />
            {!navCollapsed && "チャット"}
          </button>
          <LogoutButton collapsed={navCollapsed} />
          <button
            type="button"
            onClick={() => setNavCollapsed(!navCollapsed)}
            title={navCollapsed ? "メニューを広げる" : "メニューをたたむ"}
            className="flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[12px] text-slate-500 hover:bg-white/5 hover:text-slate-300"
          >
            {navCollapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
            {!navCollapsed && "たたむ"}
          </button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 px-6 py-5">
        <ServerNotice />
        {header}
        {children}
      </main>
      {chatOpen && (
        <ChatPanel
          bookId={bookId}
          section={section}
          width={chatWidth}
          onResize={setChatWidth}
          onClose={() => setChatOpen(false)}
        />
      )}
    </div>
  );
}

interface NavLinkProps {
  href: string;
  active: boolean;
  icon: typeof Activity;
  label: string;
}

/** 左のメニューの 1 行。たたんでいるときはアイコンだけにし、名前はマウスを載せると出す。 */
function NavItem({ href, active, icon: Icon, label, collapsed }: NavLinkProps & { collapsed: boolean }) {
  return (
    <a
      href={href}
      title={collapsed ? label : undefined}
      className={`flex items-center gap-2.5 rounded-lg px-2.5 py-2 transition-colors ${
        active
          ? "bg-cyan-400/10 text-cyan-200 ring-1 ring-cyan-400/20"
          : "text-slate-400 hover:bg-white/5 hover:text-slate-200"
      }`}
    >
      <Icon size={16} className="shrink-0" />
      {!collapsed && label}
    </a>
  );
}
