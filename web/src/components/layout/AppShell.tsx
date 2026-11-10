import {
  Activity,
  BarChart3,
  BookOpen,
  Bot,
  FileText,
  Gauge,
  GitBranch,
  LayoutGrid,
  ListTree,
  MessagesSquare,
  PlaySquare,
  Sparkles,
  Table2,
  Waypoints,
  Wrench,
} from "lucide-react";
import type { ReactNode } from "react";
import { type Tab, docsHref, bookHref, runHref } from "../../lib/router";
import { ChatPanel, ChatToggle, useChatOpen } from "./ChatPanel";

const TAB_META: Record<Tab, { label: string; icon: typeof Activity }> = {
  overview: { label: "概要", icon: Waypoints },
  trace: { label: "トレース", icon: ListTree },
  metrics: { label: "メトリクス", icon: BarChart3 },
  roles: { label: "役とスキル", icon: Bot },
  domain: { label: "本の状態", icon: Table2 },
};

export type Section = "books" | "book" | "intake" | "docs" | "runs" | "run" | "outputs" | "finish" | "revise";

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
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col border-r border-white/5 bg-black/20 px-3 py-5 backdrop-blur">
        <a href="#/" className="mb-6 flex items-center gap-2 px-2">
          <div className="grid h-8 w-8 place-items-center rounded-lg bg-gradient-to-br from-cyan-400 to-violet-500 text-slate-950">
            <GitBranch size={17} strokeWidth={2.5} />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-wide text-slate-100">Textbook Creator</div>
            <div className="text-[10px] text-slate-500">本をつくるループ</div>
          </div>
        </a>
        <nav className="flex flex-col gap-1 text-[13px]">
          <NavLink href="#/" active={section === "books"} icon={LayoutGrid} label="本の一覧" />
          {bookId && (
            <>
              <div className="mt-4 mb-1 truncate px-2 text-[11px] font-medium text-slate-400" title={bookName}>
                {bookName ?? bookId}
              </div>
              <NavLink href={bookHref(bookId)} active={section === "book"} icon={Gauge} label="状態と操作" />
              <NavLink
                href={bookHref(bookId, "intake")}
                active={section === "intake"}
                icon={MessagesSquare}
                label="要件定義"
              />
              <NavLink href={docsHref(bookId)} active={section === "docs"} icon={FileText} label="設計書" />
              <NavLink
                href={bookHref(bookId, "runs")}
                active={section === "runs"}
                icon={PlaySquare}
                label="実行の一覧"
              />
              <NavLink
                href={bookHref(bookId, "outputs")}
                active={section === "outputs"}
                icon={BookOpen}
                label="成果物"
              />
              <NavLink href={bookHref(bookId, "finish")} active={section === "finish"} icon={Sparkles} label="仕上げ" />
              <NavLink href={bookHref(bookId, "revise")} active={section === "revise"} icon={Wrench} label="修正" />
            </>
          )}
          {bookId && runId && (
            <>
              <div className="mt-4 mb-1 truncate px-2 font-mono text-[10px] text-slate-500" title={runId}>
                {runId}
              </div>
              {(Object.keys(TAB_META) as Tab[]).map((key) => (
                <NavLink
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
        {runId && (
          <div className="mt-auto flex items-center gap-2 px-2 text-[11px] text-slate-500">
            <span
              className={`h-2 w-2 rounded-full ${connected ? "bg-lime-400 shadow-[0_0_8px_#a3e635]" : "bg-slate-600"}`}
            />
            {connected ? "ライブ接続中" : "接続していない"}
          </div>
        )}
      </aside>
      <main className="min-w-0 flex-1 px-6 py-5">
        {header}
        {children}
      </main>
      {chatOpen ? (
        <ChatPanel bookId={bookId} section={section} onClose={() => setChatOpen(false)} />
      ) : (
        <ChatToggle onOpen={() => setChatOpen(true)} />
      )}
    </div>
  );
}

function NavLink({
  href,
  active,
  icon: Icon,
  label,
}: {
  href: string;
  active: boolean;
  icon: typeof Activity;
  label: string;
}) {
  return (
    <a
      href={href}
      className={`flex items-center gap-2.5 rounded-lg px-2.5 py-2 transition-colors ${
        active
          ? "bg-cyan-400/10 text-cyan-200 ring-1 ring-cyan-400/20"
          : "text-slate-400 hover:bg-white/5 hover:text-slate-200"
      }`}
    >
      <Icon size={16} />
      {label}
    </a>
  );
}
