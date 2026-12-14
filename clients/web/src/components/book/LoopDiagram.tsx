import { useTranslation } from "react-i18next";
import { Link } from "@tanstack/react-router";
import {
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  CircleDashed,
  PlayCircle,
  Undo2,
  UserRound,
} from "lucide-react";
import type { LoopStep, OverviewPhase, PhaseState, StepId } from "../../lib/bookOverview";
import type { PageLink } from "../../lib/router";

const STATE_STYLES: Record<PhaseState, string> = {
  done: "border-border",
  now: "border-cyan-400/60 ring-1 ring-cyan-400/30",
  yours: "border-amber-400/60",
  next: "border-border border-dashed",
  later: "border-border border-dashed",
};

const STATE_ICONS: Record<PhaseState, typeof CheckCircle2> = {
  done: CheckCircle2,
  now: PlayCircle,
  yours: UserRound,
  next: CircleDashed,
  later: CircleDashed,
};

const STATE_ICON_STYLES: Record<PhaseState, string> = {
  done: "text-lime-300",
  now: "text-cyan-300 blink",
  yours: "text-amber-300",
  next: "text-muted-foreground",
  later: "text-muted-foreground",
};

/**
 * 本をつくるループの図（#358、docs/design/ui.md 6 節）。エージェントの仕事を主役にし、
 * フェーズを左から順に並べ、実行と修正の中は「書く役 → 確かめる役 → 関門 → 不合格なら戻る」を輪に描く。
 * 図は HTML の並び（番号付きの一覧）で作り、同じ中身を文でも読めるようにする（読み上げとキーボードのため）。
 */
export function LoopDiagram({
  phases,
  step,
  traceLink,
}: {
  phases: OverviewPhase[];
  /** 今動いている役（輪の段）。動いていなければ null */
  step: StepId | null;
  /** 今動いている実行のトレース。役を押すとここへ */
  traceLink?: PageLink;
}) {
  const { t } = useTranslation();
  return (
    <section aria-labelledby="loop-diagram-title" className="glass rounded-2xl p-4">
      <h2 id="loop-diagram-title" className="text-[15px] font-semibold text-slate-100">
        {t("loop.title")}
      </h2>
      <p className="text-muted-foreground mt-0.5 text-[12.5px]">{t("loop.about")}</p>
      <ol aria-label={t("loop.phases")} className="mt-4 grid gap-3 lg:grid-cols-5">
        {phases.map((phase, index) => (
          <PhaseBox
            key={phase.id}
            phase={phase}
            number={index + 1}
            last={index === phases.length - 1}
            step={phase.state === "now" ? step : null}
            traceLink={phase.state === "now" ? traceLink : undefined}
          />
        ))}
      </ol>
    </section>
  );
}

function PhaseBox({
  phase,
  number,
  last,
  step,
  traceLink,
}: {
  phase: OverviewPhase;
  number: number;
  last: boolean;
  step: StepId | null;
  traceLink?: PageLink;
}) {
  const { t } = useTranslation();
  const Icon = STATE_ICONS[phase.state];
  return (
    <li
      data-phase={phase.id}
      data-state={phase.state}
      aria-current={phase.state === "now" ? "step" : undefined}
      className={`relative flex flex-col gap-2 rounded-xl border p-3 ${STATE_STYLES[phase.state]}`}
    >
      {/* 次のフェーズへの矢印（広い画面は右、狭い画面は下） */}
      {!last && (
        <>
          <ChevronRight
            aria-hidden="true"
            size={16}
            className="text-muted-foreground absolute top-1/2 -right-3 hidden -translate-y-1/2 lg:block"
          />
          <ChevronDown
            aria-hidden="true"
            size={16}
            className="text-muted-foreground absolute -bottom-3 left-1/2 -translate-x-1/2 lg:hidden"
          />
        </>
      )}
      <div className="flex items-center gap-2">
        <span className="text-muted-foreground font-mono text-[11px]">{number}</span>
        <span className="flex-1 text-[14px] font-semibold text-slate-100">{phase.title}</span>
        <span className="text-muted-foreground inline-flex items-center gap-1 text-[11px]">
          <Icon aria-hidden="true" size={14} className={STATE_ICON_STYLES[phase.state]} />
          {t(`loop.state.${phase.state}`)}
        </span>
      </div>
      <p className="text-[12.5px] leading-relaxed text-slate-300">{phase.summary}</p>
      {phase.loop && (
        <InnerLoop title={phase.title} steps={phase.loop} back={phase.loopBack} active={step} traceLink={traceLink} />
      )}
      <div className="mt-auto pt-1 text-[12px]">
        {phase.link ? (
          <Link {...phase.link} className="group inline-flex items-center gap-1 text-cyan-300 hover:underline">
            {phase.action}{" "}
            <ArrowRight aria-hidden="true" size={13} className="transition group-hover:translate-x-0.5" />
          </Link>
        ) : (
          <span className="text-muted-foreground">{phase.action}</span>
        )}
      </div>
    </li>
  );
}

/** フェーズの中の輪。段を縦に並べ、右に関門から最初の段へ戻る線を引く（輪に見えるように） */
function InnerLoop({
  title,
  steps,
  back,
  active,
  traceLink,
}: {
  title: string;
  steps: LoopStep[];
  back?: string;
  active: StepId | null;
  traceLink?: PageLink;
}) {
  const { t } = useTranslation();
  return (
    <div className="space-y-1.5">
      <div className="relative pr-6">
        <ol aria-label={t("loop.inner", { title })} className="space-y-1">
          {steps.map((step) => {
            const now = step.id === active;
            const body = (
              <>
                <span className="font-medium">{step.label}</span>
                <span className="text-muted-foreground block text-[11px] leading-snug">{step.about}</span>
              </>
            );
            const tone = now ? "bg-cyan-400/10 text-cyan-100 ring-1 ring-cyan-400/40" : "bg-white/5 text-slate-200";
            return (
              <li
                key={step.id}
                data-step={step.id}
                aria-current={now ? "step" : undefined}
                className={`rounded-lg px-2 py-1 text-[12px] ${tone}`}
              >
                {traceLink ? (
                  <Link {...traceLink} title={t("loop.openTrace")} className="block hover:underline">
                    {body}
                  </Link>
                ) : (
                  body
                )}
              </li>
            );
          })}
        </ol>
        {/* 戻り道：関門（いちばん下）から、輪の頭（いちばん上）へ */}
        <div
          aria-hidden="true"
          className="absolute top-3 right-1 bottom-3 w-3.5 rounded-r-lg border border-l-0 border-dashed border-cyan-400/50"
        />
        <Undo2 aria-hidden="true" size={12} className="absolute top-1.5 right-0 text-cyan-300" />
      </div>
      {back && <p className="text-muted-foreground text-[11px] leading-snug">{back}</p>}
    </div>
  );
}
