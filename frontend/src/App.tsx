import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertCircle, CheckCircle2, Loader2, MessageSquareText, RefreshCw } from "lucide-react";
import type {
  BotStatusResponse,
  DataMode,
  MarketReport,
  RefreshTier,
  ScheduleConfig,
  ScheduleTierPatch,
  SnapshotSummary,
  VerifiedXSignal,
  VerifyPostRequest,
  XRadarConfigUpdate,
} from "./types";
import {
  API,
  downloadExport,
  fetchBotStatus,
  fetchHistory,
  fetchSnapshot,
  loadLatestReport,
  saveBlob,
  triggerRefresh,
  triggerXRadarScan,
  updateSchedule,
  updateXRadarConfig,
  verifyXPost,
} from "./api";
import { reportToCsv } from "./lib/csv";
import { fmtDateTime } from "./lib/format";
import { TopBar } from "./components/TopBar";
import { KpiStrip } from "./components/KpiStrip";
import { TakeawaysBanner } from "./components/TakeawaysBanner";
import { IntelligenceScatter } from "./components/overview/IntelligenceScatter";
import { MixPanel } from "./components/overview/MixPanel";
import { Ledger, PrintLedger, type LineageFilter } from "./components/overview/Ledger";
import { TokenSimulator } from "./components/tco/TokenSimulator";
import { TierMatrix } from "./components/tco/TierMatrix";
import { SourceRegistry } from "./components/sources/SourceRegistry";
import { CadencePanel } from "./components/sources/CadencePanel";
import { XRadarPanel } from "./components/xradar/XRadarPanel";
import { Dossier } from "./components/Dossier";

type Tab = "overview" | "tco" | "sources" | "xradar";
const TAB_IDS: Tab[] = ["overview", "tco", "sources", "xradar"];

