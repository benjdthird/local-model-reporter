import type { ReactNode } from "react";
import { ArrowRight, ShieldAlert, TrendingDown, TrendingUp } from "lucide-react";
import type { MarketReport, PickSummary } from "../types";
import { ABLITERATED_CLARIFICATION } from "../lib/meta";
import { fmtNum, fmtRate, fmtUsd, fmtUsdCompact } from "../lib/format";

interface Props {
  report: MarketReport;
  licenseOf: (id: string) => string | undefined;
  onOpenModel: (id: string) => void;
  onShowAbliterated: () => void;
}

function Kpi({ eyebrow, children, accent, footer }: { eyebrow: string; children: ReactNode; accent?: string; footer?: ReactNode }) {
  return (
    <section className="card relative flex flex-col overflow-hidden p-4 print-avoid">
      <span className="absolute inset-x-0 top-0 h-[3px]" style={{ background: accent ?? "#0f172a" }} />
      <div className="eyebrow mb-2">{eyebrow}</div>
      <div className="flex-1">{children}</div>
      {footer && <div className="mt-3 border-t border-hairline pt-2.5 text-[11.5px] leading-snug text-muted">{footer}</div>}
    </section>
  );
}

function PickLine({ pick, onOpen, license }: { pick: PickSummary; onOpen: (id: string) => void; license?: string }) {
  return (
    <button type="button" onClick={() => onOpen(pick.id)} className="group block w-full text-left">
      <div className="flex items-baseline justify-between gap-2">
        <span className="truncate font-serif text-[19px] font-medium leading-tight text-ink group-hover:text-brand-deep">
          {pick.display_name}
        </span>
        <span className="tnum shrink-0 text-[19px] font-semibold text-ink">{fmtNum(pick.composite_intelligence_score)}</span>
      </div>
      <div className="mt-0.5 flex items-center justify-between gap-2 text-[11.5px] text-muted">
        <span className="truncate">
          {pick.organization} · {license ?? pick.license_name ?? "—"}
        </span>
        <span className="shrink-0">/100</span>
      </div>
    </button>
  );
}

