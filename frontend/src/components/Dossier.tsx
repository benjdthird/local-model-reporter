import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { AlertOctagon, ArrowUpRight, CornerDownRight, ShieldCheck, X } from "lucide-react";
import type { HardwarePrecisionOption, ModelRecord } from "../types";
import { ABLITERATED_CLARIFICATION, EXTERNAL_LINK_LABELS, RISK_META, TIER_META, countryLabel } from "../lib/meta";
import { DASH, fmtCompact, fmtDate, fmtGb, fmtInt, fmtNum, fmtParams, fmtRate, fmtTokensM, fmtUsd, fmtUsdCompact } from "../lib/format";
import { costProfile, costsAt, sliderToVolume, volumeToSlider } from "../lib/tco";
import { LicenseBadge, LineageBadge, Pill, RiskBadge, StatusBadge } from "./ui/Badges";
import { SERIES } from "./tco/TokenSimulator";

const STANDARD_LINKS = ["huggingface", "openrouter", "epoch_ai", "lmarena", "livebench"] as const;
const SOURCE_HOME: Record<string, string> = {
  epoch_ai: "https://epoch.ai/benchmarks",
  lmarena: "https://huggingface.co/spaces/lmarena-ai/arena-leaderboard",
  livebench: "https://livebench.ai",
};

function Section({ title, children, aside }: { title: string; children: ReactNode; aside?: ReactNode }) {
  return (
    <section className="border-t border-hairline px-6 py-5">
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h3 className="font-serif text-[17px] font-medium text-ink">{title}</h3>
        {aside}
      </div>
      {children}
    </section>
  );
}

