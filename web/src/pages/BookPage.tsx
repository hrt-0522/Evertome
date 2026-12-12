import {
  ArrowRight,
  CheckCircle2,
  CircleDashed,
  FileText,
  MessagesSquare,
  PenLine,
  Sparkles,
  Wrench,
} from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { IntakeState, BookSummary } from "../api/types";
import { AssetTasks } from "../components/book/AssetTasks";
import { ControlBar } from "../components/book/ControlBar";
import { statusLabel } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { ENGLISH_NAME_PATTERN, ENGLISH_NAME_RULE } from "../lib/bookId";
import { formatDateTime } from "../lib/format";
import { Link, useNavigate } from "@tanstack/react-router";
import { type PageLink, documentsLink, finishLink, intakeLink, revisionsLink, runLink, runsLink } from "../lib/router";

/** 本のトップ：5 つのフェーズ（要件定義 → 計画 → 実行 → 仕上げ → 修正）と、Start・Stop。 */
export function BookPage({ summary, reload }: { summary: BookSummary; reload: () => void }) {
  const { book, status, writing, revisions } = summary;
  const [intake, setIntake] = useState<IntakeState | null>(null);

  useEffect(() => {
    api
      .intake(book.id)
      .then(setIntake)
      .catch(() => setIntake(null));
  }, [book.id]);

  const committed = (intake?.versions.length ?? 0) > 0;
  const latest = status?.latest_run;
  // 見ているグラフ（最後に Start したもの）の実行だけが latest に入る
  const planRun = status?.graph === "plan" ? latest : null;
  const writeRun = status?.graph === "write" ? latest : null;
  const planned = status?.next_graph !== "plan" && !!status?.design_version;
  const writtenAll = !!writing && writing.chapters.length > 0 && writing.counts.todo === 0;
  // 仕上げのグラフが終わったら修正のフェーズ（awaiting_human は前の作りの名残。仕上げ済みとして扱う）
  const finishStatus = summary.finish?.status;
  const finished = finishStatus === "completed" || finishStatus === "awaiting_human";

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <BookTitle bookId={book.id} name={book.name} root={book.root} etag={summary.etag} onChange={reload} />
      {!ENGLISH_NAME_PATTERN.test(book.id) && (
        <BookIdMigration bookId={book.id} suggestion={book.publish_slug} etag={summary.etag} />
      )}
      <ControlBar summary={summary} onChange={reload} />
      <VerifyCodeToggle
        bookId={book.id}
        enabled={!!summary.settings?.verify_code}
        domains={summary.settings?.verify_domains ?? []}
        etag={summary.settings.etag}
        onChange={reload}
      />
      <AssetTasks assets={summary.assets ?? []} />
      <div className="grid gap-4 md:grid-cols-2">
        <PhaseCard
          step="1"
          title="要件定義"
          done={committed}
          icon={MessagesSquare}
          link={intakeLink(book.id)}
          action={committed ? "要件書を見る・変える" : "要件定義を始める"}
        >
          {committed
            ? `要件書のバージョン ${intake?.versions.at(-1)?.number}（${formatDateTime(intake?.versions.at(-1)?.committed_at)}）`
            : "エージェントと対話して要件書を作ります。「作る」で計画が始まります。"}
        </PhaseCard>
        <PhaseCard
          step="2"
          title="計画"
          done={planned}
          icon={FileText}
          link={planned ? documentsLink(book.id) : planRun ? runLink(book.id, planRun.run_id) : runsLink(book.id)}
          action={planned ? "設計書を見る" : planRun ? "動いている様子を見る" : "実行の一覧"}
        >
          {planRun && !planned
            ? latestText(planRun)
            : planned
              ? `設計書 ${status?.design_version ?? ""} が確定しています。` +
                (writing ? "" : "続けて実行が始まります。")
              : !committed
                ? "要件書を作ると始まります。"
                : "まだ始まっていません。Start で始めます。"}
        </PhaseCard>
        <PhaseCard
          step="3"
          title="実行"
          // 取り込んだ本のように実行の記録がなくても、全章を書き終えていれば済み
          done={
            !!writing &&
            writing.chapters.length > 0 &&
            writing.counts.todo === 0 &&
            (!writeRun || writeRun.status === "completed")
          }
          icon={PenLine}
          link={writeRun ? runLink(book.id, writeRun.run_id) : planned ? runsLink(book.id) : undefined}
          action={
            writeRun
              ? "動いている様子を見る"
              : writtenAll
                ? "実行の一覧を見る"
                : planned
                  ? "計画のあとに続けて始まります"
                  : "計画のあとに始めます"
          }
        >
          {writing ? writingText(writing) : "章ごとに執筆し、内容の検査と出典の検査に合格するまで直します。"}
          {writeRun && <div className="mt-1 text-slate-500">{latestText(writeRun)}</div>}
        </PhaseCard>
        <PhaseCard
          step="4"
          title="仕上げ"
          done={finished}
          icon={Sparkles}
          link={writtenAll ? finishLink(book.id) : undefined}
          action={finished ? "報告を見る" : writtenAll ? "実行のあとに続けて始まります" : "実行のあとに始めます"}
        >
          {finished
            ? "仕上げました。ここからは修正のフェーズです。"
            : "本を部ごとに通して読み、表記・用語・言い回し・図をそろえます。章をまたぐ食い違いは直さず、修正項目にします。"}
        </PhaseCard>
        <PhaseCard
          step="5"
          title="修正"
          done={false}
          icon={Wrench}
          link={writing ? revisionsLink(book.id) : undefined}
          action={writing ? "修正項目を見る・足す" : "実行のあとに使えます"}
        >
          {revisions
            ? revisionText(revisions)
            : "あなたの指摘・読者のフィードバック・機械の検査を修正項目にして、直し続けます。"}
        </PhaseCard>
      </div>
      {latest?.error && (
        <Card title="いちばん新しい実行のエラー">
          <pre className="font-mono text-[12px] whitespace-pre-wrap text-rose-200">{latest.error}</pre>
        </Card>
      )}
    </div>
  );
}

