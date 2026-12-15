const usd0 = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
const usd2 = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const int = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

export const DASH = "—";

export function fmtUsd(n: number | null | undefined): string {
  if (n === null || n === undefined || Number.isNaN(n)) return DASH;
  return usd0.format(n);
}

/** $430K, $1.2M — for dense cells and axis ticks. */
export function fmtUsdCompact(n: number | null | undefined): string {
  if (n === null || n === undefined || Number.isNaN(n)) return DASH;
  const abs = Math.abs(n);
  const sign = n < 0 ? "−" : "";
  if (abs >= 1_000_000) return `${sign}$${trim(abs / 1_000_000, abs >= 10_000_000 ? 0 : 1)}M`;
  if (abs >= 10_000) return `${sign}$${trim(abs / 1000, 0)}K`;
  if (abs >= 1000) return `${sign}$${trim(abs / 1000, 1)}K`;
  return `${sign}$${trim(abs, 0)}`;
}

/** Per-1M-token rate, e.g. $0.54 */
export function fmtRate(n: number | null | undefined): string {
  if (n === null || n === undefined) return DASH;
  return n < 0.1 ? `$${n.toFixed(3)}` : usd2.format(n);
}

function trim(n: number, digits: number): string {
  return n.toFixed(digits).replace(/\.0+$/, "");
}

export function fmtInt(n: number | null | undefined): string {
  if (n === null || n === undefined) return DASH;
  return int.format(n);
}

export function fmtCompact(n: number | null | undefined): string {
  if (n === null || n === undefined) return DASH;
  if (n >= 1_000_000) return `${trim(n / 1_000_000, 1)}M`;
  if (n >= 1000) return `${trim(n / 1000, n >= 100_000 ? 0 : 1)}K`;
  return int.format(n);
}

export function fmtNum(n: number | null | undefined, digits = 1): string {
  if (n === null || n === undefined) return DASH;
  return n.toFixed(digits);
}

/** Token volume expressed in millions → "450M" / "1.2B" / "45B". */
export function fmtTokensM(m: number | null | undefined): string {
  if (m === null || m === undefined || !Number.isFinite(m)) return DASH;
  if (m >= 1000) return `${trim(m / 1000, m >= 10_000 ? 0 : 1)}B`;
  if (m >= 10) return `${Math.round(m)}M`;
  return `${trim(m, 1)}M`;
}

export function fmtParams(total: number | null, active: number | null, isMoe: boolean): string {
  if (total === null) return DASH;
  const t = total >= 100 ? int.format(total) : trim(total, 1);
  if (isMoe && active !== null) return `${t}B (${trim(active, 1)}B act.)`;
  return `${t}B`;
}

export function fmtGb(n: number | null | undefined): string {
  if (n === null || n === undefined) return DASH;
  return `${n >= 100 ? int.format(Math.round(n)) : n.toFixed(1)} GB`;
}

const dateFmt = new Intl.DateTimeFormat("en-GB", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });
const dateTimeFmt = new Intl.DateTimeFormat("en-GB", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
  timeZone: "UTC",
});

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return DASH;
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso);
  return Number.isNaN(d.getTime()) ? iso : dateFmt.format(d);
}

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return DASH;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : `${dateTimeFmt.format(d)} UTC`;
}

export function fmtRelative(iso: string | null | undefined, now = Date.now()): string {
  if (!iso) return DASH;
  const t = new Date(iso).getTime();
  if (Number.isNaN(t)) return DASH;
  const diff = t - now;
  const abs = Math.abs(diff);
  const h = abs / 3_600_000;
  const label = h < 1 ? `${Math.max(1, Math.round(abs / 60_000))}m` : h < 48 ? `${Math.round(h)}h` : `${Math.round(h / 24)}d`;
  return diff >= 0 ? `in ${label}` : `${label} ago`;
}

/** "20261215-024939" → "15 Dec 2026 · 02:49" */
export function fmtReportId(id: string): string {
  const m = /^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})$/.exec(id);
  if (!m) return id;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6]));
  return `${dateFmt.format(d)} · ${m[4]}:${m[5]} UTC`;
}