function readHash(): { tab: Tab | null; model: string | null } {
  const params = new URLSearchParams(window.location.hash.replace(/^#/, "").replace(/^(overview|tco|sources|xradar)(?=&|$)/, "tab=$1"));
  const tab = params.get("tab");
  return { tab: TAB_IDS.includes(tab as Tab) ? (tab as Tab) : null, model: params.get("model") };
}
const TABS: { id: Tab; label: string; sub: string }[] = [
  { id: "overview", label: "Executive Overview & Ledger", sub: "Intelligence · cost · lineage" },
  { id: "tco", label: "Hardware Tiers & Build-vs-Buy", sub: "TCO simulator · tier matrix" },
  { id: "sources", label: "3rd-Party Sources & Cadence", sub: "Provenance · monitoring" },
  { id: "xradar", label: "X.com Radar & Hype Verifier", sub: "Social signals · subagent audit" },
];

interface Toast {
  kind: "ok" | "error";
  text: string;
}

export default function App() {
  const [report, setReport] = useState<MarketReport | null>(null);
  const [mode, setMode] = useState<DataMode>("live");
  const [loadError, setLoadError] = useState<string | null>(null);
  const [history, setHistory] = useState<SnapshotSummary[]>([]);
  const [botStatus, setBotStatus] = useState<BotStatusResponse | null>(null);
  const [schedule, setSchedule] = useState<ScheduleConfig | null>(null);
  const [selectedSnapshot, setSelectedSnapshot] = useState("latest");
  const [snapshotLoading, setSnapshotLoading] = useState(false);
  const [tab, setTab] = useState<Tab>(() => readHash().tab ?? "overview");
  const [dossierId, setDossierId] = useState<string | null>(() => readHash().model);
  const [lineageFilter, setLineageFilter] = useState<LineageFilter>("all");
  const [bannerVisible, setBannerVisible] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [scanElapsed, setScanElapsed] = useState(0);
  const [printing, setPrinting] = useState(false);
  const [toast, setToast] = useState<Toast | null>(null);

  const notify = useCallback((t: Toast) => {
    setToast(t);
    window.setTimeout(() => setToast((cur) => (cur === t ? null : cur)), 6000);
  }, []);

  const refreshMeta = useCallback(async () => {
    const [h, s] = await Promise.allSettled([fetchHistory(), fetchBotStatus()]);
    if (h.status === "fulfilled") setHistory([...h.value].sort((a, b) => b.report_id.localeCompare(a.report_id)));
    if (s.status === "fulfilled") {
      setBotStatus(s.value);
      setSchedule(s.value.schedule);
      if (s.value.is_running_scan) setScanning(true);
    }
  }, []);

  // Initial load: live API → static snapshot fallback.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const { report: r, mode: m } = await loadLatestReport();
        if (cancelled) return;
        setReport(r);
        setMode(m);
        setSchedule(r.schedule);
        if (m === "live") await refreshMeta();
      } catch (e) {
        if (!cancelled) setLoadError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [refreshMeta]);

  // Keep the URL hash in sync so tabs and dossiers are linkable.
  useEffect(() => {
    const hash = `#${tab}${dossierId ? `&model=${encodeURIComponent(dossierId)}` : ""}`;
    if (window.location.hash !== hash) window.history.replaceState(null, "", hash);
  }, [tab, dossierId]);

  useEffect(() => {
    const onHash = () => {
      const h = readHash();
      if (h.tab) setTab(h.tab);
      setDossierId(h.model);
    };
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  // Scan elapsed timer.
  useEffect(() => {
    if (!scanning) return;
    setScanElapsed(0);
    const started = Date.now();
    const t = window.setInterval(() => setScanElapsed(Math.round((Date.now() - started) / 1000)), 1000);
    return () => window.clearInterval(t);
  }, [scanning]);

  // Print: render every tab, then print, then restore.
  useEffect(() => {
    const before = () => setPrinting(true);
    const after = () => setPrinting(false);
    window.addEventListener("beforeprint", before);
    window.addEventListener("afterprint", after);
    return () => {
      window.removeEventListener("beforeprint", before);
      window.removeEventListener("afterprint", after);
    };
  }, []);

  const handlePrint = () => {
    setDossierId(null);
    setPrinting(true);
    window.setTimeout(() => window.print(), 450);
  };

  const runScan = async (tier: RefreshTier = "full") => {
    setScanning(true);
    try {
      const r = await triggerRefresh(tier);
      setReport(r);
      setSchedule(r.schedule);
      setSelectedSnapshot("latest");
      notify({ kind: "ok", text: `Market scan complete · report #${r.report_id} · ${r.executive_summary.total_models_tracked} models` });
      await refreshMeta();
    } catch (e) {
      notify({ kind: "error", text: `Market scan failed: ${e instanceof Error ? e.message : String(e)}` });
      await refreshMeta();
    } finally {
      setScanning(false);
    }
  };

  const selectSnapshot = async (id: string) => {
    setSelectedSnapshot(id);
    setSnapshotLoading(true);
    try {
      const r = id === "latest" ? (await loadLatestReport()).report : await fetchSnapshot(id);
      setReport(r);
      setDossierId(null);
    } catch (e) {
      notify({ kind: "error", text: `Could not load snapshot ${id}: ${e instanceof Error ? e.message : String(e)}` });
    } finally {
      setSnapshotLoading(false);
    }
  };

  const exportMarkdown = async () => {
    try {
      await downloadExport(API.exportMarkdown, "cfo-open-weight-brief.md");
    } catch (e) {
      notify({ kind: "error", text: e instanceof Error ? e.message : String(e) });
    }
  };

  const exportCsv = async () => {
    if (!report) return;
    if (mode === "static") {
      saveBlob(new Blob([reportToCsv(report)], { type: "text/csv;charset=utf-8" }), `open-weight-models-${report.report_id}.csv`);
      return;
    }
    try {
      await downloadExport(API.exportCsv, `open-weight-models-${report.report_id}.csv`);
    } catch (e) {
      notify({ kind: "error", text: e instanceof Error ? e.message : String(e) });
    }
  };

  const saveSchedule = async (patches: ScheduleTierPatch[]) => {
    try {
      const updated = await updateSchedule({ tiers: patches });
      setSchedule(updated);
      notify({ kind: "ok", text: `Schedule saved · ${patches.length} tier${patches.length === 1 ? "" : "s"} updated` });
    } catch (e) {
      notify({ kind: "error", text: `Schedule update failed: ${e instanceof Error ? e.message : String(e)}` });
    }
  };

  const handleUpdateXConfig = async (patch: XRadarConfigUpdate) => {
    try {
      const cfg = await updateXRadarConfig(patch);
      setReport((cur) => (cur ? { ...cur, x_radar_config: cfg } : cur));
      notify({ kind: "ok", text: `X.com radar ${cfg.enabled ? "enabled" : "paused"} (${cfg.active_mode})` });
    } catch (e) {
      notify({ kind: "error", text: `X.com radar update failed: ${e instanceof Error ? e.message : String(e)}` });
    }
  };

  const handleScanX = async () => {
    try {
      const sigs = await triggerXRadarScan();
      setReport((cur) => (cur ? { ...cur, x_signals: sigs } : cur));
      notify({ kind: "ok", text: `X.com radar & subagent audited ${sigs.length} signals` });
    } catch (e) {
      notify({ kind: "error", text: `X.com scan failed: ${e instanceof Error ? e.message : String(e)}` });
    }
  };

  const handleVerifyPost = async (req: VerifyPostRequest): Promise<VerifiedXSignal | null> => {
    const res = await verifyXPost(req);
    setReport((cur) => {
      if (!cur) return cur;
      const existing = cur.x_signals ?? [];
      return {
        ...cur,
        x_signals: [res, ...existing.filter((s) => s.signal_id !== res.signal_id)].slice(0, 24),
      };
    });
    notify({ kind: "ok", text: `Subagent verdict for ${res.extracted_model_name}: ${res.verdict}` });
    return res;
  };

  const modelById = useMemo(() => new Map((report?.models ?? []).map((m) => [m.id, m])), [report]);
  const openModel = useCallback((id: string) => {
    setDossierId(id);
  }, []);
  const closeDossier = useCallback(() => setDossierId(null), []);
  const dossierModel = dossierId ? modelById.get(dossierId) : undefined;

  const activeSchedule = schedule ?? report?.schedule ?? null;
  const nextCheck = useMemo(() => {
    const tiers = (activeSchedule?.tiers ?? []).filter((t) => t.enabled);
    if (!tiers.length) return null;
    return tiers.reduce((a, b) => (new Date(b.next_run_utc) < new Date(a.next_run_utc) ? b : a));
  }, [activeSchedule]);

  if (loadError) {
    return (
      <div className="flex min-h-screen items-center justify-center p-8">
        <div className="card max-w-md p-6 text-center">
          <AlertCircle className="mx-auto h-8 w-8 text-red-600" />
          <h1 className="mt-3 font-serif text-[20px] text-ink">Report unavailable</h1>
          <p className="mt-2 text-[13px] text-muted">
            Neither the FastAPI backend (<code className="font-mono">/api/report/latest</code>) nor the static snapshot (
            <code className="font-mono">/latest-report.json</code>) could be loaded.
          </p>
          <p className="mt-2 font-mono text-[11.5px] text-red-700">{loadError}</p>
        </div>
      </div>
    );
  }

  if (!report) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 text-muted">
        <img src="/icon.svg" alt="" className="h-10 w-10 rounded-lg" />
        <div className="flex items-center gap-2 text-[13px]">
          <Loader2 className="h-4 w-4 animate-spin" /> Loading market intelligence…
        </div>
      </div>
    );
  }

  const show = (t: Tab) => printing || tab === t;
  const viewingHistorical = selectedSnapshot !== "latest";

  return (
    <div className="min-h-screen">
      <TopBar
        report={report}
        mode={mode}
        history={history}
        selectedSnapshot={selectedSnapshot}
        onSelectSnapshot={selectSnapshot}
        scanning={scanning}
        scanElapsed={scanElapsed}
        onRunScan={() => runScan("full")}
        onExportMarkdown={exportMarkdown}
        onExportCsv={exportCsv}
        onPrint={handlePrint}
        botStatus={botStatus}
        nextCheckUtc={nextCheck?.next_run_utc ?? null}
        nextCheckName={nextCheck?.name ?? null}
      />

      <main className="mx-auto max-w-[1440px] space-y-6 px-4 py-6 sm:px-6 lg:px-8">
        {/* Print masthead */}
        <div className="print-only">
          <div className="rule mb-2 pt-1" />
          <div className="flex items-baseline justify-between">
            <div className="font-serif text-[24px] font-medium">Open-Weight AI Board Pack · {report.report_period}</div>
            <div className="text-[10px] text-muted">
              Prepared for {report.executive_summary.generated_for} · Report #{report.report_id} · {fmtDateTime(report.generated_at)}
            </div>
          </div>
        </div>

        {(viewingHistorical || snapshotLoading || mode === "static") && (
          <div
            className={`no-print flex items-start gap-2 rounded-md px-4 py-2.5 text-[12.5px] ring-1 ${
              mode === "static" ? "bg-amber-50 text-amber-900 ring-amber-200" : "bg-[#eef2f8] text-[#3e5a85] ring-[#c9d5e6]"
            }`}
          >
            {snapshotLoading ? <Loader2 className="mt-0.5 h-4 w-4 shrink-0 animate-spin" /> : <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />}
            {mode === "static" ? (
              <span>
                <strong>Static Snapshot Mode.</strong> The FastAPI backend at <code className="font-mono">/api</code> is offline, so this is the bundled{" "}
                <code className="font-mono">latest-report.json</code> from {fmtDateTime(report.generated_at)}. Live scans, snapshot history and schedule
                edits are disabled; CSV is generated in-browser.
              </span>
            ) : snapshotLoading ? (
              <span>Loading snapshot…</span>
            ) : (
              <>
                <span>
                  Viewing historical snapshot <span className="font-mono font-semibold">#{report.report_id}</span>. Exports always use the latest report.
                </span>
                <button type="button" onClick={() => selectSnapshot("latest")} className="ml-auto inline-flex shrink-0 items-center gap-1 font-semibold hover:underline">
                  <RefreshCw className="h-3.5 w-3.5" /> Back to latest
                </button>
              </>
            )}
          </div>
        )}

        <KpiStrip
          report={report}
          licenseOf={(id) => modelById.get(id)?.license_name}
          onOpenModel={openModel}
          onShowAbliterated={() => {
            setTab("overview");
            setLineageFilter("abliterated");
            window.setTimeout(() => document.getElementById("ledger")?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
          }}
        />

        {bannerVisible ? (
          <TakeawaysBanner report={report} onOpenModel={openModel} onDismiss={() => setBannerVisible(false)} />
        ) : (
          <button
            type="button"
            onClick={() => setBannerVisible(true)}
            className="no-print inline-flex items-center gap-1.5 text-[12px] font-medium text-muted hover:text-ink"
          >
            <MessageSquareText className="h-3.5 w-3.5" /> Show executive takeaways &amp; market alerts ({report.alerts.length})
          </button>
        )}

        <nav className="no-print sticky top-0 z-30 -mx-4 border-b border-hairline bg-paper/95 px-4 backdrop-blur sm:-mx-6 sm:px-6 lg:-mx-8 lg:px-8" role="tablist">
          <div className="flex gap-1 overflow-x-auto">
            {TABS.map((t) => (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={tab === t.id}
                onClick={() => setTab(t.id)}
                className={`relative shrink-0 px-4 pb-2.5 pt-3 text-left transition-colors ${tab === t.id ? "text-ink" : "text-muted hover:text-ink-2"}`}
              >
                <div className="text-[13.5px] font-semibold">{t.label}</div>
                <div className="text-[11px] font-normal text-muted">{t.sub}</div>
                {tab === t.id && <span className="absolute inset-x-3 bottom-0 h-[2px] rounded-full bg-brand" />}
              </button>
            ))}
          </div>
        </nav>

        {show("overview") && (
          <div className="space-y-6" role="tabpanel">
            <div className="grid gap-6 xl:grid-cols-[minmax(0,2.1fr)_minmax(320px,1fr)]">
              <IntelligenceScatter models={report.models} frontier={report.frontier_reference} onOpenModel={openModel} />
              <MixPanel report={report} />
            </div>
            <Ledger models={report.models} lineageFilter={lineageFilter} onLineageFilter={setLineageFilter} onOpenModel={openModel} />
            <PrintLedger models={report.models} />
          </div>
        )}

        {show("tco") && (
          <div className={`space-y-6 ${printing ? "print-break" : ""}`} role="tabpanel">
            <TokenSimulator
              key={report.report_id}
              models={report.models}
              closedRate={report.frontier_reference.closed_frontier_blended_per_1m_usd}
              defaultModelId={report.executive_summary.best_value_pick?.id ?? null}
              onOpenModel={openModel}
            />
            <TierMatrix models={report.models} onOpenModel={openModel} />
          </div>
        )}

        {show("sources") && activeSchedule && (
          <div className={`space-y-8 ${printing ? "print-break" : ""}`} role="tabpanel">
            <SourceRegistry sources={report.sources} />
            <CadencePanel
              schedule={activeSchedule}
              mode={mode}
              botStatus={botStatus}
              botLlm={report.bot_llm ?? null}
              scanning={scanning}
              onSave={saveSchedule}
              onRunTier={(t) => runScan(t)}
            />
          </div>
        )}

        {show("xradar") && (
          <div className={`space-y-6 ${printing ? "print-break" : ""}`} role="tabpanel">
            <XRadarPanel
              config={report.x_radar_config ?? null}
              signals={report.x_signals ?? []}
              mode={mode}
              onUpdateConfig={handleUpdateXConfig}
              onScanX={handleScanX}
              onVerifyPost={handleVerifyPost}
              onOpenModel={openModel}
            />
          </div>
        )}

        <footer className="border-t border-hairline pt-4 text-[11px] leading-relaxed text-faint">
          Independent sources: Epoch AI, LMArena, LiveBench; market data: OpenRouter, Hugging Face. Hardware and TCO figures are planning estimates at
          list cloud rates, not vendor quotes. Report #{report.report_id} · generated {fmtDateTime(report.generated_at)} for{" "}
          {report.executive_summary.generated_for}.
        </footer>
      </main>

      {dossierModel && <Dossier key={dossierModel.id} model={dossierModel} onClose={closeDossier} />}

      {toast && (
        <div
          role="status"
          className={`no-print fixed bottom-5 right-5 z-[60] flex max-w-md items-start gap-2 rounded-lg px-4 py-3 text-[12.5px] shadow-lg ring-1 ${
            toast.kind === "ok" ? "bg-white text-ink ring-hairline" : "bg-red-50 text-red-900 ring-red-200"
          }`}
        >
          {toast.kind === "ok" ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-brand" /> : <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />}
          <span>{toast.text}</span>
        </div>
      )}
    </div>
  );
}
