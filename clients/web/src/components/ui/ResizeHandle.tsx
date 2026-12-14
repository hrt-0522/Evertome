import { useRef } from "react";
import { useTranslation } from "react-i18next";
import { useStoredNumber } from "../../lib/storage";

/** 幅を変えられる欄の決まり。幅はこのブラウザに覚え、次に開いたときも同じ幅にする。 */
export interface PaneWidthRule {
  /** 覚えておく場所の名前 */
  storageKey: string;
  defaultWidth: number;
  minWidth: number;
  maxWidth: number;
  /** 画面の幅に対する上限の割合。狭い画面で本文がつぶれないようにする */
  maxScreenFraction: number;
}

/** 幅を、欄の決まりの下限と上限の間に収める。 */
export function clampPaneWidth(rule: PaneWidthRule, width: number): number {
  const upper = Math.max(rule.minWidth, Math.min(rule.maxWidth, window.innerWidth * rule.maxScreenFraction));
  return Math.min(Math.max(width, rule.minWidth), upper);
}

/** 欄の幅（覚えておいた幅）と、幅を変える関数。 */
export function usePaneWidth(rule: PaneWidthRule) {
  return useStoredNumber(rule.storageKey, rule.defaultWidth);
}

// 動かしている間は、画面の文字が選ばれたり、幅が遅れてついてきたりしないようにする（styles.css）
const RESIZING_CLASS = "pane-resizing";

/** 欄の縁。つかんで左右に動かすと幅が変わる。ダブルクリックで元の幅に戻す。
 *  side は、縁が欄のどちら側にあるか。左の縁なら左へ動かすほど広がる。
 *  inGap は、欄と隣の間にすき間があるとき、縁をすき間の中に置く。 */
export function ResizeHandle({
  rule,
  width,
  onResize,
  side,
  label,
  inGap = false,
  className = "",
}: {
  rule: PaneWidthRule;
  width: number;
  onResize: (width: number) => void;
  side: "left" | "right";
  label: string;
  inGap?: boolean;
  className?: string;
}) {
  const { t } = useTranslation();
  const start = useRef<{ pointerX: number; width: number } | null>(null);
  const direction = side === "left" ? -1 : 1;
  const finish = () => {
    start.current = null;
    document.body.classList.remove(RESIZING_CLASS);
  };
  return (
    <div
      role="separator"
      aria-orientation="vertical"
      aria-label={label}
      title={t("common.resizeHint")}
      onPointerDown={(event) => {
        start.current = { pointerX: event.clientX, width };
        event.currentTarget.setPointerCapture(event.pointerId);
        document.body.classList.add(RESIZING_CLASS);
      }}
      onPointerMove={(event) => {
        if (!start.current) return;
        const moved = (event.clientX - start.current.pointerX) * direction;
        onResize(clampPaneWidth(rule, start.current.width + moved));
      }}
      onPointerUp={(event) => {
        event.currentTarget.releasePointerCapture(event.pointerId);
        finish();
      }}
      onPointerCancel={finish}
      onDoubleClick={() => onResize(rule.defaultWidth)}
      className={`absolute inset-y-0 z-10 w-2 cursor-col-resize touch-none hover:bg-cyan-400/30 active:bg-cyan-400/50 ${
        side === "left" ? (inGap ? "-left-3" : "-left-1") : inGap ? "-right-3" : "-right-1"
      } ${className}`}
    />
  );
}