function writingText(writing: NonNullable<BookSummary["writing"]>): string {
  const { counts, chapters } = writing;
  const parts = [`${chapters.length} 章のうち、合格 ${counts.passed}・これから ${counts.todo}`];
  if (writing.waiting) parts.push(`（うち素材待ち ${writing.waiting}）`);
  if (counts.needs_human) parts.push(`・要確認 ${counts.needs_human}`);
  return parts.join("") + "。";
}

function revisionText(revisions: NonNullable<BookSummary["revisions"]>): string {
  const { counts } = revisions;
  const parts = [`あなたの判断待ち ${revisions.yours ?? 0}`];
  if (revisions.unjudged) parts.push(`・振り分け待ち ${revisions.unjudged}`);
  parts.push(`・直す待ち ${counts.accepted + counts.fixing}・直した ${counts.fixed}`);
  return parts.join("") + "。";
}

type LatestRun = NonNullable<NonNullable<BookSummary["status"]>["latest_run"]>;

function latestText(latest: LatestRun): string {
  const graph = latest.graph_label || latest.graph;
  const parts = [`${graph}：${statusLabel(latest.status)}`];
  if (latest.outcome_label) parts.push(`（${latest.outcome_label}）`);
  if (latest.wait_until) parts.push(`（${formatDateTime(latest.wait_until)} まで待ち）`);
  return parts.join("");
}

function PhaseCard(props: {
  step: string;
  title: string;
  done: boolean;
  icon: typeof MessagesSquare;
  link?: PageLink; // ない＝まだ作っていないフェーズ
  action: string;
  children: React.ReactNode;
}) {
  const { step, title, done, icon: Icon, link, action, children } = props;
  if (!link) {
    return (
      <div className="glass flex flex-col gap-3 rounded-2xl p-4 opacity-60">
        <div className="flex items-center gap-3">
          <div className="grid h-9 w-9 place-items-center rounded-xl bg-white/5 text-slate-500">
            <Icon size={18} />
          </div>
          <div className="flex-1">
            <div className="text-[11px] text-slate-500">フェーズ {step}</div>
            <div className="text-[15px] font-semibold text-slate-300">{title}</div>
          </div>
          <CircleDashed size={18} className="text-slate-600" />
        </div>
        <div className="text-[13px] leading-relaxed text-slate-500">{children}</div>
        <div className="text-[12px] text-slate-500">{action}</div>
      </div>
    );
  }
  return (
    <Link
      {...link}
      className="glass group flex flex-col gap-3 rounded-2xl p-4 transition hover:ring-1 hover:ring-cyan-400/30"
    >
      <div className="flex items-center gap-3">
        <div className="grid h-9 w-9 place-items-center rounded-xl bg-cyan-400/10 text-cyan-300">
          <Icon size={18} />
        </div>
        <div className="flex-1">
          <div className="text-[11px] text-slate-500">フェーズ {step}</div>
          <div className="text-[15px] font-semibold text-slate-100">{title}</div>
        </div>
        {done ? (
          <CheckCircle2 size={18} className="text-lime-300" />
        ) : (
          <CircleDashed size={18} className="text-slate-500" />
        )}
      </div>
      <div className="text-[13px] leading-relaxed text-slate-400">{children}</div>
      <div className="flex items-center gap-1 text-[12px] text-cyan-300">
        {action} <ArrowRight size={13} className="transition group-hover:translate-x-0.5" />
      </div>
    </Link>
  );
}

