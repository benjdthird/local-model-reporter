import { CalendarClock, ChevronDown, Cpu, Database, FileDown, FileSpreadsheet, Loader2, Printer, Radar, WifiOff } from "lucide-react";
import type { BotStatusResponse, DataMode, MarketReport, SnapshotSummary } from "../types";
import { fmtDateTime, fmtRelative, fmtReportId } from "../lib/format";

interface Props {
  report: MarketReport;
  mode: DataMode;
  history: SnapshotSummary[];
  selectedSnapshot: string;
  onSelectSnapshot: (id: string) => void;
  scanning: boolean;
  scanElapsed: number;
  onRunScan: () => void;
  onExportMarkdown: () => void;
  onExportCsv: () => void;
  onPrint: () => void;
  botStatus: BotStatusResponse | null;
  nextCheckUtc: string | null;
  nextCheckName: string | null;
}

export function TopBar(p: Props) {
  const live = p.mode === "live";
  const llm = p.botStatus?.bot_llm ?? p.report.bot_llm ?? null;
  const llmLive = llm?.status === "live_local_llm";
  return (
    <header className="border-b border-hairline bg-white/90 backdrop-blur supports-[backdrop-filter]:bg-white/80 print:bg-white">
      <div className="mx-auto max-w-[1440px] px-4 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-3.5">
          <div className="flex min-w-0 items-center gap-3">
            <img src="/icon.svg" alt="" className="h-9 w-9 shrink-0 rounded-lg" />
            <div className="min-w-0">
              <div className="flex flex-wrap items-baseline gap-x-2">
                <h1 className="font-serif text-[21px] font-semibold leading-tight tracking-[-0.01em] text-ink">
                  Open-Weight AI Intelligence Portal
                </h1>
                <span className="hidden text-[12px] text-muted md:inline">CFO &amp; AI Capital Allocation Committee</span>
              </div>
              <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11.5px] text-muted">
                <span className="font-mono text-ink-2">#{p.report.report_id}</span>
                <span className="tnum">{fmtDateTime(p.report.generated_at)}</span>
                <span className="hidden sm:inline">{p.report.report_period}</span>
                {live ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-brand-soft px-2 py-[1px] font-medium text-brand-deep">
                    <span className="h-1.5 w-1.5 rounded-full bg-brand" />
                    Live API{p.botStatus?.scheduler_active ? " · scheduler on" : ""}
                  </span>
                ) : (
                  <span
                    className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-[1px] font-semibold text-amber-800 ring-1 ring-amber-300"
                    title="FastAPI backend unreachable — showing the bundled /latest-report.json snapshot. Scans, snapshots and schedule edits are disabled."
                  >
                    <WifiOff className="h-3 w-3" /> Static Snapshot Mode
                  </span>
                )}
                {llm && (
                  <span
                    className={`inline-flex items-center gap-1 rounded-full px-2 py-[1px] font-medium ${
                      llmLive ? "bg-brand-soft text-brand-deep" : "bg-slate-100 text-ink-2 ring-1 ring-hairline"
                    }`}
                    title={
                      llmLive
                        ? `Local 24GB analyst active at ${llm.endpoint_url} (${llm.configured_model_id})`
                        : llm.fallback_reason ?? `Standby · configure ${llm.endpoint_url} via scripts/start-nemotron-bolt-24gb.ps1`
                    }
                  >
                    <Cpu className="h-3 w-3" />
                    Nemotron 3.5 Bolt 74B-A9B (24GB) · {llmLive ? "Live LLM" : "Standby Fallback"}
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="no-print flex flex-wrap items-center gap-2">
            {p.nextCheckUtc && (
              <div
                className="hidden items-center gap-1.5 rounded-md border border-hairline bg-paper px-2.5 py-1.5 text-[11.5px] text-ink-2 xl:flex"
                title={p.nextCheckName ?? undefined}
              >
                <CalendarClock className="h-3.5 w-3.5 text-muted" />
                <span className="text-muted">Next check</span>
                <span className="tnum font-medium">{fmtRelative(p.nextCheckUtc)}</span>
              </div>
            )}

            <label className="relative flex items-center">
              <span className="sr-only">Snapshot history</span>
              <Database className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-muted" />
              <select
                value={p.selectedSnapshot}
                onChange={(e) => p.onSelectSnapshot(e.target.value)}
                disabled={!live}
                className="h-8 appearance-none rounded-md border border-hairline bg-white pl-8 pr-7 text-[12px] font-medium text-ink-2 hover:border-slate-300 focus:outline-none focus:ring-2 focus:ring-brand/30 disabled:cursor-not-allowed disabled:opacity-60"
                title={live ? "Load a historical snapshot" : "Snapshot history requires the FastAPI backend"}
              >
                <option value="latest">Latest report</option>
                {p.history.map((h) => (
                  <option key={h.report_id} value={h.report_id}>
                    {fmtReportId(h.report_id)} · {h.frontier_parity_pct.toFixed(1)}% parity · {h.total_models_tracked} models
                  </option>
                ))}
              </select>
              <ChevronDown className="pointer-events-none absolute right-2 h-3.5 w-3.5 text-muted" />
            </label>

            <button
              type="button"
              onClick={p.onRunScan}
              disabled={!live || p.scanning}
              title={live ? "POST /api/bot/refresh — full market scan across all sources" : "Requires the FastAPI backend"}
              className="inline-flex h-8 items-center gap-1.5 rounded-md bg-brand px-3 text-[12px] font-semibold text-white shadow-sm transition-colors hover:bg-brand-deep disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              {p.scanning ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Radar className="h-3.5 w-3.5" />}
              {p.scanning ? `Scanning… ${p.scanElapsed}s` : "Run Market Scan"}
            </button>
            <button
              type="button"
              onClick={p.onExportMarkdown}
              disabled={!live}
              title={live ? "Download the latest Executive Brief (.md)" : "Markdown brief export requires the FastAPI backend"}
              className="inline-flex h-8 items-center gap-1.5 rounded-md border border-hairline bg-white px-2.5 text-[12px] font-medium text-ink-2 hover:border-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <FileDown className="h-3.5 w-3.5" /> Export Brief (.md)
            </button>
            <button
              type="button"
              onClick={p.onExportCsv}
              title={live ? "Download the latest model ledger (.csv)" : "Generates the CSV in-browser from the static snapshot"}
              className="inline-flex h-8 items-center gap-1.5 rounded-md border border-hairline bg-white px-2.5 text-[12px] font-medium text-ink-2 hover:border-slate-300 hover:bg-slate-50"
            >
              <FileSpreadsheet className="h-3.5 w-3.5" /> Export CSV
            </button>
            <button
              type="button"
              onClick={p.onPrint}
              className="inline-flex h-8 items-center gap-1.5 rounded-md border border-ink bg-ink px-2.5 text-[12px] font-medium text-white hover:bg-slate-800"
            >
              <Printer className="h-3.5 w-3.5" /> Print Board Pack
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
