import { useMemo, useState } from "react";
import type { DeploymentTier, HardwarePrecisionOption, ModelRecord } from "../../types";
import { LINEAGE_META, TIER_META, TIER_ORDER, prodOption } from "../../lib/meta";
import { fmtGb, fmtNum, fmtUsd, fmtUsdCompact } from "../../lib/format";
import { Segmented, SectionHeader } from "../ui/Badges";

type Budget = "any" | "1000" | "5000" | "10000" | "25000";

interface HwConfig {
  hardware: string;
  vram: number;
  power: number;
  capex: number;
  hourly: number;
  monthly: number;
}

export function TierMatrix({ models, onOpenModel }: { models: ModelRecord[]; onOpenModel: (id: string) => void }) {
  const [budget, setBudget] = useState<Budget>("any");
  const cap = budget === "any" ? Infinity : Number(budget);

  const tiers = useMemo(() => {
    const configs = new Map<DeploymentTier, Map<string, HwConfig>>();
    const prod = new Map<DeploymentTier, { m: ModelRecord; o: HardwarePrecisionOption }[]>();
    for (const t of TIER_ORDER) {
      configs.set(t, new Map());
      prod.set(t, []);
    }
    for (const m of models) {
      for (const o of m.hardware.options) {
        const map = configs.get(o.deployment_tier)!;
        if (!map.has(o.recommended_hardware)) {
          map.set(o.recommended_hardware, {
            hardware: o.recommended_hardware,
            vram: o.total_cluster_vram_gb,
            power: o.est_power_kw,
            capex: o.est_capex_usd,
            hourly: o.est_hourly_cloud_usd,
            monthly: o.est_monthly_cloud_opex_usd,
          });
        }
      }
      const o = prodOption(m);
      if (o) prod.get(o.deployment_tier)!.push({ m, o });
    }
    return TIER_ORDER.map((t) => {
      const cfgs = [...configs.get(t)!.values()].sort((a, b) => a.capex - b.capex);
      const all = prod.get(t)!;
      const scored = all
        .filter((x) => x.m.composite_intelligence_score !== null)
        .sort((a, b) => (b.m.composite_intelligence_score ?? 0) - (a.m.composite_intelligence_score ?? 0));
      return { tier: t, cfgs, all, scored };
    });
  }, [models]);

  return (
    <section className="card p-5 print-avoid">
      <SectionHeader
        eyebrow="Exhibit 5"
        title="Hardware Deployment Tier Matrix"
        subtitle="Models grouped by the smallest hardware footprint that serves them at recommended production precision, with VRAM headroom, power draw, CapEx and cloud OpEx."
        right={
          <div className="no-print flex items-center gap-2">
            <span className="text-[11.5px] text-muted">Cloud budget</span>
            <Segmented
              value={budget}
              onChange={setBudget}
              size="xs"
              options={[
                { value: "any", label: "Any" },
                { value: "1000", label: "≤ $1K" },
                { value: "5000", label: "≤ $5K" },
                { value: "10000", label: "≤ $10K" },
                { value: "25000", label: "≤ $25K" },
              ]}
            />
          </div>
        }
      />

      <div className="grid gap-4 xl:grid-cols-5 md:grid-cols-2">
        {tiers.map(({ tier, cfgs, all, scored }) => {
          const meta = TIER_META[tier];
          const minMonthly = cfgs.length ? Math.min(...cfgs.map((c) => c.monthly)) : Infinity;
          const over = minMonthly > cap;
          const fitting = scored.filter((x) => x.o.est_monthly_cloud_opex_usd <= cap);
          const best = scored[0]?.m.composite_intelligence_score ?? null;
          const ranges = cfgs.length
            ? {
                vram: [Math.min(...cfgs.map((c) => c.vram)), Math.max(...cfgs.map((c) => c.vram))],
                power: [Math.min(...cfgs.map((c) => c.power)), Math.max(...cfgs.map((c) => c.power))],
                capex: [Math.min(...cfgs.map((c) => c.capex)), Math.max(...cfgs.map((c) => c.capex))],
                hourly: [Math.min(...cfgs.map((c) => c.hourly)), Math.max(...cfgs.map((c) => c.hourly))],
                monthly: [minMonthly, Math.max(...cfgs.map((c) => c.monthly))],
              }
            : null;
          const range = (r: number[] | undefined, f: (n: number) => string) => (!r ? "—" : r[0] === r[1] ? f(r[0]) : `${f(r[0])}–${f(r[1])}`);
          return (
            <article
              key={tier}
              className={`flex flex-col rounded-lg border border-hairline bg-white transition-opacity ${over ? "opacity-45" : ""}`}
            >
              <header className="border-b border-hairline p-3.5">
                <div className="eyebrow tnum">Tier {TIER_ORDER.indexOf(tier) + 1}</div>
                <h3 className="mt-0.5 font-serif text-[16px] font-medium leading-tight text-ink">{meta.label}</h3>
                <p className="mt-1 text-[11.5px] leading-snug text-muted">{meta.blurb}</p>
              </header>
              <dl className="grid grid-cols-2 gap-x-3 gap-y-1.5 border-b border-hairline p-3.5 text-[11.5px]">
                <dt className="text-muted">Cluster VRAM</dt>
                <dd className="tnum text-right text-ink-2">{range(ranges?.vram, (n) => fmtGb(n))}</dd>
                <dt className="text-muted">Power</dt>
                <dd className="tnum text-right text-ink-2">{range(ranges?.power, (n) => `${n} kW`)}</dd>
                <dt className="text-muted">CapEx</dt>
                <dd className="tnum text-right text-ink-2">{range(ranges?.capex, fmtUsdCompact)}</dd>
                <dt className="text-muted">Cloud $/hr</dt>
                <dd className="tnum text-right text-ink-2">{range(ranges?.hourly, (n) => `$${n.toFixed(2)}`)}</dd>
                <dt className="text-muted">Cloud $/mo</dt>
                <dd className="tnum text-right font-semibold text-ink">{range(ranges?.monthly, fmtUsdCompact)}</dd>
              </dl>
              <div className="border-b border-hairline px-3.5 py-2.5">
                <div className="eyebrow mb-1">Configurations</div>
                <ul className="space-y-0.5">
                  {cfgs.slice(0, 4).map((c) => (
                    <li key={c.hardware} className="flex justify-between gap-2 text-[11px]">
                      <span className="truncate text-ink-2" title={c.hardware}>
                        {c.hardware}
                      </span>
                      <span className="tnum shrink-0 text-muted">{fmtUsdCompact(c.monthly)}</span>
                    </li>
                  ))}
                  {cfgs.length === 0 && <li className="text-[11px] italic text-faint">No sized models</li>}
                </ul>
              </div>
              <div className="flex-1 p-3.5">
                <div className="mb-1.5 flex items-baseline justify-between">
                  <span className="eyebrow">Capable models</span>
                  <span className="tnum text-[11px] text-muted">
                    {all.length} total{best !== null ? ` · best ${fmtNum(best)}` : ""}
                  </span>
                </div>
                <ul className="space-y-2">
                  {fitting.slice(0, 6).map(({ m, o }) => {
                    const used = Math.min(100, (o.total_vram_gb / o.total_cluster_vram_gb) * 100);
                    const headroom = o.total_cluster_vram_gb - o.total_vram_gb;
                    return (
                      <li key={m.id}>
                        <button type="button" onClick={() => onOpenModel(m.id)} className="group w-full text-left">
                          <div className="flex items-baseline justify-between gap-2 text-[12px]">
                            <span className="flex min-w-0 items-center gap-1.5">
                              <span className="h-1.5 w-1.5 shrink-0 rounded-full" style={{ background: LINEAGE_META[m.lineage.lineage_type].dot }} />
                              <span className="truncate font-medium text-ink group-hover:text-brand-deep">{m.display_name}</span>
                            </span>
                            <span className="tnum shrink-0 font-semibold text-ink">{fmtNum(m.composite_intelligence_score)}</span>
                          </div>
                          <div className="mt-1 flex items-center gap-2">
                            <div className="h-1 flex-1 overflow-hidden rounded-full bg-slate-100" title={`${used.toFixed(0)}% of cluster VRAM used`}>
                              <div className="h-full rounded-full bg-slate-500" style={{ width: `${used}%` }} />
                            </div>
                            <span className="tnum shrink-0 text-[10px] text-muted" title="VRAM headroom">
                              +{fmtGb(headroom)} · {fmtUsd(o.est_monthly_cloud_opex_usd)}
                            </span>
                          </div>
                        </button>
                      </li>
                    );
                  })}
                  {fitting.length === 0 && (
                    <li className="text-[11.5px] italic text-faint">{scored.length ? "None within budget" : "No benchmarked models in tier"}</li>
                  )}
                </ul>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
