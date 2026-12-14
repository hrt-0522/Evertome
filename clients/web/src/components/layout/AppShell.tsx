import { Link } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import {
  ArrowLeft,
  ArrowUpRight,
  ChevronDown,
  ClipboardCheck,
  UserRound,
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
  House,
  Library,
  ListTree,
  LayoutDashboard,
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
  type Platform,
  PLATFORMS,
  PLATFORM_LABELS,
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
  homeLink,
  platformLink,
  statusLink,
  tracesLink,
} from "../../lib/router";
import { useServer, useStatus } from "../../api/hooks";
import { PLATFORM_ICONS } from "../../pages/PlatformPage";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "../ui/dropdown-menu";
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
 * 本の中の左の案内。見出しは押せない区切りで、基盤ごとに分ける（#511、ADR 0096、docs/design/ui.md 2 節）。
 * 仕上げと修正はループの中の確かめなので Generation。採点（外から点を付ける）だけが Evaluation。
 * Observability は本で絞った全体の画面へ飛ぶので、本の中には写しを作らない（印 ↗）
 */
const BOOK_NAV: { platform?: Platform; items: { section: BookSection; icon: typeof Gauge }[] }[] = [
  {
    platform: "generation",
    items: [
      { section: "intake", icon: MessagesSquare },
      { section: "docs", icon: FileText },
      { section: "chapters", icon: BookText },
      { section: "runs", icon: PlaySquare },
      { section: "finish", icon: Sparkles },
      { section: "revise", icon: Wrench },
      { section: "ledger", icon: BookMarked },
      { section: "links", icon: Link2 },
    ],
  },
  { platform: "evaluation", items: [{ section: "scores", icon: ClipboardCheck }] },
  // Observability の項目は、本で絞った全体のトレースへのリンク（ShellNav が足す）
  { platform: "observability", items: [] },
  {
    platform: "delivery",
    items: [
      { section: "outputs", icon: BookOpen },
      { section: "releases", icon: Rocket },
      { section: "changes", icon: GitCompare },
    ],
  },
  // 本の設定は 1 項目だけなので、見出しを付けず区切り線で分ける
  { items: [{ section: "bookSettings", icon: SlidersHorizontal }] },
];

/** 今いる全体のページが、どの基盤の中か（全体の案内でその基盤を開いて見せる） */
function platformOf(section: Section, platform?: Platform): Platform | undefined {
  if (section === "platform") return platform;
  if (section === "traces" || section === "trace") return "observability";
  if (section === "status") return "generation";
  return undefined;
}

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
  /** 基盤のトップ（section が platform のとき） */
  platform?: Platform;
  header?: ReactNode;
  children: ReactNode;
}

