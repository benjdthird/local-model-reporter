import { useState } from "react";
import { AlertOctagon, AlertTriangle, ChevronDown, Cpu, Info, X } from "lucide-react";
import type { MarketReport } from "../types";
import { SEVERITY_META } from "../lib/meta";

interface Props {
  report: MarketReport;
  onOpenModel: (id: string) => void;
  onDismiss: () => void;
}

const SEVERITY_ICON = { info: Info, warning: AlertTriangle, critical: AlertOctagon } as const;

export function TakeawaysBanner({ report, onOpenModel, onDismiss }: Props) {
  const [open, setOpen] = useState(true);
  const es = report.executive_summary;
  const d = report.delta;
  const modelIds = new Set(report.models.map((m) => m.id));

  return (
    <section className="card overflow-hidden print-avoid">
      <div className="flex items-start gap-3 border-b border-hairline px-5 py-3.5">
        <div className="min-w-0 flex-1">
          <div className="eyebrow mb-1 flex flex-wrap items-center gap-x-3">
            <span>Executive Takeaways &amp; Market Alerts</span>
            <span className="font-normal normal-case tracking-normal text-faint tnum">
              Δ vs {d.previous_snapshot_id ? `#${d.previous_snapshot_id}` : "—"}: +{d.new_models_count} models · +{d.new_abliterated_count} abliterated
            </span>
          </div>
          <p className="font-serif text-[17px] leading-snug text-ink">{es.headline}</p>
        </div>
        <div className="no-print flex shrink-0 items-center gap-1">
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            className="rounded-md p-1.5 text-muted hover:bg-slate-100 hover:text-ink"
            title={open ? "Collapse" : "Expand"}
          >
            <ChevronDown className={`h-4 w-4 transition-transform ${open ? "" : "-rotate-90"}`} />
          </button>
          <button type="button" onClick={onDismiss} className="rounded-md p-1.5 text-muted hover:bg-slate-100 hover:text-ink" title="Dismiss">
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>
      {open && (
        <div className="grid gap-0 lg:grid-cols-[1.25fr_1fr]">
          <div>
            <ol className="space-y-2.5 px-5 py-4 lg:border-r lg:border-hairline">
              {es.key_takeaways.map((t, i) => {
                const [lead, ...rest] = t.split(": ");
                return (
                  <li key={i} className="flex gap-3 text-[13px] leading-relaxed text-ink-2">
                    <span className="mt-[1px] font-serif text-[15px] font-semibold text-brand tnum">{i + 1}</span>
                    <span>
                      {rest.length ? (
                        <>
                          <span className="font-semibold text-ink">{lead}:</span> {rest.join(": ")}
                        </>
                      ) : (
                        t
                      )}
                    </span>
                  </li>
                );
              })}
            </ol>
            {report.bot_llm?.cfo_memo_narrative && (
              <div className="border-t border-hairline bg-paper/70 px-5 py-3.5 lg:border-r">
                <div className="mb-1 flex flex-wrap items-center gap-2 text-[11px]">
                  <span className="inline-flex items-center gap-1 font-semibold uppercase tracking-wider text-ink">
                    <Cpu className="h-3.5 w-3.5 text-brand" /> CFO Analyst Memo · {report.bot_llm.model_name}
                  </span>
                  <span
                    className={`rounded-full px-2 py-[1px] text-[10.5px] font-medium ${
                      report.bot_llm.status === "live_local_llm"
                        ? "bg-brand-soft text-brand-deep"
                        : "bg-slate-200/80 text-ink-2"
                    }`}
                  >
                    {report.bot_llm.status === "live_local_llm"
                      ? `Synthesized locally (${report.bot_llm.latency_ms ?? 0}ms)`
                      : "Deterministic fallback (24GB LLM standby)"}
                  </span>
                </div>
                <p className="text-[12.5px] leading-relaxed text-ink-2">{report.bot_llm.cfo_memo_narrative}</p>
                {report.bot_llm.recommended_actions.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {report.bot_llm.recommended_actions.map((act, idx) => (
                      <span
                        key={idx}
                        className="rounded-md border border-hairline bg-white px-2 py-1 text-[11px] leading-snug text-ink-2"
                      >
                        <strong className="text-ink">Action {idx + 1}:</strong> {act}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
          <ul className="divide-y divide-hairline border-t border-hairline lg:border-t-0">
            {report.alerts.map((a, i) => {
              const tone = SEVERITY_META[a.severity];
              const Icon = SEVERITY_ICON[a.severity];
              const clickable = a.model_id !== null && modelIds.has(a.model_id);
              return (
                <li key={i}>
                  <button
                    type="button"
                    disabled={!clickable}
                    onClick={() => a.model_id && onOpenModel(a.model_id)}
                    className="flex w-full gap-3 px-5 py-2.5 text-left enabled:hover:bg-slate-50 disabled:cursor-default"
                  >
                    <Icon className="mt-0.5 h-4 w-4 shrink-0" style={{ color: tone.dot }} />
                    <span className="min-w-0">
                      <span className="block text-[12.5px] font-semibold leading-snug" style={{ color: a.severity === "info" ? "#0f172a" : tone.fg }}>
                        {a.title}
                      </span>
                      <span className="block text-[12px] leading-snug text-muted">{a.detail}</span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </section>
  );
}