function Stat({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) {
  return (
    <div className="min-w-0">
      <div className="eyebrow">{label}</div>
      <div className="tnum mt-0.5 font-serif text-[22px] font-medium leading-tight text-ink">{value}</div>
      {sub && <div className="truncate text-[11px] text-muted">{sub}</div>}
    </div>
  );
}

const HW_ROWS: { label: string; get: (o: HardwarePrecisionOption) => ReactNode; strong?: boolean }[] = [
  { label: "Weights VRAM", get: (o) => fmtGb(o.weights_vram_gb) },
  { label: "KV cache", get: (o) => fmtGb(o.kv_cache_vram_gb) },
  { label: "Runtime overhead", get: (o) => fmtGb(o.overhead_vram_gb) },
  { label: "Total VRAM", get: (o) => fmtGb(o.total_vram_gb), strong: true },
  { label: "Recommended hardware", get: (o) => o.recommended_hardware },
  { label: "Cluster VRAM / headroom", get: (o) => `${fmtGb(o.total_cluster_vram_gb)} · +${fmtGb(o.total_cluster_vram_gb - o.total_vram_gb)}` },
  { label: "Deployment tier", get: (o) => TIER_META[o.deployment_tier].label },
  { label: "CapEx", get: (o) => fmtUsd(o.est_capex_usd), strong: true },
  { label: "Cloud $/hr", get: (o) => `$${o.est_hourly_cloud_usd.toFixed(2)}` },
  { label: "Cloud $/mo", get: (o) => fmtUsd(o.est_monthly_cloud_opex_usd), strong: true },
  { label: "Est. tok/s", get: (o) => fmtInt(o.est_tokens_per_sec) },
  { label: "Power", get: (o) => `${o.est_power_kw} kW` },
];

export function Dossier({ model, onClose }: { model: ModelRecord; onClose: () => void }) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const [pos, setPos] = useState(volumeToSlider(500));
  const volume = sliderToVolume(pos);

  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = prev;
    };
  }, [onClose]);

  const lin = model.lineage;
  const isAbliterated = lin.lineage_type === "abliterated";
  const risk = RISK_META[lin.governance_risk];
  const tco = model.tco;
  const profile = useMemo(() => costProfile(model, tco.closed_frontier_blended_per_1m_usd), [model, tco.closed_frontier_blended_per_1m_usd]);
  const now = costsAt(profile, volume);
  const extraLinks = Object.entries(model.external_links).filter(([k]) => !(STANDARD_LINKS as readonly string[]).includes(k));
  const inherited = model.benchmarks.some((b) => b.is_inherited_from_base);

  return (
    <div className="no-print fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label={`${model.display_name} executive dossier`}>
      <button type="button" aria-label="Close dossier" className="absolute inset-0 bg-slate-900/30 backdrop-blur-[1px]" onClick={onClose} tabIndex={-1} />
      <aside className="drawer-in relative flex h-full w-full max-w-[880px] flex-col overflow-hidden bg-paper shadow-2xl">
        {/* Header */}
        <header className="border-b border-hairline bg-white px-6 pb-4 pt-5">
          <div className="flex items-start justify-between gap-4">
            <div className="min-w-0">
              <div className="eyebrow">Model Executive Dossier</div>
              <h2 className="mt-1 font-serif text-[28px] font-medium leading-tight tracking-[-0.01em] text-ink">{model.display_name}</h2>
              <div className="mt-1 flex flex-wrap gap-x-3 text-[12.5px] text-muted">
                <span className="font-medium text-ink-2">{model.organization}</span>
                <span>{countryLabel(model.country)}</span>
                <span className="tnum">Released {fmtDate(model.release_date)}</span>
                <span className="font-mono text-[11px]">{model.huggingface_id ?? model.id}</span>
              </div>
            </div>
            <button
              ref={closeRef}
              type="button"
              onClick={onClose}
              className="rounded-md p-1.5 text-muted hover:bg-slate-100 hover:text-ink focus:outline-none focus:ring-2 focus:ring-brand/30"
              aria-label="Close"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            <LineageBadge type={lin.lineage_type} />
            <RiskBadge risk={lin.governance_risk} />
            <LicenseBadge tier={model.license_tier} name={model.license_name} />
            <span className="text-[11.5px] text-ink-2">{model.license_name}</span>
            {model.commercial_use_allowed === false && <Pill tone={RISK_META.critical}>No commercial use</Pill>}
            <StatusBadge status={model.benchmark_status} />
          </div>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {STANDARD_LINKS.map((k) => {
              const href = model.external_links[k];
              return href ? (
                <a
                  key={k}
                  href={href}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-md border border-hairline bg-white px-2 py-1 text-[11.5px] font-medium text-ink-2 hover:border-brand hover:text-brand-deep"
                >
                  {EXTERNAL_LINK_LABELS[k]} <ArrowUpRight className="h-3 w-3" />
                </a>
              ) : (
                <span
                  key={k}
                  className="inline-flex items-center gap-1 rounded-md border border-dashed border-hairline px-2 py-1 text-[11.5px] text-faint"
                  title={`No ${EXTERNAL_LINK_LABELS[k]} listing for this model`}
                >
                  {EXTERNAL_LINK_LABELS[k]}
                </span>
              );
            })}
            {extraLinks.map(([k, href]) => (
              <a
                key={k}
                href={href}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 rounded-md border border-hairline bg-white px-2 py-1 text-[11.5px] font-medium text-ink-2 hover:border-brand hover:text-brand-deep"
              >
                {EXTERNAL_LINK_LABELS[k] ?? k} <ArrowUpRight className="h-3 w-3" />
              </a>
            ))}
          </div>
        </header>

        <div className="flex-1 overflow-y-auto">
          <div className="grid grid-cols-2 gap-4 bg-white px-6 py-4 sm:grid-cols-5">
            <Stat
              label="Composite"
              value={model.composite_intelligence_score !== null ? fmtNum(model.composite_intelligence_score) : <span className="text-faint">n/s</span>}
              sub={model.frontier_parity_pct !== null ? `${fmtNum(model.frontier_parity_pct)}% parity` : "not directly scored"}
            />
            <Stat label="Epoch ECI" value={fmtNum(model.epoch_eci)} />
            <Stat label="LMArena Elo" value={fmtNum(model.lmarena_elo, 0)} />
            <Stat label="Params" value={model.hardware.total_params_b !== null ? `${fmtInt(model.hardware.total_params_b)}B` : DASH} sub={model.hardware.is_moe ? `MoE · ${fmtNum(model.hardware.active_params_b)}B active` : "Dense"} />
            <Stat label="Downloads 30d" value={fmtCompact(model.downloads_30d)} sub={model.likes !== null ? `${fmtCompact(model.likes)} likes` : undefined} />
          </div>
          {model.summary && <p className="border-t border-hairline bg-white px-6 py-3 text-[13px] leading-relaxed text-ink-2">{model.summary}</p>}

          {/* Lineage & governance */}
          <Section title="Lineage & Governance Evidence">
            <div
              className="mb-4 flex gap-3 rounded-lg p-3.5"
              style={{ background: risk.bg, boxShadow: `inset 0 0 0 1px ${risk.dot}55` }}
            >
              {lin.governance_risk === "low" ? (
                <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0" style={{ color: risk.dot }} />
              ) : (
                <AlertOctagon className="mt-0.5 h-5 w-5 shrink-0" style={{ color: risk.dot }} />
              )}
              <div className="text-[12.5px] leading-relaxed" style={{ color: risk.fg }}>
                <div className="font-semibold uppercase tracking-wider text-[11px]">Governance alert · {risk.label} risk</div>
                <p className="mt-0.5">{lin.cfo_governance_note}</p>
                {isAbliterated && <p className="mt-1.5 font-semibold">{ABLITERATED_CLARIFICATION}</p>}
              </div>
            </div>
            <dl className="grid gap-x-6 gap-y-3 text-[12.5px] sm:grid-cols-[160px_1fr]">
              <dt className="text-muted">Base model</dt>
              <dd className="font-mono text-[12px] text-ink">{lin.base_model ?? <span className="font-sans text-muted">None — first-party weights</span>}</dd>
              <dt className="text-muted">Secondary tags</dt>
              <dd className="flex flex-wrap gap-1">
                {lin.secondary_tags.length ? (
                  lin.secondary_tags.map((t) => (
                    <span key={t} className="rounded-[4px] border border-hairline bg-white px-1.5 py-[1px] font-mono text-[11px] text-ink-2">
                      {t}
                    </span>
                  ))
                ) : (
                  <span className="text-muted">—</span>
                )}
              </dd>
              <dt className="text-muted">Classification evidence</dt>
              <dd>
                <ul className="list-disc space-y-0.5 pl-4 text-ink-2">
                  {lin.classification_reasons.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              </dd>
            </dl>
          </Section>

          {/* Benchmarks */}
          <Section title="3rd-Party Benchmark Citations" aside={<span className="tnum text-[11.5px] text-muted">{model.benchmarks.length} citations</span>}>
            {model.benchmark_status === "base_inherited_unverified" && (
              <div className="mb-3 flex gap-2 rounded-md bg-amber-50 p-2.5 text-[12px] leading-snug text-amber-900 ring-1 ring-amber-200">
                <CornerDownRight className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>
                  <strong>Base-inherited · unverified.</strong> Citations below were measured on the base model{" "}
                  <span className="font-mono">{lin.base_model}</span>, not on this variant. Modification (fine-tuning, quantization or ablation) may
                  change capability. Do not treat as a direct benchmark.
                </span>
              </div>
            )}
            {model.benchmarks.length === 0 ? (
              <p className="rounded-md border border-dashed border-hairline p-4 text-center text-[12.5px] text-muted">
                No independent 3rd-party benchmark exists for this model or its base. Treat capability claims as vendor-asserted.
              </p>
            ) : (
              <div className="overflow-x-auto rounded-md border border-hairline bg-white">
                <table className="w-full text-[12px]">
                  <thead className="bg-slate-50 text-[10.5px] uppercase tracking-wider text-muted">
                    <tr>
                      <th className="px-3 py-2 text-left font-semibold">Source · metric</th>
                      <th className="px-3 py-2 text-right font-semibold">Score</th>
                      <th className="px-3 py-2 text-right font-semibold">95% CI</th>
                      <th className="px-3 py-2 text-right font-semibold">Rank</th>
                      <th className="px-3 py-2 text-right font-semibold">n</th>
                      <th className="px-3 py-2 text-left font-semibold">Date</th>
                      <th className="px-3 py-2 text-left font-semibold">Provenance</th>
                      <th className="px-3 py-2" />
                    </tr>
                  </thead>
                  <tbody>
                    {model.benchmarks.map((b, i) => (
                      <tr key={i} className={`border-t border-hairline ${b.is_inherited_from_base ? "bg-amber-50/40" : ""}`}>
                        <td className="max-w-[240px] px-3 py-2">
                          <div className="font-medium text-ink">{b.metric_name}</div>
                          <div className="truncate text-[11px] text-muted" title={b.source_name}>
                            {b.organization} · {b.source_name}
                          </div>
                        </td>
                        <td className="tnum whitespace-nowrap px-3 py-2 text-right font-semibold text-ink">
                          {b.score.toFixed(b.unit === "Elo" ? 0 : 1)}
                          <span className="ml-0.5 text-[10.5px] font-normal text-muted">{b.unit === "%" ? "%" : ` ${b.unit}`}</span>
                        </td>
                        <td className="tnum whitespace-nowrap px-3 py-2 text-right text-ink-2">
                          {b.ci_low !== null && b.ci_high !== null ? `${b.ci_low.toFixed(1)}–${b.ci_high.toFixed(1)}` : DASH}
                        </td>
                        <td className="tnum px-3 py-2 text-right text-ink-2">{b.rank !== null ? `#${b.rank}` : DASH}</td>
                        <td className="tnum px-3 py-2 text-right text-ink-2">{fmtInt(b.sample_size)}</td>
                        <td className="tnum whitespace-nowrap px-3 py-2 text-ink-2">{fmtDate(b.measured_date)}</td>
                        <td className="whitespace-nowrap px-3 py-2">
                          {b.is_inherited_from_base ? (
                            <span className="inline-flex items-center gap-1 rounded-[4px] border border-dashed border-amber-400 px-1.5 text-[10.5px] font-medium text-amber-800">
                              <CornerDownRight className="h-2.5 w-2.5" /> Inherited from base
                            </span>
                          ) : (
                            <span className="rounded-[4px] bg-brand-soft px-1.5 text-[10.5px] font-medium text-brand-deep">Direct</span>
                          )}
                        </td>
                        <td className="px-3 py-2 text-right">
                          <a href={b.url} target="_blank" rel="noreferrer" className="inline-flex text-muted hover:text-brand-deep" aria-label={`Open ${b.source_name}`}>
                            <ArrowUpRight className="h-3.5 w-3.5" />
                          </a>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {inherited && model.benchmark_status === "verified_3rd_party" && (
              <p className="mt-2 text-[11px] text-muted">Rows marked “Inherited from base” are excluded from this model’s composite score.</p>
            )}
            <div className="mt-2 flex flex-wrap gap-3 text-[11px]">
              {(["epoch_ai", "lmarena", "livebench"] as const).map((k) => (
                <a key={k} href={SOURCE_HOME[k]} target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 text-muted hover:text-brand-deep">
                  {EXTERNAL_LINK_LABELS[k]} leaderboard <ArrowUpRight className="h-3 w-3" />
                </a>
              ))}
            </div>
          </Section>

          {/* Hardware */}
          <Section
            title="Precision Hardware Sizing Matrix"
            aside={
              <span className="text-[11.5px] text-muted">
                {fmtParams(model.hardware.total_params_b, model.hardware.active_params_b, model.hardware.is_moe)} · ctx{" "}
                <span className="tnum">{model.hardware.context_length ? fmtCompact(model.hardware.context_length) : DASH}</span> · params via{" "}
                <span className="font-mono">{model.hardware.param_source}</span>
              </span>
            }
          >
            {model.hardware.options.length === 0 ? (
              <p className="rounded-md border border-dashed border-hairline p-4 text-center text-[12.5px] text-muted">
                Parameter count unknown — hardware cannot be sized. Review the model card before procurement.
              </p>
            ) : (
              <div className="overflow-x-auto rounded-md border border-hairline bg-white">
                <table className="w-full text-[12px]">
                  <thead>
                    <tr className="bg-slate-50">
                      <th className="px-3 py-2 text-left text-[10.5px] font-semibold uppercase tracking-wider text-muted">Metric</th>
                      {model.hardware.options.map((o) => {
                        const prod = o.precision === model.hardware.recommended_production_precision;
                        return (
                          <th key={o.precision} className={`px-3 py-2 text-right ${prod ? "bg-brand-soft" : ""}`}>
                            <div className="font-mono text-[11.5px] font-medium text-ink">{o.precision}</div>
                            {prod && <div className="text-[9.5px] font-bold uppercase tracking-wider text-brand-deep">Production</div>}
                          </th>
                        );
                      })}
                    </tr>
                  </thead>
                  <tbody>
                    {HW_ROWS.map((r) => (
                      <tr key={r.label} className="border-t border-hairline">
                        <td className="whitespace-nowrap px-3 py-1.5 text-muted">{r.label}</td>
                        {model.hardware.options.map((o) => (
                          <td
                            key={o.precision}
                            className={`tnum px-3 py-1.5 text-right ${r.strong ? "font-semibold text-ink" : "text-ink-2"} ${
                              o.precision === model.hardware.recommended_production_precision ? "bg-brand-soft/50" : ""
                            }`}
                          >
                            {r.get(o)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Section>

          {/* TCO */}
          <Section title="Model-Level TCO & Build-vs-Buy">
            <div className="grid gap-3 sm:grid-cols-4">
              <Stat label="OpenRouter prompt" value={fmtRate(tco.openrouter_prompt_per_1m_usd)} sub="per 1M tokens" />
              <Stat label="OpenRouter completion" value={fmtRate(tco.openrouter_completion_per_1m_usd)} sub="per 1M tokens" />
              <Stat label="Blended API" value={fmtRate(tco.blended_api_per_1m_usd)} sub={`vs closed ${fmtRate(tco.closed_frontier_blended_per_1m_usd)}`} />
              <Stat label="Break-even" value={tco.breakeven_monthly_tokens_m !== null ? fmtTokensM(tco.breakeven_monthly_tokens_m) : DASH} sub="tokens / month" />
            </div>
            <div className="mt-4 grid gap-3 sm:grid-cols-3">
              <div className="rounded-md border border-hairline bg-white p-3">
                <div className="eyebrow">Self-host cloud OpEx</div>
                <div className="tnum mt-0.5 text-[16px] font-semibold text-ink">{fmtUsd(tco.self_host_monthly_opex_usd)}/mo</div>
              </div>
              {[
                { label: "Annual savings @ 500M tok/mo", v: tco.annual_savings_at_500m_tokens_mo_usd },
                { label: "Annual savings @ 2B tok/mo", v: tco.annual_savings_at_2b_tokens_mo_usd },
              ].map((s) => (
                <div key={s.label} className="rounded-md border border-hairline bg-white p-3">
                  <div className="eyebrow">{s.label}</div>
                  <div className={`tnum mt-0.5 text-[16px] font-semibold ${s.v === null ? "text-faint" : s.v >= 0 ? "text-brand-deep" : "text-red-700"}`}>
                    {s.v === null ? DASH : `${s.v >= 0 ? "+" : "−"}${fmtUsd(Math.abs(s.v))}`}
                  </div>
                  <div className="text-[10.5px] text-muted">self-host vs closed frontier API</div>
                </div>
              ))}
            </div>
            <div className="mt-3 rounded-md border-l-[3px] border-ink bg-white p-3 text-[12.5px] leading-relaxed text-ink">
              <span className="eyebrow mr-1.5 !text-ink">CFO recommendation</span>
              {tco.recommendation}
            </div>

            <div className="mt-4 rounded-lg border border-hairline bg-white p-4">
              <div className="flex items-baseline justify-between">
                <span className="eyebrow">Volume calculator</span>
                <span className="tnum font-serif text-[20px] font-medium text-ink">{fmtTokensM(volume)} / mo</span>
              </div>
              <input
                type="range"
                min={0}
                max={1000}
                value={pos}
                onChange={(e) => setPos(Number(e.target.value))}
                className="slider mt-2 w-full"
                aria-label="Monthly token volume"
              />
              <div className="mt-3 grid gap-2 sm:grid-cols-4">
                {(Object.keys(SERIES) as (keyof typeof SERIES)[]).map((k) => {
                  const v = now[k];
                  const vals = (Object.keys(SERIES) as (keyof typeof SERIES)[]).map((x) => now[x]).filter((x): x is number => x !== null);
                  const best = v !== null && v === Math.min(...vals);
                  return (
                    <div key={k} className={`rounded-md p-2.5 ${best ? "bg-brand-soft ring-1 ring-brand/40" : "bg-paper"}`}>
                      <div className="flex items-center gap-1.5 text-[10.5px] text-muted">
                        <span className="h-2 w-2 rounded-full" style={{ background: SERIES[k].color }} />
                        {SERIES[k].short}
                      </div>
                      <div className="tnum mt-0.5 text-[14px] font-semibold text-ink">{v === null ? "Not listed" : fmtUsdCompact(v)}</div>
                      {v !== null && <div className="tnum text-[10.5px] text-muted">{fmtUsdCompact(v * 12)}/yr</div>}
                    </div>
                  );
                })}
              </div>
            </div>
          </Section>
          <div className="h-6" />
        </div>
      </aside>
    </div>
  );
}