export function AppShell(props: AppShellProps) {
  const { section, bookId, bookName, header, children, platform } = props;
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
    <div className="flex min-h-screen flex-col">
      <TopBar />
      <PhoneBar section={section} bookId={bookId} bookName={bookName} platform={platform} />
      <div className="flex min-h-0 flex-1 flex-col md:flex-row">
        <aside
          style={navCollapsed ? undefined : { width: navWidth }}
          className={`border-border bg-sidebar sticky top-12 hidden h-[calc(100vh-3rem)] shrink-0 flex-col border-r py-4 transition-[width] md:flex ${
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
          {/* 項目が増えて画面の高さを超えたら、案内だけを巻き取る（下のたたむボタンはいつも見える） */}
          <div className="-mx-1 min-h-0 flex-1 overflow-y-auto px-1">
            <ShellNav
              section={section}
              bookId={bookId}
              bookName={bookName}
              platform={platform}
              collapsed={navCollapsed}
            />
          </div>
          <div className="mt-3 flex shrink-0 flex-col gap-3">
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
    </div>
  );
}

/**
 * 上の帯（#511、ADR 0096）。どのページにも出す（広い画面だけ。狭い画面は PhoneBar）。
 * AWS のコンソールの上の帯にならい、道具の名前・基盤の切り替え・サーバーの様子・あなたの番・使い方・ログアウトを置く
 */
function TopBar() {
  const { t } = useTranslation();
  return (
    <header className="border-border bg-sidebar sticky top-0 z-30 hidden h-12 shrink-0 items-center gap-3 border-b px-4 md:flex">
      <Link {...homeLink()} className="flex items-center gap-2" title={SHELL_LABELS.home}>
        <div className="from-primary to-function text-primary-foreground grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-gradient-to-br">
          <GitBranch size={15} strokeWidth={2.5} />
        </div>
        <span className="text-foreground text-sm font-semibold tracking-wide">Evertome</span>
      </Link>
      <PlatformMenu />
      <div className="flex-1" />
      <ServerPill />
      <YourTurnPill />
      <Link
        {...guideLink()}
        aria-label={SHELL_LABELS.guide}
        title={SHELL_LABELS.guide}
        className="text-muted-foreground hover:bg-muted hover:text-foreground grid size-8 place-items-center rounded-lg"
      >
        <CircleHelp size={17} />
      </Link>
      <LogoutButton collapsed={true} />
      <span className="sr-only">{t("shell.tagline")}</span>
    </header>
  );
}

/** 基盤の切り替え（AWS の「サービス」の選択と同じ役目） */
function PlatformMenu() {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={<Button variant="outline" size="sm" className="gap-1.5" />}>
        <LayoutGrid size={14} />
        {SHELL_LABELS.platforms}
        <ChevronDown size={14} />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="w-52">
        {PLATFORMS.map((platform) => {
          const Icon = PLATFORM_ICONS[platform];
          return (
            <DropdownMenuItem key={platform} render={<Link {...platformLink(platform)} />}>
              <Icon size={15} />
              {PLATFORM_LABELS[platform]}
            </DropdownMenuItem>
          );
        })}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** サーバーの様子。古いコードで動いている・ワーカーが止まっているときは、待ちの色で知らせる（中身は ServerNotice） */
function ServerPill() {
  const { t } = useTranslation();
  const { data: health } = useServer();
  if (!health) return null;
  const healthy = !health.code_outdated && health.worker_running;
  return (
    <span
      className={`flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[12px] ${
        healthy ? "border-border text-muted-foreground" : "border-warning/40 text-warning"
      }`}
    >
      <span aria-hidden="true" className={`size-1.5 rounded-full ${healthy ? "bg-success" : "bg-warning"}`} />
      {healthy ? t("shell.serverOk") : t("shell.serverCheck")}
    </span>
  );
}

/** 全部の本のあなたの番。押すと、あなたの番で絞った状態へ */
function YourTurnPill() {
  const { t } = useTranslation();
  const { data } = useStatus();
  const count = data?.your_turn ?? 0;
  if (count === 0) return null;
  return (
    <Link
      {...statusLink({ wait: "person" })}
      className="border-warning/40 bg-warning/10 text-warning flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[12px] font-medium"
    >
      <UserRound size={13} />
      {t("shell.yourTurnPill", { count })}
    </Link>
  );
}

/** 左の案内の中身。広い画面の左の欄と、狭い画面の引き出しで同じものを使う（#370） */
function ShellNav({
  section,
  bookId,
  bookName,
  platform,
  collapsed,
  onNavigate,
}: {
  section: Section;
  bookId?: string;
  bookName?: string;
  platform?: Platform;
  collapsed: boolean;
  /** 案内を選んだとき（引き出しを閉じる） */
  onNavigate?: () => void;
}) {
  const { t } = useTranslation();
  const divider = <div className={`border-border border-t ${collapsed ? "mx-2 my-2" : "mx-2.5 mt-3 mb-1"}`} />;
  const heading = (label: string) =>
    collapsed ? divider : <div className="text-muted-foreground mt-3 mb-0.5 px-2.5 text-[11px]">{label}</div>;
  const openPlatform = platformOf(section, platform);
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
            <div key={group.platform ?? group.items[0].section} className="flex flex-col gap-1">
              {group.platform ? heading(PLATFORM_LABELS[group.platform]) : divider}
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
              {group.platform === "observability" && (
                <NavItem
                  onNavigate={onNavigate}
                  collapsed={collapsed}
                  link={tracesLink({ book: bookId })}
                  active={false}
                  icon={ListTree}
                  label={SHELL_LABELS.traces}
                  outside
                />
              )}
            </div>
          ))}
        </>
      ) : (
        <>
          <NavItem
            onNavigate={onNavigate}
            collapsed={collapsed}
            link={homeLink()}
            active={section === "home"}
            icon={House}
            label={SHELL_LABELS.home}
          />
          <NavItem
            onNavigate={onNavigate}
            collapsed={collapsed}
            link={booksLink()}
            active={section === "books"}
            icon={Library}
            label={SHELL_LABELS.books}
          />
          {heading(SHELL_LABELS.platforms)}
          {PLATFORMS.map((item) => (
            <div key={item} className="flex flex-col gap-1">
              <NavItem
                onNavigate={onNavigate}
                collapsed={collapsed}
                link={platformLink(item)}
                active={section === "platform" && platform === item}
                icon={PLATFORM_ICONS[item]}
                label={PLATFORM_LABELS[item]}
              />
              {/* 開いている基盤の中のページ（AWS の各サービスの左の案内と同じ考え）。Status は生成の中（#515） */}
              {!collapsed && openPlatform === "generation" && item === "generation" && (
                <div className="border-border ml-4 flex flex-col gap-1 border-l pl-2">
                  <StatusNavItem onNavigate={onNavigate} collapsed={collapsed} active={section === "status"} />
                </div>
              )}
              {!collapsed && openPlatform === "observability" && item === "observability" && (
                <div className="border-border ml-4 flex flex-col gap-1 border-l pl-2">
                  <NavItem
                    onNavigate={onNavigate}
                    collapsed={collapsed}
                    link={tracesLink()}
                    active={section === "traces" || section === "trace"}
                    icon={ListTree}
                    label={SHELL_LABELS.traces}
                  />
                </div>
              )}
            </div>
          ))}
          {divider}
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
      {divider}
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
function PhoneBar({
  section,
  bookId,
  bookName,
  platform,
}: {
  section: Section;
  bookId?: string;
  bookName?: string;
  platform?: Platform;
}) {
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
            platform={platform}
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
      icon={LayoutDashboard}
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
  outside = false,
}: NavLinkProps & { collapsed: boolean; badge?: number; outside?: boolean }) {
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
      {/* 本の外の全体の画面へ（本で絞って）飛ぶ印 */}
      {outside && !collapsed && (
        <ArrowUpRight size={12} aria-hidden="true" className="text-muted-foreground ml-auto shrink-0" />
      )}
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