/** 本の名前と、名前を変える欄（#72）。変わるのは画面に出す名前だけで、ID（フォルダ名）と URL は変えない。 */
function BookTitle(props: { bookId: string; name: string; root: string; etag: string; onChange: () => void }) {
  const { bookId, name, root, etag, onChange } = props;
  const [draft, setDraft] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async () => {
    if (draft === null) return;
    setBusy(true);
    setError(null);
    try {
      await api.renameBook(bookId, draft, etag);
      setDraft(null);
      onChange();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      {draft === null ? (
        <div className="flex items-center gap-3">
          <h1 className="text-xl font-semibold text-slate-100">{name}</h1>
          <button
            type="button"
            className="rounded border border-slate-700 px-2 py-0.5 text-[12px] text-slate-300 hover:bg-slate-800"
            onClick={() => setDraft(name)}
          >
            名前を変える
          </button>
        </div>
      ) : (
        <form
          className="flex items-center gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            void save();
          }}
        >
          <input
            aria-label="本の名前"
            className="min-w-0 flex-1 rounded border border-slate-600 bg-slate-900 px-2 py-1 text-[15px] text-slate-100"
            value={draft}
            disabled={busy}
            autoFocus
            onChange={(event) => setDraft(event.target.value)}
          />
          <button
            type="submit"
            disabled={busy || !draft.trim()}
            className="rounded bg-cyan-600 px-3 py-1 text-[13px] text-white disabled:opacity-50"
          >
            保存
          </button>
          <button
            type="button"
            disabled={busy}
            className="rounded border border-slate-700 px-3 py-1 text-[13px] text-slate-300"
            onClick={() => {
              setDraft(null);
              setError(null);
            }}
          >
            やめる
          </button>
        </form>
      )}
      {error && <p className="mt-1 text-[12px] text-rose-400">{error}</p>}
      <p className="font-mono text-[11px] text-slate-500">{root}</p>
    </div>
  );
}

/**
 * 題から作ったフォルダ名（#207 より前の本。例：LLM_入門）を、英語の名前に移す欄。
 * フォルダ名が英語の名前の決まりに合わない本にだけ出す。本ごとの git・控えのリポジトリ・公開用の名前は
 * そのままで、前の ID の URL でも開ける。移したら新しい URL に移る。
 */
function BookIdMigration({ bookId, suggestion, etag }: { bookId: string; suggestion: string; etag: string }) {
  const navigate = useNavigate();
  const [draft, setDraft] = useState(suggestion);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const text = draft.trim();
  const valid = ENGLISH_NAME_PATTERN.test(text);

  const move = async () => {
    setBusy(true);
    setError(null);
    try {
      const moved = await api.changeBookId(bookId, text, etag);
      void navigate({ to: "/books/$bookId", params: { bookId: moved.id } });
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card bodyClassName="px-4 py-3">
      <p className="text-[13px] text-slate-200">フォルダ名（books/{bookId}/）が英語の名前になっていません。</p>
      <p className="mt-1 text-[12px] text-slate-400">
        英語の名前に移すと、フォルダ名と画面の URL が変わります。題・本ごとの git・控えのリポジトリ・公開した URL
        は変わりません。前の URL でも開けます。ループが止まっているときだけ移せます。
      </p>
      <form
        className="mt-2 flex items-center gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          if (valid && !busy) void move();
        }}
      >
        <input
          aria-label="移す先の英語の名前"
          value={draft}
          disabled={busy}
          placeholder="例：llm-intro"
          onChange={(event) => setDraft(event.target.value)}
          className="min-w-0 flex-1 rounded border border-slate-600 bg-slate-900 px-2 py-1 font-mono text-[13px] text-slate-100"
        />
        <button
          type="submit"
          disabled={busy || !valid}
          className="rounded bg-cyan-600 px-3 py-1 text-[13px] text-white disabled:opacity-50"
        >
          {busy ? "移しています…" : "英語の名前に移す"}
        </button>
      </form>
      {text && !valid && <p className="mt-1 text-[12px] text-amber-300">{ENGLISH_NAME_RULE}</p>}
      {error && <p className="mt-1 text-[12px] text-rose-400">{error}</p>}
    </Card>
  );
}

