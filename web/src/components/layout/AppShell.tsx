import { Link } from "@tanstack/react-router";
import {
  ArrowLeft,
  BookMarked,
  BookOpen,
  ChevronRight,
  FileText,
  Gauge,
  GitBranch,
  LayoutGrid,
  Link2,
  MessageCircle,
  MessagesSquare,
  PanelLeftClose,
  PanelLeftOpen,
  PlaySquare,
  Sparkles,
  Wrench,
} from "lucide-react";
import { useEffect, type ReactNode } from "react";
import {
  type PageLink,
  SECTION_LABELS,
  type Section,
  type Tab,
  bookLink,
  booksLink,
  breadcrumbsFor,
  sectionLink,
} from "../../lib/router";
import { useStoredBoolean } from "../../lib/storage";
import { type PaneWidthRule, ResizeHandle, usePaneWidth } from "../ui/ResizeHandle";
import { CHAT_INSERT, ChatPanel, useChatOpen, useChatWidth } from "./ChatPanel";
import { LogoutButton } from "./LogoutButton";
import { ServerNotice } from "./ServerNotice";

export type { Section } from "../../lib/router";

const NAV_WIDTH: PaneWidthRule = {
  storageKey: "textbook-creator.nav.width",
  defaultWidth: 240,
  minWidth: 180,
  maxWidth: 420,
  maxScreenFraction: 0.3,
};

type BookSection = keyof typeof SECTION_LABELS;

/**
 * 本の中の左の案内。見出しは押せない区切り（docs/design/ui.md 2 節）。
 * まだ作っていないページ（章・公開・本の設定）は、作るときにここへ足す（#359・#360）。
 */
const BOOK_NAV: { heading?: string; items: { section: BookSection; icon: typeof Gauge }[] }[] = [
  {
    heading: "つくる",
    items: [
      { section: "intake", icon: MessagesSquare },
      { section: "docs", icon: FileText },
      { section: "runs", icon: PlaySquare },
    ],
  },
  {
    heading: "確かめて直す",
    items: [
      { section: "finish", icon: Sparkles },
      { section: "revise", icon: Wrench },
      { section: "ledger", icon: BookMarked },
      { section: "links", icon: Link2 },
    ],
  },
  { heading: "届ける", items: [{ section: "outputs", icon: BookOpen }] },
];

interface AppShellProps {
  section: Section;
  bookId?: string;
  bookName?: string;
  runId?: string;
  tab?: Tab;
  docId?: string | null;
  header?: ReactNode;
  children: ReactNode;
}

export function AppShell(props: AppShellProps) {
  const { section, bookId, bookName, header, children } = props;
  const crumbs = breadcrumbsFor(props);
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
        <Link {...booksLink()} className="mb-6 flex items-center gap-2 px-1.5" title="Textbook Creator">
          <div className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-gradient-to-br from-cyan-400 to-violet-500 text-slate-950">
            <GitBranch size={17} strokeWidth={2.5} />
          </div>
          {!navCollapsed && (
            <div>
              <div className="text-sm font-semibold tracking-wide text-slate-100">Textbook Creator</div>
              <div className="text-[10px] text-slate-500">本をつくるループ</div>
            </div>
          )}
        </Link>
        <nav aria-label="案内" className="flex flex-col gap-1 text-[13px]">
          {bookId ? (
            <>
              <NavItem collapsed={navCollapsed} link={booksLink()} active={false} icon={ArrowLeft} label="すべての本" />
              {navCollapsed ? (
                <div className="mx-2 my-3 border-t border-white/10" />
              ) : (
                <div className="mt-4 mb-1 truncate px-2 text-[12px] font-semibold text-slate-200" title={bookName}>
                  {bookName ?? bookId}
                </div>
              )}
              <NavItem
                collapsed={navCollapsed}
                link={bookLink(bookId)}
                active={section === "book"}
                icon={Gauge}
                label="概要"
              />
              {BOOK_NAV.map((group) => (
                <div key={group.heading} className="flex flex-col gap-1">
                  {navCollapsed ? (
                    <div className="mx-2 my-2 border-t border-white/5" />
                  ) : (
                    <div className="mt-3 mb-0.5 px-2.5 text-[11px] text-slate-400">{group.heading}</div>
                  )}
                  {group.items.map((item) => (
                    <NavItem
                      key={item.section}
                      collapsed={navCollapsed}
                      link={sectionLink(item.section, bookId)}
                      active={section === item.section || (item.section === "runs" && section === "run")}
                      icon={item.icon}
                      label={SECTION_LABELS[item.section]}
                    />
                  ))}
                </div>
              ))}
            </>
          ) : (
            <NavItem
              collapsed={navCollapsed}
              link={booksLink()}
              active={section === "books"}
              icon={LayoutGrid}
              label="本の一覧"
            />
          )}
        </nav>
        <div className="mt-auto flex flex-col gap-3">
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
        {crumbs.length > 0 && <Breadcrumbs crumbs={crumbs} />}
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
  link: PageLink;
  active: boolean;
  icon: typeof Gauge;
  label: string;
}

/** 左のメニューの 1 行。たたんでいるときはアイコンだけにし、名前はマウスを載せると出す。 */
function NavItem({ link, active, icon: Icon, label, collapsed }: NavLinkProps & { collapsed: boolean }) {
  return (
    <Link
      {...link}
      title={collapsed ? label : undefined}
      aria-label={collapsed ? label : undefined}
      aria-current={active ? "page" : undefined}
      className={`flex items-center gap-2.5 rounded-lg px-2.5 py-2 transition-colors ${
        active
          ? "bg-cyan-400/10 text-cyan-200 ring-1 ring-cyan-400/20"
          : "text-slate-400 hover:bg-white/5 hover:text-slate-200"
      }`}
    >
      <Icon size={16} className="shrink-0" />
      {!collapsed && label}
    </Link>
  );
}

/** パンくず（本の一覧より下のページ。名前は左の案内と同じ。docs/design/ui.md 5 節） */
function Breadcrumbs({ crumbs }: { crumbs: ReturnType<typeof breadcrumbsFor> }) {
  return (
    <nav aria-label="パンくず" className="mb-3 text-[12px] text-slate-400">
      <ol className="flex flex-wrap items-center gap-1">
        {crumbs.map((crumb, index) => (
          <li key={`${index}-${crumb.label}`} className="flex min-w-0 items-center gap-1">
            {index > 0 && <ChevronRight size={12} aria-hidden="true" className="shrink-0 text-slate-600" />}
            {crumb.current || !crumb.link ? (
              <span aria-current={crumb.current ? "page" : undefined} className="truncate text-slate-200">
                {crumb.label}
              </span>
            ) : (
              <Link {...crumb.link} className="truncate hover:text-slate-200 hover:underline">
                {crumb.label}
              </Link>
            )}
          </li>
        ))}
      </ol>
    </nav>
  );
}
