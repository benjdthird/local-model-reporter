import { useEffect, useMemo, useState } from "react";
import { Cpu, Loader2, Play, Save, Send, Zap } from "lucide-react";
import type {
  BotAskResponse,
  BotLlmInfo,
  BotStatusResponse,
  DataMode,
  RefreshTier,
  ScheduleConfig,
  ScheduleTierPatch,
} from "../../types";
import { askBotAnalyst } from "../../api";
import { fmtDateTime, fmtRelative } from "../../lib/format";
import { SectionHeader } from "../ui/Badges";

interface Props {
  schedule: ScheduleConfig;
  mode: DataMode;
  botStatus: BotStatusResponse | null;
  botLlm: BotLlmInfo | null;
  scanning: boolean;
  onSave: (patches: ScheduleTierPatch[]) => Promise<void>;
  onRunTier: (tier: RefreshTier) => void;
}

const RUNNABLE: Record<string, RefreshTier> = {
  daily_radar: "radar",
  twice_weekly_benchmarks: "benchmarks",
  weekly_cfo_digest: "full",
};

type Draft = Record<string, { enabled: boolean; interval_hours: number }>;

const toDraft = (s: ScheduleConfig): Draft =>
  Object.fromEntries(s.tiers.map((t) => [t.id, { enabled: t.enabled, interval_hours: t.interval_hours }]));