/** 章のコードを、検証役がサンドボックスで動かして確かめるか（book.json の verify_code。#68）。 */
function VerifyCodeToggle({
  bookId,
  enabled,
  domains,
  etag,
  onChange,
}: {
  bookId: string;
  enabled: boolean;
  domains: string[];
  etag: string; // 本の設定を読んだときの印（ほかで直されていたら断られる。#144）
  onChange: () => void;
}) {
  const [busy, setBusy] = useState(false);
  // 押した値（読み直しが届くまで前の値に戻ってちらつかないよう、押したあとはこちらを出す）
  const [pending, setPending] = useState<boolean | null>(null);
  const checked = pending ?? enabled;
  return (
    <Card bodyClassName="px-4 py-3">
      <label className="flex cursor-pointer items-start gap-3 text-[13px] text-slate-200">
        <input
          type="checkbox"
          data-verify-code
          className="mt-0.5 accent-cyan-400"
          checked={checked}
          disabled={busy}
          onChange={async (event) => {
            const next = event.target.checked;
            setBusy(true);
            setPending(next);
            try {
              await api.updateSettings(bookId, { verify_code: next }, etag);
              onChange(); // 読み直しが届くまで、押した値（pending）を出し続ける
            } catch {
              setPending(null);
            } finally {
              setBusy(false);
            }
          }}
        />
        <span>
          章のコードをサンドボックスで動かして確かめる
          <span className="mt-0.5 block text-[12px] text-slate-500">
            コードの検証役が、章のコード例を実際に動かし、終了コードが 0 でなければ関門で落とします。外の API
            やクラウドにはつながず、作り物に差し替えます（API キーは使いません）。出力は verify/
            に残り、執筆の役がそこから出力例・表・図の値を書き写します。次の章の周から効きます。
          </span>
        </span>
      </label>
      {checked && <VerifyDomains bookId={bookId} domains={domains} etag={etag} onChange={onChange} />}
    </Card>
  );
}

/** 検証役が取りに行ってよいデータの置き場（学習データの配布元など。#91）。 */
function VerifyDomains({
  bookId,
  domains,
  etag,
  onChange,
}: {
  bookId: string;
  domains: string[];
  etag: string;
  onChange: () => void;
}) {
  const saved = domains.join("\n");
  const [draft, setDraft] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const text = draft ?? saved;
  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.updateSettings(bookId, { verify_domains: text.split(/[\s,、]+/).filter(Boolean) }, etag);
      setDraft(null);
      onChange();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="mt-3 space-y-1 pl-7 text-[12px] text-slate-400">
      <label className="block" htmlFor={`verify-domains-${bookId}`}>
        取りに行ってよいデータの置き場（1 行に 1
        つ。例：www.aozora.gr.jp）。パッケージの置き場（PyPI・npm）はいつも許します。
      </label>
      <textarea
        id={`verify-domains-${bookId}`}
        data-verify-domains
        rows={Math.max(2, text.split("\n").length)}
        className="w-full rounded border border-slate-600 bg-slate-900 px-2 py-1 font-mono text-[12px] text-slate-100"
        value={text}
        disabled={busy}
        onChange={(event) => setDraft(event.target.value)}
      />
      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={busy || draft === null || draft === saved}
          className="rounded bg-cyan-600 px-3 py-1 text-[12px] text-white disabled:opacity-50"
          onClick={() => void save()}
        >
          保存
        </button>
        {error && <span className="text-rose-400">{error}</span>}
      </div>
    </div>
  );
}
