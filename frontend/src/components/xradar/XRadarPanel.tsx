import { useEffect, useMemo, useState } from "react";
import {
  ArrowUpRight,
  Bot,
  CheckCircle2,
  Flame,
  Loader2,
  Radio,
  Save,
  ShieldAlert,
  Sparkles,
  XCircle,
} from "lucide-react";
import type {
  DataMode,
  VerdictType,
  VerifiedXSignal,
  VerifyPostRequest,
  XRadarConfig,
  XRadarConfigUpdate,
} from "../../types";
import type { Tone } from "../../lib/meta";
import { fmtRelative } from "../../lib/format";
import { Pill, SectionHeader } from "../ui/Badges";

interface Props {
  config: XRadarConfig | null;
  signals: VerifiedXSignal[];
  mode: DataMode;
  onUpdateConfig: (patch: XRadarConfigUpdate) => Promise<void>;
  onScanX: () => Promise<void>;
  onVerifyPost: (req: VerifyPostRequest) => Promise<VerifiedXSignal | null>;
  onOpenModel: (id: string) => void;
}

const VERDICT_META: Record<VerdictType, Tone & { label: string; desc: string }> = {
  market_moving: {
    fg: "#065f46",
    bg: "#ecfdf5",
    dot: "#059669",
    label: "Market-Moving",
    desc: "Public weights + 3rd-party evals verified",
  },
  credible_watchlist: {
    fg: "#3e5a85",
    bg: "#eef2f8",
    dot: "#5b7ba8",
    label: "Credible Watchlist",
    desc: "Weights verified; awaiting full benchmark coverage",
  },
  unverified_early: {
    fg: "#92400e",
    bg: "#fffbeb",
    dot: "#d97706",
    label: "Unverified Early",
    desc: "Early signal; hold capital until weights/evals land",
  },
  likely_hype: {
    fg: "#991b1b",
    bg: "#fef2f2",
    dot: "#dc2626",
    label: "Likely Hype / Wrapper",
    desc: "Missing weights/evals, teaser hype, or abliterated risk",
  },
};

const MODE_LABELS: Record<XRadarConfig["active_mode"], string> = {
  x_api_v2: "Official X API v2",
  x_rss_feed: "Custom X RSS Bridges",
  public_social_radar: "Public Social Radar + X oEmbed",
  disabled: "Disabled",
};

