export function formatDuration(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return "—";
  const total = Math.round(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const rest = total % 60;
  if (hours > 0) return `${hours}:${String(minutes).padStart(2, "0")}:${String(rest).padStart(2, "0")}`;
  return `${minutes}:${String(rest).padStart(2, "0")}`;
}

export function formatTokens(value: number | undefined): string {
  const amount = value ?? 0;
  if (amount >= 1_000_000) return `${(amount / 1_000_000).toFixed(2)}M`;
  if (amount >= 1_000) return `${(amount / 1_000).toFixed(1)}K`;
  return String(amount);
}

export function formatUsd(value: number | undefined): string {
  return `$${(value ?? 0).toFixed(2)}`;
}

export function formatClock(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleTimeString("ja-JP", { hour12: false });
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("ja-JP", { hour12: false });
}

export function secondsBetween(start: string, end: string | null, now = Date.now()): number {
  const endMs = end ? Date.parse(end) : now;
  return (endMs - Date.parse(start)) / 1000;
}

export function shortId(value: unknown, length = 8): string {
  const text = String(value ?? "");
  return text.length > length ? `${text.slice(0, length)}…` : text;
}