export function CadencePanel({ schedule, mode, botStatus, botLlm, scanning, onSave, onRunTier }: Props) {
  const [draft, setDraft] = useState<Draft>(() => toDraft(schedule));
  const [saving, setSaving] = useState(false);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [qaResult, setQaResult] = useState<BotAskResponse | null>(null);
  const [qaError, setQaError] = useState<string | null>(null);
  const live = mode === "live";
  const activeLlm = botStatus?.bot_llm ?? botLlm ?? null;

  const submitQuestion = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = question.trim();
    if (!q || !live || asking) return;
    setAsking(true);
    setQaError(null);
    try {
      const res = await askBotAnalyst(q);
      setQaResult(res);
    } catch (err) {
      setQaError(err instanceof Error ? err.message : String(err));
    } finally {
      setAsking(false);
    }
  };

  useEffect(() => setDraft(toDraft(schedule)), [schedule]);

  const patches = useMemo<ScheduleTierPatch[]>(
    () =>
      schedule.tiers
        .filter((t) => draft[t.id] && (draft[t.id].enabled !== t.enabled || draft[t.id].interval_hours !== t.interval_hours))
        .map((t) => {
          const d = draft[t.id];
          const patch: ScheduleTierPatch = { id: t.id };
          if (d.enabled !== t.enabled) patch.enabled = d.enabled;
          if (d.interval_hours !== t.interval_hours) patch.interval_hours = d.interval_hours;
          return patch;
        }),
    [draft, schedule],
  );
  const invalid = Object.values(draft).some((d) => !Number.isInteger(d.interval_hours) || d.interval_hours < 1 || d.interval_hours > 720);

  const save = async () => {
    setSaving(true);
    try {
      await onSave(patches);
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="print-avoid">
      <SectionHeader
        eyebrow="Exhibit 7"
        title="Market Monitoring Cadence"
        subtitle={schedule.recommended_strategy_summary}
        right={
          <div className="no-print flex items-center gap-2">
            {!live && <span className="text-[11.5px] font-medium text-amber-800">Read-only in Static Snapshot Mode</span>}
            {patches.length > 0 && (
              <button
                type="button"
                onClick={() => setDraft(toDraft(schedule))}
                className="h-8 rounded-md px-2.5 text-[12px] font-medium text-muted hover:text-ink"
              >
                Discard
              </button>
            )}
            <button
              type="button"
              onClick={save}
              disabled={!live || patches.length === 0 || invalid || saving}
              title="PUT /api/schedule"
              className="inline-flex h-8 items-center gap-1.5 rounded-md bg-ink px-3 text-[12px] font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
              Save schedule{patches.length ? ` (${patches.length})` : ""}
            </button>
          </div>
        }
      />

      {botStatus && (
        <div className="mb-4 flex flex-wrap gap-x-6 gap-y-1 rounded-md border border-hairline bg-white px-4 py-2.5 text-[12px] text-muted">
          <span>
            Scheduler{" "}
            <span className={`font-semibold ${botStatus.scheduler_active ? "text-brand-deep" : "text-red-700"}`}>
              {botStatus.scheduler_active ? "active" : "inactive"}
            </span>
          </span>
          <span>
            Last scan finished <span className="tnum text-ink-2">{fmtDateTime(botStatus.last_scan_finished_at)}</span>
          </span>
          <span>
            Last report <span className="font-mono text-ink-2">{botStatus.last_report_id ?? "—"}</span>
          </span>
          {botStatus.last_error && <span className="text-red-700">Last error: {botStatus.last_error}</span>}
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {schedule.tiers.map((t) => {
          const d = draft[t.id] ?? { enabled: t.enabled, interval_hours: t.interval_hours };
          const dirty = d.enabled !== t.enabled || d.interval_hours !== t.interval_hours;
          const runTier = RUNNABLE[t.id];
          return (
            <article key={t.id} className={`card flex flex-col p-4 ${dirty ? "ring-2 ring-amber-300" : ""} ${d.enabled ? "" : "bg-slate-50"}`}>
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <h3 className="font-serif text-[16.5px] font-medium leading-tight text-ink">{t.name}</h3>
                  <div className="mt-0.5 text-[12px] text-ink-2">{t.cadence_label}</div>
                </div>
                <label className="no-print inline-flex shrink-0 cursor-pointer items-center gap-2 text-[11.5px] text-muted">
                  <span>{d.enabled ? "Enabled" : "Paused"}</span>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={d.enabled}
                    disabled={!live}
                    onClick={() => setDraft((p) => ({ ...p, [t.id]: { ...d, enabled: !d.enabled } }))}
                    className={`relative h-5 w-9 rounded-full transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${d.enabled ? "bg-brand" : "bg-slate-300"}`}
                  >
                    <span
                      className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-transform ${d.enabled ? "translate-x-[18px]" : "translate-x-0.5"}`}
                    />
                  </button>
                </label>
              </div>

              <p className="mt-2.5 text-[12.5px] leading-snug text-ink">{t.purpose}</p>
              <p className="mt-1.5 text-[12px] leading-relaxed text-muted">{t.rationale}</p>

              <div className="mt-3 flex flex-wrap gap-1">
                {t.sources.map((s) => (
                  <span key={s} className="rounded-[4px] border border-hairline bg-paper px-1.5 py-[1px] text-[10.5px] text-ink-2">
                    {s}
                  </span>
                ))}
              </div>

              <dl className="mt-auto grid grid-cols-[auto_1fr] items-center gap-x-4 gap-y-1.5 border-t border-hairline pt-3 text-[11.5px]">
                <dt className="text-muted">Cron</dt>
                <dd className="font-mono text-[11.5px] text-ink">{t.cron_expression}</dd>
                <dt className="text-muted">Interval</dt>
                <dd className="flex items-center gap-1.5">
                  <input
                    type="number"
                    min={1}
                    max={720}
                    step={1}
                    value={d.interval_hours}
                    disabled={!live}
                    onChange={(e) => setDraft((p) => ({ ...p, [t.id]: { ...d, interval_hours: Number(e.target.value) } }))}
                    className="tnum h-7 w-20 rounded-md border border-hairline bg-white px-2 text-[12px] focus:outline-none focus:ring-2 focus:ring-brand/20 disabled:bg-slate-50 aria-[invalid=true]:border-red-400"
                    aria-invalid={!Number.isInteger(d.interval_hours) || d.interval_hours < 1 || d.interval_hours > 720}
                    aria-label={`${t.name} interval hours`}
                  />
                  <span className="text-muted">hours (1–720)</span>
                </dd>
                <dt className="text-muted">Last run</dt>
                <dd className="tnum text-ink-2">
                  {t.last_run_utc ? `${fmtDateTime(t.last_run_utc)} · ${fmtRelative(t.last_run_utc)}` : "Never"}
                </dd>
                <dt className="text-muted">Next run</dt>
                <dd className="tnum font-medium text-ink">
                  {fmtDateTime(t.next_run_utc)} · {fmtRelative(t.next_run_utc)}
                </dd>
              </dl>
              {runTier && (
                <button
                  type="button"
                  onClick={() => onRunTier(runTier)}
                  disabled={!live || scanning}
                  className="no-print mt-3 inline-flex items-center gap-1 self-start text-[11.5px] font-medium text-brand-deep hover:underline disabled:cursor-not-allowed disabled:text-faint disabled:no-underline"
                  title={`POST /api/bot/refresh?tier=${runTier}`}
                >
                  <Play className="h-3 w-3" /> Run this tier now
                </button>
              )}
            </article>
          );
        })}
      </div>

      <div className="card mt-4 p-4">
        <div className="eyebrow mb-2 flex items-center gap-1.5">
          <Zap className="h-3.5 w-3.5 text-amber-600" /> Flash alert rules · fire outside the cadence
        </div>
        <ul className="space-y-1.5">
          {schedule.flash_alert_rules.map((r, i) => (
            <li key={i} className="flex gap-2.5 text-[12.5px] leading-snug text-ink-2">
              <span className="tnum font-serif font-semibold text-amber-700">{i + 1}.</span>
              {r}
            </li>
          ))}
        </ul>
        <div className="mt-3 text-[11px] text-faint tnum">Schedule last updated {fmtDateTime(schedule.updated_at)}</div>
      </div>

      {activeLlm && (
        <div className="card mt-6 p-5">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-hairline pb-3">
            <div>
              <div className="eyebrow flex items-center gap-1.5">
                <Cpu className="h-3.5 w-3.5 text-brand" /> Exhibit 8 · Local Bot Runtime
              </div>
              <h3 className="mt-1 font-serif text-[18px] font-medium text-ink">{activeLlm.model_name}</h3>
              <p className="mt-0.5 text-[12px] text-muted">{activeLlm.architecture}</p>
            </div>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                activeLlm.status === "live_local_llm"
                  ? "bg-brand-soft text-brand-deep"
                  : "bg-amber-50 text-amber-800 ring-1 ring-amber-200"
              }`}
            >
              {activeLlm.status === "live_local_llm" ? "Live 24GB Local LLM" : `Standby (${activeLlm.status})`}
            </span>
          </div>

          <dl className="mt-3 grid gap-x-6 gap-y-2 text-[12px] sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <dt className="text-muted">Hugging Face Repo</dt>
              <dd className="mt-0.5 font-mono text-[11px] text-ink">{activeLlm.hf_repo}</dd>
            </div>
            <div>
              <dt className="text-muted">Target VRAM / License</dt>
              <dd className="mt-0.5 font-medium text-ink">
                {activeLlm.vram_target_gb} GB VRAM · {activeLlm.license_name}
              </dd>
            </div>
            <div>
              <dt className="text-muted">OpenAI Endpoint</dt>
              <dd className="mt-0.5 font-mono text-[11px] text-ink">{activeLlm.endpoint_url}</dd>
            </div>
            <div>
              <dt className="text-muted">24GB Launch Script</dt>
              <dd className="mt-0.5 font-mono text-[11px] text-ink">scripts/start-nemotron-bolt-24gb.ps1</dd>
            </div>
          </dl>

          {activeLlm.fallback_reason && (
            <p className="mt-3 rounded-md bg-paper px-3 py-2 text-[11.5px] text-ink-2 ring-1 ring-hairline">
              {activeLlm.fallback_reason}
            </p>
          )}

          <form onSubmit={submitQuestion} className="no-print mt-4 border-t border-hairline pt-4">
            <label htmlFor="cfo-ask-input" className="block text-[12px] font-semibold text-ink">
              Ask CFO Analyst (powered by Nemotron 3.5 Bolt 74B-A9B 24GB)
            </label>
            <div className="mt-2 flex flex-wrap gap-2">
              <input
                id="cfo-ask-input"
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                disabled={!live || asking}
                placeholder={
                  live
                    ? "e.g. Which permissive native model fits 1x H200 and beats closed API at 1B tokens/mo?"
                    : "Requires live FastAPI backend (/api/bot/ask)"
                }
                className="h-9 min-w-[260px] flex-1 rounded-md border border-hairline bg-white px-3 text-[12.5px] text-ink placeholder:text-faint focus:outline-none focus:ring-2 focus:ring-brand/25 disabled:bg-slate-50"
              />
              <button
                type="submit"
                disabled={!live || asking || question.trim().length < 3}
                className="inline-flex h-9 items-center gap-1.5 rounded-md bg-brand px-3.5 text-[12px] font-semibold text-white hover:bg-brand-deep disabled:cursor-not-allowed disabled:bg-slate-300"
              >
                {asking ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                Ask Analyst
              </button>
            </div>
            {qaError && <p className="mt-2 text-[12px] text-red-700">{qaError}</p>}
            {qaResult && (
              <div className="mt-3 rounded-md border border-hairline bg-paper p-3.5 text-[12.5px] leading-relaxed text-ink-2">
                <div className="mb-1 flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted">
                  <span className="font-semibold text-ink">{qaResult.model_name}</span>
                  <span>
                    {qaResult.status}
                    {qaResult.latency_ms !== null ? ` · ${qaResult.latency_ms}ms` : ""}
                  </span>
                </div>
                <p className="whitespace-pre-line">{qaResult.answer}</p>
              </div>
            )}
          </form>
        </div>
      )}
    </section>
  );
}