export function XRadarPanel({
  config,
  signals,
  mode,
  onUpdateConfig,
  onScanX,
  onVerifyPost,
  onOpenModel,
}: Props) {
  const live = mode === "live";
  const [verdictFilter, setVerdictFilter] = useState<VerdictType | "all">("all");
  const [handlesText, setHandlesText] = useState(() => (config?.watched_handles ?? []).join(", "));
  const [savingCfg, setSavingCfg] = useState(false);
  const [scanningX, setScanningX] = useState(false);

  const [postUrl, setPostUrl] = useState("");
  const [postText, setPostText] = useState("");
  const [modelHint, setModelHint] = useState("");
  const [verifying, setVerifying] = useState(false);
  const [verifyError, setVerifyError] = useState<string | null>(null);

  useEffect(() => {
    if (config) setHandlesText(config.watched_handles.join(", "));
  }, [config]);

  const counts = useMemo(() => {
    const c: Record<VerdictType, number> = {
      market_moving: 0,
      credible_watchlist: 0,
      unverified_early: 0,
      likely_hype: 0,
    };
    for (const s of signals) c[s.verdict] = (c[s.verdict] ?? 0) + 1;
    return c;
  }, [signals]);

  const filtered = useMemo(
    () => (verdictFilter === "all" ? signals : signals.filter((s) => s.verdict === verdictFilter)),
    [signals, verdictFilter],
  );

  const toggleEnabled = async () => {
    if (!config || !live || savingCfg) return;
    setSavingCfg(true);
    try {
      await onUpdateConfig({ enabled: !config.enabled });
    } finally {
      setSavingCfg(false);
    }
  };

  const saveHandles = async () => {
    if (!live || savingCfg) return;
    setSavingCfg(true);
    try {
      const parsed = handlesText
        .split(",")
        .map((h) => h.trim().replace(/^@/, ""))
        .filter(Boolean);
      await onUpdateConfig({ watched_handles: parsed });
    } finally {
      setSavingCfg(false);
    }
  };

  const handleScanX = async () => {
    if (!live || scanningX) return;
    setScanningX(true);
    try {
      await onScanX();
    } finally {
      setScanningX(false);
    }
  };

  const handleVerifySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!live || verifying) return;
    if (!postUrl.trim() && !postText.trim()) return;
    setVerifying(true);
    setVerifyError(null);
    try {
      const res = await onVerifyPost({
        post_url: postUrl.trim() || null,
        post_text: postText.trim() || null,
        model_hint: modelHint.trim() || null,
      });
      if (res) {
        setPostUrl("");
        setPostText("");
        setModelHint("");
        setVerdictFilter("all");
      }
    } catch (err) {
      setVerifyError(err instanceof Error ? err.message : String(err));
    } finally {
      setVerifying(false);
    }
  };

  return (
    <div className="space-y-6">
      <section className="print-avoid">
        <SectionHeader
          eyebrow="Exhibit 9"
          title="X.com & Social Model Radar Option"
          subtitle="Opt-in monitoring of AI lab releases paired with an evidence verification subagent that separates genuine market-moving weights from hype."
          right={
            <div className="no-print flex flex-wrap items-center gap-2">
              {config && (
                <label className="inline-flex cursor-pointer items-center gap-2 rounded-md border border-hairline bg-white px-2.5 py-1.5 text-[12px] text-ink-2">
                  <span>{config.enabled ? "X.com Check Enabled" : "X.com Check Paused"}</span>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={config.enabled}
                    disabled={!live || savingCfg}
                    onClick={toggleEnabled}
                    className={`relative h-5 w-9 rounded-full transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${
                      config.enabled ? "bg-brand" : "bg-slate-300"
                    }`}
                  >
                    <span
                      className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-transform ${
                        config.enabled ? "translate-x-[18px]" : "translate-x-0.5"
                      }`}
                    />
                  </button>
                </label>
              )}
              <button
                type="button"
                onClick={handleScanX}
                disabled={!live || scanningX || config?.enabled === false}
                className="inline-flex h-8 items-center gap-1.5 rounded-md bg-brand px-3 text-[12px] font-semibold text-white hover:bg-brand-deep disabled:cursor-not-allowed disabled:bg-slate-300"
              >
                {scanningX ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Radio className="h-3.5 w-3.5" />}
                {scanningX ? "Scanning & Auditing…" : "Scan X.com & Verify"}
              </button>
            </div>
          }
        />

        <div className="grid gap-4 lg:grid-cols-2">
          {/* Left card: Configuration & Sanctioned Mode */}
          <div className="card flex flex-col p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline pb-3">
              <div>
                <div className="eyebrow">Signal Channel Configuration</div>
                <div className="mt-0.5 text-[13px] font-semibold text-ink">
                  {config ? MODE_LABELS[config.active_mode] : "Public Social Radar"}
                </div>
              </div>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                  config?.x_api_configured
                    ? "bg-brand-soft text-brand-deep"
                    : "bg-slate-100 text-ink-2 ring-1 ring-hairline"
                }`}
              >
                {config?.x_api_configured ? "X_BEARER_TOKEN active" : "Zero-key public + X oEmbed mode"}
              </span>
            </div>

            <p className="mt-2.5 text-[12px] leading-relaxed text-muted">
              Uses sanctioned X API v2 (when <code className="font-mono">X_BEARER_TOKEN</code> is set in <code className="font-mono">.env</code>),
              optional RSS bridges, or zero-key public launch radar + official <code className="font-mono">publish.twitter.com/oembed</code>. Never scrapes or bypasses auth gates.
            </p>

            <label className="mt-3 block text-[11.5px] font-semibold text-ink" htmlFor="watched-handles-input">
              Watched X.com Handles (comma-separated)
            </label>
            <div className="mt-1.5 flex gap-2">
              <input
                id="watched-handles-input"
                type="text"
                value={handlesText}
                onChange={(e) => setHandlesText(e.target.value)}
                disabled={!live || savingCfg}
                className="h-8 min-w-0 flex-1 rounded-md border border-hairline bg-white px-2.5 font-mono text-[11.5px] text-ink focus:outline-none focus:ring-2 focus:ring-brand/25 disabled:bg-slate-50"
              />
              <button
                type="button"
                onClick={saveHandles}
                disabled={!live || savingCfg}
                className="inline-flex h-8 items-center gap-1 rounded-md border border-hairline bg-white px-2.5 text-[12px] font-medium text-ink-2 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Save className="h-3.5 w-3.5" /> Save
              </button>
            </div>
          </div>

          {/* Right card: Manual X.com Post Hype vs Market-Moving Verifier */}
          <form onSubmit={handleVerifySubmit} className="card flex flex-col p-4">
            <div className="flex items-center justify-between gap-2 border-b border-hairline pb-3">
              <div>
                <div className="eyebrow flex items-center gap-1.5">
                  <Bot className="h-3.5 w-3.5 text-brand" /> On-Demand Verification Subagent
                </div>
                <div className="mt-0.5 text-[13px] font-semibold text-ink">
                  Check Any X.com Post or Rumored Model
                </div>
              </div>
              <span className="text-[11px] text-muted">5-point evidence audit</span>
            </div>

            <div className="mt-3 grid gap-2.5 sm:grid-cols-2">
              <input
                type="url"
                value={postUrl}
                onChange={(e) => setPostUrl(e.target.value)}
                disabled={!live || verifying}
                placeholder="https://x.com/org/status/..."
                className="h-8 rounded-md border border-hairline bg-white px-2.5 text-[12px] text-ink placeholder:text-faint focus:outline-none focus:ring-2 focus:ring-brand/25 disabled:bg-slate-50"
              />
              <input
                type="text"
                value={modelHint}
                onChange={(e) => setModelHint(e.target.value)}
                disabled={!live || verifying}
                placeholder="Model hint (optional, e.g. DeepSeek-V4.1)"
                className="h-8 rounded-md border border-hairline bg-white px-2.5 text-[12px] text-ink placeholder:text-faint focus:outline-none focus:ring-2 focus:ring-brand/25 disabled:bg-slate-50"
              />
            </div>
            <textarea
              rows={2}
              value={postText}
              onChange={(e) => setPostText(e.target.value)}
              disabled={!live || verifying}
              placeholder="Paste tweet / X claim text (recommended if post is behind login or unlisted in public oEmbed)..."
              className="mt-2 rounded-md border border-hairline bg-white p-2.5 text-[12px] text-ink placeholder:text-faint focus:outline-none focus:ring-2 focus:ring-brand/25 disabled:bg-slate-50"
            />
            {verifyError && <p className="mt-1.5 text-[11.5px] text-red-700">{verifyError}</p>}
            <div className="mt-2.5 flex items-center justify-between gap-3">
              <span className="text-[11px] text-muted">
                Cross-checks Hugging Face weights, Epoch/LMArena/LiveBench scores, lineage &amp; hype markers.
              </span>
              <button
                type="submit"
                disabled={!live || verifying || (!postUrl.trim() && !postText.trim())}
                className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-md bg-ink px-3 text-[12px] font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-300"
              >
                {verifying ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                Run Verification Subagent
              </button>
            </div>
          </form>
        </div>
      </section>

      <section className="print-avoid">
        <SectionHeader
          eyebrow="Exhibit 10"
          title="Subagent Hype vs. Market-Moving Feed"
          subtitle="Every social signal is scored for real market impact (0–100) vs. social hype risk (0–100) with auditable provenance checks."
          right={
            <div className="no-print flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() => setVerdictFilter("all")}
                className={`rounded-full px-2.5 py-1 text-[11.5px] font-medium ${
                  verdictFilter === "all"
                    ? "bg-ink text-white"
                    : "border border-hairline bg-white text-ink-2 hover:bg-slate-50"
                }`}
              >
                All <span className="tnum opacity-75">{signals.length}</span>
              </button>
              {(["market_moving", "credible_watchlist", "unverified_early", "likely_hype"] as const).map((v) => {
                const vm = VERDICT_META[v];
                const active = verdictFilter === v;
                return (
                  <button
                    key={v}
                    type="button"
                    onClick={() => setVerdictFilter(v)}
                    className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11.5px] font-medium ${
                      active ? "ring-2 ring-ink/30" : "border border-hairline bg-white hover:bg-slate-50"
                    }`}
                    style={active ? { color: vm.fg, background: vm.bg } : undefined}
                  >
                    <span className="h-1.5 w-1.5 rounded-full" style={{ background: vm.dot }} />
                    {vm.label} <span className="tnum opacity-75">{counts[v]}</span>
                  </button>
                );
              })}
            </div>
          }
        />

        {filtered.length === 0 ? (
          <div className="card p-8 text-center text-[13px] text-muted">
            No social/X.com signals match this filter yet. Click <strong>Scan X.com &amp; Verify</strong> or submit a post above.
          </div>
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            {filtered.map((sig) => {
              const vm = VERDICT_META[sig.verdict];
              return (
                <article key={sig.signal_id} className="card flex flex-col p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2 border-b border-hairline pb-3">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <Pill tone={vm} title={vm.desc}>
                          {vm.label}
                        </Pill>
                        <span className="rounded bg-paper px-1.5 py-[1px] font-mono text-[10.5px] text-muted ring-1 ring-hairline">
                          {sig.channel}
                        </span>
                        <span className="text-[11px] text-muted">confidence: {sig.confidence}</span>
                      </div>
                      <h3 className="mt-1.5 font-serif text-[17.5px] font-medium leading-tight text-ink">
                        {sig.extracted_model_name}
                      </h3>
                      <div className="mt-0.5 text-[11.5px] text-muted">
                        {sig.source_label} · @{sig.author_handle}
                        {sig.posted_at ? ` · ${fmtRelative(sig.posted_at)}` : ""}
                      </div>
                    </div>

                    <div className="flex shrink-0 gap-3 text-right">
                      <div>
                        <div className="text-[10px] uppercase tracking-wider text-muted">Impact</div>
                        <div className="tnum font-serif text-[19px] font-semibold text-brand-deep">
                          {sig.market_impact_score}
                        </div>
                      </div>
                      <div>
                        <div className="text-[10px] uppercase tracking-wider text-muted">Hype Risk</div>
                        <div
                          className={`tnum font-serif text-[19px] font-semibold ${
                            sig.hype_risk_score >= 60 ? "text-red-700" : "text-ink-2"
                          }`}
                        >
                          {sig.hype_risk_score}
                        </div>
                      </div>
                    </div>
                  </div>

                  <p className="mt-2.5 text-[12px] italic leading-snug text-muted">“{sig.post_text}”</p>

                  <div className="mt-3 rounded-md bg-paper p-2.5 text-[12px] leading-relaxed text-ink-2 ring-1 ring-hairline">
                    <div className="mb-0.5 flex items-center gap-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-ink">
                      {sig.verdict === "likely_hype" ? (
                        <Flame className="h-3.5 w-3.5 text-red-600" />
                      ) : (
                        <Bot className="h-3.5 w-3.5 text-brand" />
                      )}
                      {sig.verified_by}
                    </div>
                    <p>{sig.subagent_rationale}</p>
                    <p className="mt-1 font-semibold text-ink">CFO Action: {sig.cfo_action}</p>
                  </div>

                  <ul className="mt-3 space-y-1.5">
                    {sig.checks.map((chk) => (
                      <li key={chk.key} className="flex items-start gap-2 text-[11.5px] leading-snug">
                        {chk.passed ? (
                          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand" />
                        ) : (
                          <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-600" />
                        )}
                        <div className="min-w-0 flex-1">
                          <span className="font-semibold text-ink">{chk.label}</span>{" "}
                          <span className="tnum text-muted">
                            ({chk.score}/{chk.max_score})
                          </span>
                          <span className="text-ink-2"> — {chk.evidence}</span>
                        </div>
                      </li>
                    ))}
                  </ul>

                  {sig.red_flags.length > 0 && (
                    <div className="mt-3 rounded-md bg-red-50 p-2.5 text-[11.5px] text-red-900 ring-1 ring-red-200">
                      <div className="mb-1 flex items-center gap-1 font-semibold">
                        <ShieldAlert className="h-3.5 w-3.5 text-red-700" /> Subagent Red Flags
                      </div>
                      <ul className="list-disc space-y-0.5 pl-4">
                        {sig.red_flags.map((rf, idx) => (
                          <li key={idx}>{rf}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <div className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-hairline pt-3 text-[11.5px]">
                    <div className="flex flex-wrap gap-3">
                      <a
                        href={sig.post_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-0.5 font-medium text-brand-deep hover:underline"
                      >
                        Source post <ArrowUpRight className="h-3 w-3" />
                      </a>
                      {sig.matched_hf_id && (
                        <a
                          href={`https://huggingface.co/${sig.matched_hf_id}`}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-0.5 font-mono text-[11px] text-ink-2 hover:text-brand-deep hover:underline"
                        >
                          {sig.matched_hf_id} <ArrowUpRight className="h-3 w-3" />
                        </a>
                      )}
                    </div>
                    {sig.matched_catalog_model_id && (
                      <button
                        type="button"
                        onClick={() => onOpenModel(sig.matched_catalog_model_id!)}
                        className="font-semibold text-brand-deep hover:underline"
                      >
                        Open Model Dossier →
                      </button>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
