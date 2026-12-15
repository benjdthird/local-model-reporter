import type { ReactNode } from "react";
import { ArrowUpRight, CornerDownRight } from "lucide-react";
import type { BenchmarkStatus, GovernanceRisk, LicenseTier, LineageType, ModelRecord } from "../../types";
import {
  LICENSE_META,
  LINEAGE_META,
  RISK_META,
  STATUS_META,
  provenanceFor,
  type Tone,
} from "../../lib/meta";
import { fmtDate } from "../../lib/format";

export function Pill({
  tone,
  children,
  title,
  dot = true,
  className = "",
}: {
  tone: Tone;
  children: ReactNode;
  title?: string;
  dot?: boolean;
  className?: string;
}) {
  return (
    <span
      title={title}
      className={`inline-flex items-center gap-1.5 rounded-full px-2 py-[2px] text-[11px] font-medium leading-4 whitespace-nowrap ${className}`}
      style={{ color: tone.fg, background: tone.bg, boxShadow: `inset 0 0 0 1px ${tone.dot}33` }}
    >
      {dot && <span className="h-1.5 w-1.5 shrink-0 rounded-full" style={{ background: tone.dot }} />}
      {children}
    </span>
  );
}

export function LineageBadge({ type }: { type: LineageType }) {
  const t = LINEAGE_META[type];
  return (
    <Pill tone={t} title={`${t.label} lineage · ${t.risk}`}>
      {t.label}
    </Pill>
  );
}

export function RiskBadge({ risk }: { risk: GovernanceRisk }) {
  const t = RISK_META[risk];
  return (
    <Pill tone={t} dot={false} className="uppercase tracking-wider !text-[10px] font-semibold">
      {t.label}
    </Pill>
  );
}

export function LicenseBadge({ tier, name }: { tier: LicenseTier; name?: string }) {
  const t = LICENSE_META[tier];
  return (
    <Pill tone={t} dot={false} title={name ? `${name} · ${t.long}` : t.long}>
      {t.label}
    </Pill>
  );
}

export function StatusBadge({ status }: { status: BenchmarkStatus }) {
  const t = STATUS_META[status];
  return (
    <Pill tone={t} title={t.long}>
      {t.label}
    </Pill>
  );
}

/** Clickable 3rd-party benchmark provenance chips. Inherited citations render dashed and labelled. */
export function ProvenanceBadges({ model, max }: { model: ModelRecord; max?: number }) {
  const items = provenanceFor(model);
  if (!items.length) {
    return <span className="text-[11px] italic text-faint">No 3rd-party citation</span>;
  }
  const shown = max ? items.slice(0, max) : items;
  return (
    <span className="inline-flex flex-wrap gap-1">
      {shown.map(({ kind, cite }) => {
        const inherited = cite.is_inherited_from_base;
        const title = inherited
          ? `${kind.label} ${kind.format(cite.score)} — INHERITED from base model, not measured on this variant. Source: ${cite.source_name}`
          : `${kind.label} ${kind.format(cite.score)} · ${cite.source_name}${cite.measured_date ? ` · ${fmtDate(cite.measured_date)}` : ""}`;
        return (
          <a
            key={kind.key}
            href={cite.url}
            target="_blank"
            rel="noreferrer"
            onClick={(e) => e.stopPropagation()}
            title={title}
            className={`group inline-flex items-center gap-1 rounded-[4px] border px-1.5 py-[1px] text-[10.5px] leading-4 tnum transition-colors ${
              inherited
                ? "border-dashed border-amber-400 bg-amber-50/60 text-amber-800 hover:bg-amber-50"
                : "border-hairline bg-slate-50 text-ink-2 hover:border-brand hover:text-brand-deep"
            }`}
          >
            {inherited && <CornerDownRight className="h-2.5 w-2.5" aria-label="inherited from base" />}
            <span className="font-medium">{kind.short}</span>
            <span className="text-muted group-hover:text-inherit">{kind.format(cite.score)}</span>
            <ArrowUpRight className="h-2.5 w-2.5 opacity-40 group-hover:opacity-100" />
          </a>
        );
      })}
      {max && items.length > max && <span className="text-[10.5px] text-muted">+{items.length - max}</span>}
    </span>
  );
}

export function SectionHeader({
  eyebrow,
  title,
  subtitle,
  right,
}: {
  eyebrow?: string;
  title: string;
  subtitle?: ReactNode;
  right?: ReactNode;
}) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
      <div className="max-w-3xl">
        {eyebrow && <div className="eyebrow mb-1">{eyebrow}</div>}
        <h2 className="font-serif text-[22px] font-medium leading-tight text-ink">{title}</h2>
        {subtitle && <p className="mt-1 text-[13px] leading-relaxed text-muted">{subtitle}</p>}
      </div>
      {right && <div className="flex flex-wrap items-center gap-2">{right}</div>}
    </div>
  );
}

export function Segmented<T extends string>({
  value,
  options,
  onChange,
  size = "sm",
}: {
  value: T;
  options: { value: T; label: ReactNode }[];
  onChange: (v: T) => void;
  size?: "sm" | "xs";
}) {
  return (
    <div className="inline-flex rounded-md border border-hairline bg-white p-0.5" role="group">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={value === o.value}
          onClick={() => onChange(o.value)}
          className={`rounded-[5px] font-medium transition-colors ${size === "xs" ? "px-2 py-0.5 text-[11px]" : "px-2.5 py-1 text-[12px]"} ${
            value === o.value ? "bg-ink text-white" : "text-ink-2 hover:bg-slate-50"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
