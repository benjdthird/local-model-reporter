import type { MarketReport } from "../../types";
import { LICENSE_META, LICENSE_ORDER, LINEAGE_META, LINEAGE_ORDER, STATUS_META } from "../../lib/meta";
import { SectionHeader } from "../ui/Badges";

interface Segment {
  key: string;
  label: string;
  value: number;
  color: string;
  note?: string;
}

function StackedBar({ title, segments, total }: { title: string; segments: Segment[]; total: number }) {
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between">
        <span className="text-[12px] font-semibold text-ink">{title}</span>
        <span className="tnum text-[11px] text-muted">n = {total}</span>
      </div>
      <div className="flex h-3 w-full overflow-hidden rounded-[3px] bg-slate-100" role="img" aria-label={title}>
        {segments.map((s) =>
          s.value > 0 ? (
            <div
              key={s.key}
              style={{ width: `${(s.value / total) * 100}%`, background: s.color }}
              title={`${s.label}: ${s.value}`}
              className="h-full border-r border-white last:border-r-0"
            />
          ) : null,
        )}
      </div>
      <ul className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1">
        {segments.map((s) => (
          <li key={s.key} className="flex items-center justify-between gap-2 text-[11.5px]" title={s.note}>
            <span className="flex min-w-0 items-center gap-1.5 text-ink-2">
              <span className="h-2 w-2 shrink-0 rounded-[2px]" style={{ background: s.color }} />
              <span className="truncate">{s.label}</span>
            </span>
            <span className="tnum shrink-0 text-ink">
              {s.value} <span className="text-muted">· {total ? Math.round((s.value / total) * 100) : 0}%</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function MixPanel({ report }: { report: MarketReport }) {
  const es = report.executive_summary;
  const lin = LINEAGE_ORDER.map<Segment>((l) => ({
    key: l,
    label: LINEAGE_META[l].label,
    value: es.lineage_counts[l] ?? 0,
    color: LINEAGE_META[l].dot,
    note: es.glossary_notes[l],
  }));
  const linTotal = lin.reduce((a, s) => a + s.value, 0);
  const lic = LICENSE_ORDER.map<Segment>((t) => ({
    key: t,
    label: LICENSE_META[t].long,
    value: es.license_tier_counts[t] ?? 0,
    color: LICENSE_META[t].dot,
  }));
  const licTotal = lic.reduce((a, s) => a + s.value, 0);

  const statusCounts = { verified_3rd_party: 0, base_inherited_unverified: 0, unbenchmarked: 0 };
  for (const m of report.models) statusCounts[m.benchmark_status]++;
  const cov = (Object.keys(statusCounts) as (keyof typeof statusCounts)[]).map<Segment>((k) => ({
    key: k,
    label: STATUS_META[k].label,
    value: statusCounts[k],
    color: STATUS_META[k].dot,
    note: STATUS_META[k].long,
  }));

  const countries = Object.entries(es.country_counts).sort((a, b) => b[1] - a[1]);
  const cTotal = countries.reduce((a, [, v]) => a + v, 0);
  const palette = ["#0f172a", "#334155", "#64748b", "#94a3b8", "#cbd5e1", "#e2e8f0"];
  const jur = countries.map<Segment>(([k, v], i) => ({ key: k, label: k, value: v, color: palette[Math.min(i, palette.length - 1)] }));

  return (
    <section className="card flex flex-col p-5 print-avoid">
      <SectionHeader
        eyebrow="Exhibit 2"
        title="Lineage, License & Jurisdiction Mix"
        subtitle={`${es.total_models_tracked} open-weight models tracked · ${es.benchmarked_models_count} independently benchmarked.`}
      />
      <div className="space-y-5">
        <StackedBar title="Lineage" segments={lin} total={linTotal} />
        <StackedBar title="License tier" segments={lic} total={licTotal} />
        <StackedBar title="3rd-party benchmark coverage" segments={cov} total={report.models.length} />
        <StackedBar title="Jurisdiction" segments={jur} total={cTotal} />
      </div>
    </section>
  );
}