export function KpiStrip({ report, licenseOf, onOpenModel, onShowAbliterated }: Props) {
  const es = report.executive_summary;
  const fr = report.frontier_reference;
  const change = report.delta.frontier_parity_change_pct;
  const native = es.best_enterprise_native_pick;
  const value = es.best_value_pick;
  const low = es.lowest_cost_capable_pick;
  const eciGap = fr.epoch_top_closed_eci - fr.epoch_top_open_eci;
  const eloGap = fr.lmarena_top_closed_elo - fr.lmarena_top_open_elo;

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <Kpi
        eyebrow="Frontier Parity vs. Closed Leaders"
        accent="#0f172a"
        footer={
          <div className="space-y-1">
            <div className="flex justify-between gap-2">
              <span>
                Epoch ECI · <span className="text-ink-2">{fr.epoch_top_open_model}</span> vs {fr.epoch_top_closed_model}
              </span>
              <span className="tnum shrink-0 text-ink-2">
                {fr.epoch_top_open_eci.toFixed(1)} / {fr.epoch_top_closed_eci.toFixed(1)}
              </span>
            </div>
            <div className="flex justify-between gap-2">
              <span>
                LMArena Elo · <span className="text-ink-2">{fr.lmarena_top_open_model}</span> vs {fr.lmarena_top_closed_model}
              </span>
              <span className="tnum shrink-0 text-ink-2">
                {fr.lmarena_top_open_elo.toFixed(0)} / {fr.lmarena_top_closed_elo.toFixed(0)}
              </span>
            </div>
          </div>
        }
      >
        <div className="flex items-end gap-3">
          <span className="tnum font-serif text-[44px] font-medium leading-none tracking-tight text-ink">
            {es.frontier_parity_pct.toFixed(1)}
            <span className="text-[26px] text-muted">%</span>
          </span>
          {change !== null && (
            <span
              className={`mb-1 inline-flex items-center gap-0.5 text-[11.5px] font-medium tnum ${
                change > 0 ? "text-brand-deep" : change < 0 ? "text-red-700" : "text-muted"
              }`}
            >
              {change > 0 ? <TrendingUp className="h-3.5 w-3.5" /> : change < 0 ? <TrendingDown className="h-3.5 w-3.5" /> : null}
              {change > 0 ? "+" : ""}
              {change.toFixed(1)} pts vs prior
            </span>
          )}
        </div>
        <p className="mt-2 text-[12px] leading-snug text-ink-2">
          Best open weights trail the closed frontier by <span className="tnum font-medium">{eciGap.toFixed(1)}</span> ECI points and{" "}
          <span className="tnum font-medium">{eloGap.toFixed(0)}</span> Elo.
        </p>
      </Kpi>

      <Kpi
        eyebrow="Best Enterprise-Safe Native Pick"
        accent="#059669"
        footer={
          native ? (
            <div className="space-y-1">
              <div className="truncate" title={native.recommended_hardware ?? undefined}>
                GPU tier · <span className="text-ink-2">{native.recommended_hardware ?? "—"}</span>
              </div>
              <div className="flex justify-between">
                <span>Cloud OpEx / CapEx</span>
                <span className="tnum text-ink-2">
                  {fmtUsd(native.monthly_opex_usd)}/mo · {fmtUsdCompact(native.est_capex_usd)}
                </span>
              </div>
            </div>
          ) : undefined
        }
      >
        {native ? (
          <PickLine pick={native} onOpen={onOpenModel} license={licenseOf(native.id)} />
        ) : (
          <p className="text-[13px] text-muted">No native permissive pick in this snapshot.</p>
        )}
      </Kpi>

      <Kpi
        eyebrow="Best Value · Lowest-Cost Capable"
        accent="#4f6d9a"
        footer={
          low ? (
            <button type="button" onClick={() => onOpenModel(low.id)} className="group w-full text-left">
              <div className="flex items-baseline justify-between gap-2">
                <span className="truncate">
                  Lowest-cost capable · <span className="font-medium text-ink-2 group-hover:text-brand-deep">{low.display_name}</span>
                </span>
                <span className="tnum shrink-0 text-ink-2">{fmtNum(low.composite_intelligence_score)}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="truncate">{low.recommended_hardware}</span>
                <span className="tnum shrink-0 text-ink-2">{fmtUsd(low.monthly_opex_usd)}/mo</span>
              </div>
            </button>
          ) : undefined
        }
      >
        {value ? (
          <>
            <PickLine pick={value} onOpen={onOpenModel} license={licenseOf(value.id)} />
            <div className="mt-1.5 flex justify-between text-[11.5px] text-muted">
              <span>
                API <span className="tnum text-ink-2">{fmtRate(value.blended_api_per_1m_usd)}</span>/1M
              </span>
              <span className="tnum text-ink-2">{fmtUsd(value.monthly_opex_usd)}/mo self-host</span>
            </div>
          </>
        ) : (
          <p className="text-[13px] text-muted">No value pick in this snapshot.</p>
        )}
      </Kpi>

      <Kpi
        eyebrow="Governance Watch · Abliterated"
        accent="#dc2626"
        footer={
          <span>
            <span className="font-semibold text-red-700">Glossary · </span>
            {ABLITERATED_CLARIFICATION}
          </span>
        }
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-end gap-2">
            <span className="tnum font-serif text-[44px] font-medium leading-none text-red-700">{es.abliterated_alert_count}</span>
            <span className="mb-1 text-[12px] leading-tight text-ink-2">
              refusal-removed
              <br />
              variants flagged
            </span>
          </div>
          <ShieldAlert className="h-6 w-6 text-red-600" />
        </div>
        <button
          type="button"
          onClick={onShowAbliterated}
          className="no-print mt-2 inline-flex items-center gap-1 text-[12px] font-medium text-red-700 hover:underline"
        >
          Review in ledger <ArrowRight className="h-3 w-3" />
        </button>
        {report.delta.new_abliterated_count > 0 && (
          <div className="mt-1 text-[11.5px] font-medium text-red-700 tnum">+{report.delta.new_abliterated_count} new since prior snapshot</div>
        )}
      </Kpi>
    </div>
  );
}
