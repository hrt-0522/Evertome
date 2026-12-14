import { Link } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import {
  ArrowLeft,
  BookMarked,
  BookOpen,
  BookText,
  ChevronRight,
  CircleHelp,
  FileText,
  Gauge,
  GitBranch,
  GitCompare,
  LayoutGrid,
  ListTree,
  Activity,
  Menu,
  Link2,
  MessageCircle,
  MessagesSquare,
  PanelLeftClose,
  PanelLeftOpen,
  PlaySquare,
  Rocket,
  Settings,
  SlidersHorizontal,
  Sparkles,
  Wrench,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import {
  type ChapterTab,
  type PageLink,
  NAV_GROUP_LABELS,
  SECTION_LABELS,
  SHELL_LABELS,
  type Section,
  type Tab,
  bookLink,
  booksLink,
  breadcrumbsFor,
  sectionLink,
  settingsLink,
  guideLink,
  statusLink,
  tracesLink,
} from "../../lib/router";
import { useStatus } from "../../api/hooks";
import { useStoredBoolean } from "../../lib/storage";
import { Button } from "../ui/button";
import { type PaneWidthRule, ResizeHandle, usePaneWidth } from "../ui/ResizeHandle";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "../ui/sheet";
import { CHAT_INSERT, ChatPanel, useChatOpen, useChatWidth } from "./ChatPanel";
import { LogoutButton } from "./LogoutButton";
import { ServerNotice } from "./ServerNotice";

export type { Section } from "../../lib/router";

const NAV_WIDTH: PaneWidthRule = {
  storageKey: "evertome.nav.width",
  defaultWidth: 240,
  minWidth: 180,
  maxWidth: 420,
  maxScreenFraction: 0.3,
};

type BookSection = keyof typeof SECTION_LABELS;

/**
 * 本の中の左の案内。見出しは押せない区切り（docs/design/ui.md 2 節）。
 */
const BOOK_NAV: { heading?: string; items: { section: BookSection; icon: typeof Gauge }[] }[] = [
  {
    heading: NAV_GROUP_LABELS.build,
    items: [
      { section: "intake", icon: MessagesSquare },
      { section: "docs", icon: FileText },
      { section: "chapters", icon: BookText },
      { section: "runs", icon: PlaySquare },
    ],
  },
  {
    heading: NAV_GROUP_LABELS.review,
    items: [
      { section: "finish", icon: Sparkles },
      { section: "revise", icon: Wrench },
      { section: "ledger", icon: BookMarked },
      { section: "links", icon: Link2 },
    ],
  },
  {
    heading: NAV_GROUP_LABELS.deliver,
    items: [
      { section: "outputs", icon: BookOpen },
      { section: "releases", icon: Rocket },
      { section: "changes", icon: GitCompare },
    ],
  },
  // 本の設定は 1 項目だけなので、見出しを付けず区切り線で分ける
  { items: [{ section: "bookSettings", icon: SlidersHorizontal }] },
];

interface AppShellProps {
  section: Section;
  bookId?: string;
  bookName?: string;
  runId?: string;
  tab?: Tab;
  docId?: string | null;
  chapterId?: string;
  chapterTab?: ChapterTab;
  traceBookId?: string;
  traceLabel?: string;
  header?: ReactNode;
  children: ReactNode;
}

export function AppShell(props: AppShellProps) {
  const { section, bookId, bookName, header, children } = props;
  const { t } = useTranslation();
  const crumbs = breadcrumbsFor(props);
  const [chatOpen, setChatOpen] = useChatOpen();
  const [chatWidth, setChatWidth] = useChatWidth();
  const [navCollapsed, setNavCollapsed] = useStoredBoolean("evertome.nav.collapsed", false);
  const [navWidth, setNavWidth] = usePaneWidth(NAV_WIDTH);
  // ページがチャットに文を入れたら、欄を開く（入れるのは欄の中の入力欄）
  useEffect(() => {
    const open = () => setChatOpen(true);
    window.addEventListener(CHAT_INSERT, open);
    return () => window.removeEventListener(CHAT_INSERT, open);
  }, [setChatOpen]);
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <PhoneBar section={section} bookId={bookId} bookName={bookName} />
      <aside
        style={navCollapsed ? undefined : { width: navWidth }}
        className={`border-border bg-inset sticky top-0 hidden h-screen shrink-0 flex-col border-r py-5 backdrop-blur transition-[width] md:flex ${
          navCollapsed ? "w-14 px-2" : "px-3"
        }`}
      >
        {!navCollapsed && (
          <ResizeHandle
            rule={NAV_WIDTH}
            width={navWidth}
            onResize={setNavWidth}
            side="right"
            label={t("shell.resizeNav")}
          />
        )}
        <Link {...booksLink()} className="mb-6 flex items-center gap-2 px-1.5" title="Evertome">
          <div className="from-primary to-function text-primary-foreground grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-gradient-to-br">
            <GitBranch size={17} strokeWidth={2.5} />
          </div>
          {!navCollapsed && (
            <div>
              <div className="text-foreground text-sm font-semibold tracking-wide">Evertome</div>
              <div className="text-muted-foreground text-[10px]">{t("shell.tagline")}</div>
            </div>
          )}
        </Link>
        {/* 項目が増えて画面の高さを超えたら、案内だけを巻き取る（下のチャット・ログアウトはいつも見える） */}
        <div className="-mx-1 min-h-0 flex-1 overflow-y-auto px-1">
          <ShellNav section={section} bookId={bookId} bookName={bookName} collapsed={navCollapsed} />
        </div>
        <div className="mt-3 flex shrink-0 flex-col gap-3">
          <LogoutButton collapsed={navCollapsed} />
          <button
            type="button"
            onClick={() => setNavCollapsed(!navCollapsed)}
            title={navCollapsed ? t("shell.expandNav") : t("shell.collapseNav")}
            className="text-muted-foreground hover:bg-muted hover:text-foreground flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[12px]"
          >
            {navCollapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
            {!navCollapsed && SHELL_LABELS.collapse}
          </button>
        </div>
      </aside>
      {/* 浮かぶチャットのボタンが表や下のボタンを隠さないよう、本文の下に余白を取る */}
      <main className="min-w-0 flex-1 px-4 pt-4 pb-24 md:px-6 md:pt-5">
        <ServerNotice />
        {crumbs.length > 0 && <Breadcrumbs crumbs={crumbs} />}
        {header}
        {children}
      </main>
      {!chatOpen && <ChatLauncher onOpen={() => setChatOpen(true)} />}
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

/** 左の案内の中身。広い画面の左の欄と、狭い画面の引き出しで同じものを使う（#370） */
function ShellNav({
  section,
  bookId,
  bookName,
  collapsed,
  onNavigate,
}: {
  section: Section;
  bookId?: string;
  bookName?: string;
  collapsed: boolean;
  /** 案内を選んだとき（引き出しを閉じる） */
  onNavigate?: () => void;
}) {
  const { t } = useTranslation();
  return (
    <nav aria-label={t("shell.navigation")} className="flex flex-col gap-1 text-[13px]">
      {bookId ? (
        <>
          <NavItem
            onNavigate={onNavigate}
            collapsed={collapsed}
            link={booksLink()}
            active={false}
            icon={ArrowLeft}
            label={SHELL_LABELS.allBooks}
          />
          {collapsed ? (
            <div className="border-border mx-2 my-3 border-t" />
          ) : (
            <div className="text-foreground mt-4 mb-1 truncate px-2 text-[12px] font-semibold" title={bookName}>
              {bookName ?? bookId}
            </div>
          )}
          <NavItem
            onNavigate={onNavigate}
            collapsed={collapsed}
            link={bookLink(bookId)}
            active={section === "book"}
            icon={Gauge}
            label={SHELL_LABELS.overview}
          />
          {BOOK_NAV.map((group) => (
            <div key={group.heading ?? group.items[0].section} className="flex flex-col gap-1">
              {collapsed || !group.heading ? (
                <div className={`border-border border-t ${collapsed ? "mx-2 my-2" : "mx-2.5 mt-3 mb-1"}`} />
              ) : (
                <div className="text-muted-foreground mt-3 mb-0.5 px-2.5 text-[11px]">{group.heading}</div>
              )}
              {group.items.map((item) => (
                <NavItem
                  onNavigate={onNavigate}
                  key={item.section}
                  collapsed={collapsed}
                  link={sectionLink(item.section, bookId)}
                  active={
                    section === item.section ||
                    (item.section === "runs" && section === "run") ||
                    (item.section === "chapters" && section === "chapter")
                  }
                  icon={item.icon}
                  label={SECTION_LABELS[item.section]}
                />
              ))}
            </div>
          ))}
        </>
      ) : (
        <>
          <NavItem
            onNavigate={onNavigate}
            collapsed={collapsed}
            link={booksLink()}
            active={section === "books"}
            icon={LayoutGrid}
            label={SHELL_LABELS.books}
          />
          <StatusNavItem onNavigate={onNavigate} collapsed={collapsed} active={section === "status"} />
          <NavItem
            onNavigate={onNavigate}
            collapsed={collapsed}
            link={tracesLink()}
            active={section === "traces" || section === "trace"}
            icon={ListTree}
            label={SHELL_LABELS.traces}
          />
          <NavItem
            onNavigate={onNavigate}
            collapsed={collapsed}
            link={settingsLink()}
            active={section === "settings"}
            icon={Settings}
            label={SHELL_LABELS.settings}
          />
        </>
      )}
      {/* 使い方はどこからでも開ける（本の中でも。#487） */}
      <div className={`border-border border-t ${collapsed ? "mx-2 my-2" : "mx-2.5 mt-3 mb-1"}`} />
      <NavItem
        onNavigate={onNavigate}
        collapsed={collapsed}
        link={guideLink()}
        active={section === "guide"}
        icon={CircleHelp}
        label={SHELL_LABELS.guide}
      />
    </nav>
  );
}

/**
 * 狭い画面（md より狭い）の上の帯。案内は画面を占めないよう引き出しにたたむ（#370、ui.md 7 節）。
 * 引き出しの中は広い画面の案内と同じ。選ぶと閉じる。
 */
function PhoneBar({ section, bookId, bookName }: { section: Section; bookId?: string; bookName?: string }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  return (
    <header className="border-border bg-background/90 sticky top-0 z-30 flex items-center gap-2 border-b px-3 py-2 backdrop-blur md:hidden">
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetTrigger render={<Button variant="ghost" size="icon" aria-label={t("shell.openMenu")} />}>
          <Menu />
        </SheetTrigger>
        <SheetContent side="left" className="w-72 overflow-y-auto p-3">
          <SheetTitle className="px-1.5 text-sm">{SHELL_LABELS.menu}</SheetTitle>
          <ShellNav
            section={section}
            bookId={bookId}
            bookName={bookName}
            collapsed={false}
            onNavigate={() => setOpen(false)}
          />
        </SheetContent>
      </Sheet>
      <Link {...booksLink()} className="flex min-w-0 items-center gap-2">
        <div className="from-primary to-function text-primary-foreground grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-gradient-to-br">
          <GitBranch size={15} strokeWidth={2.5} />
        </div>
        <span className="text-foreground truncate text-sm font-semibold">{bookName ?? "Evertome"}</span>
      </Link>
    </header>
  );
}

/**
 * チャット欄の入口（#395、ADR 0069）。どのページでも右下に浮かべ、同じ場所から呼べるようにする。
 * 欄を開いているあいだは、欄の「閉じる」と重ならないよう出さない。
 */
function ChatLauncher({ onOpen }: { onOpen: () => void }) {
  const { t } = useTranslation();
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-label={SHELL_LABELS.chat}
      title={t("shell.openChat")}
      className="bg-primary text-primary-foreground ring-primary/40 hover:bg-primary focus-visible:ring-primary fixed right-5 bottom-5 z-30 grid size-12 place-items-center rounded-full shadow-lg ring-1 shadow-black/40 transition-colors focus-visible:ring-2 focus-visible:outline-none"
    >
      <MessageCircle size={22} />
    </button>
  );
}

interface NavLinkProps {
  onNavigate?: () => void;
  link: PageLink;
  active: boolean;
  icon: typeof Gauge;
  label: string;
}

/** 左のメニューの 1 行。たたんでいるときはアイコンだけにし、名前はマウスを載せると出す。 */
/** 全体の案内の「状態」。全部の本のあなたの番の数を添える（#379、ui.md 11 節） */
function StatusNavItem({
  active,
  collapsed,
  onNavigate,
}: {
  active: boolean;
  collapsed: boolean;
  onNavigate?: () => void;
}) {
  const { data } = useStatus();
  return (
    <NavItem
      onNavigate={onNavigate}
      collapsed={collapsed}
      link={statusLink()}
      active={active}
      icon={Activity}
      label={SHELL_LABELS.status}
      badge={data?.your_turn ?? 0}
    />
  );
}

function NavItem({
  link,
  active,
  icon: Icon,
  label,
  collapsed,
  onNavigate,
  badge = 0,
}: NavLinkProps & { collapsed: boolean; badge?: number }) {
  const { t } = useTranslation();
  // 数は「あなたの番」。読み上げでは名前に続けて言う
  const yourTurn = t("shell.yourTurn", { count: badge });
  const spoken = badge > 0 ? `${label}${yourTurn}` : label;
  return (
    <Link
      {...link}
      onClick={onNavigate}
      title={collapsed ? spoken : undefined}
      aria-label={collapsed ? spoken : undefined}
      aria-current={active ? "page" : undefined}
      className={`flex items-center gap-2.5 rounded-lg px-2.5 py-2 transition-colors ${
        active
          ? "bg-primary/10 text-primary ring-primary/20 ring-1"
          : "text-muted-foreground hover:bg-muted hover:text-foreground"
      }`}
    >
      <Icon size={16} className="shrink-0" />
      {!collapsed && label}
      {badge > 0 &&
        (collapsed ? (
          <span aria-hidden="true" className="bg-warning ml-auto size-1.5 rounded-full" />
        ) : (
          <>
            <span className="sr-only">{yourTurn}</span>
            <span aria-hidden="true" className="bg-warning/15 text-warning ml-auto rounded-full px-1.5 text-[11px]">
              {badge}
            </span>
          </>
        ))}
    </Link>
  );
}

/** パンくず（本の一覧より下のページ。名前は左の案内と同じ。docs/design/ui.md 5 節） */
function Breadcrumbs({ crumbs }: { crumbs: ReturnType<typeof breadcrumbsFor> }) {
  const { t } = useTranslation();
  return (
    <nav aria-label={t("shell.breadcrumbs")} className="text-muted-foreground mb-3 text-[12px]">
      <ol className="flex flex-wrap items-center gap-1">
        {crumbs.map((crumb, index) => (
          <li key={`${index}-${crumb.label}`} className="flex min-w-0 items-center gap-1">
            {index > 0 && <ChevronRight size={12} aria-hidden="true" className="text-muted-foreground shrink-0" />}
            {crumb.current || !crumb.link ? (
              <span aria-current={crumb.current ? "page" : undefined} className="text-foreground truncate">
                {crumb.label}
              </span>
            ) : (
              <Link {...crumb.link} className="hover:text-foreground truncate hover:underline">
                {crumb.label}
              </Link>
            )}
          </li>
        ))}
      </ol>
    </nav>
  );
}
