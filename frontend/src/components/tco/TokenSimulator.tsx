import { useMemo, useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ModelRecord } from "../../types";
import { LINEAGE_META } from "../../lib/meta";
import { DASH, fmtNum, fmtRate, fmtTokensM, fmtUsd, fmtUsdCompact } from "../../lib/format";
import {
  OWNED_ASSUMPTIONS,
  VOLUME_MAX_M,
  VOLUME_MIN_M,
  breakEven,
  costProfile,
  costsAt,
  logSpace,
  sliderToVolume,
  volumeToSlider,
} from "../../lib/tco";
import { Segmented, SectionHeader } from "../ui/Badges";

export const SERIES = {
  cloud: { label: "(a) Self-hosted dedicated cloud GPU", short: "Cloud GPU", color: "#059669" },
  owned: { label: "(b) Owned hardware · 36-mo CapEx + power", short: "Owned 36-mo", color: "#b45309" },
  openrouter: { label: "(c) Managed OpenRouter open-weight API", short: "OpenRouter API", color: "#4f6d9a" },
  closed: { label: "(d) Closed frontier API", short: "Closed frontier", color: "#0f172a" },
} as const;
type SeriesKey = keyof typeof SERIES;

const TICKS = [10, 25, 50, 100, 250, 500, 1000, 2500, 5000];

function CostTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  label?: number | string;
  payload?: ReadonlyArray<{ dataKey?: unknown; value?: unknown; color?: string }>;
}) {
  if (!active || !payload?.length) return null;
  const rows = payload
    .filter((p) => typeof p.value === "number")
    .sort((a, b) => (a.value as number) - (b.value as number));
  return (
    <div className="rounded-lg border border-hairline bg-white p-3 text-[12px] shadow-lg">
      <div className="mb-1.5 font-semibold text-ink tnum">{fmtTokensM(Number(label))} tokens / month</div>
      {rows.map((r, i) => {
        const key = String(r.dataKey) as SeriesKey;
        return (
          <div key={key} className="flex items-center justify-between gap-6">
            <span className="flex items-center gap-1.5 text-ink-2">
              <span className="h-2 w-2 rounded-full" style={{ background: SERIES[key]?.color }} />
              {SERIES[key]?.short}
              {i === 0 && <span className="rounded bg-brand-soft px-1 text-[10px] font-semibold text-brand-deep">lowest</span>}
            </span>
            <span className="tnum font-medium text-ink">{fmtUsd(r.value as number)}</span>
          </div>
        );
      })}
    </div>
  );
}

export function TokenSimulator({
  models,
  closedRate,
  defaultModelId,
  onOpenModel,
}: {
  models: ModelRecord[];
  closedRate: number;
  defaultModelId: string | null;
  onOpenModel: (id: string) => void;
}) {
  const candidates = useMemo(
    () =>
      models
        .filter((m) => m.hardware.options.length > 0)
        .sort((a, b) => (b.composite_intelligence_score ?? -1) - (a.composite_intelligence_score ?? -1)),
    [models],
  );
  const [modelId, setModelId] = useState<string>(() =>
    defaultModelId && candidates.some((m) => m.id === defaultModelId) ? defaultModelId : (candidates[0]?.id ?? ""),
  );
  const [pos, setPos] = useState(volumeToSlider(500));
  const [yScale, setYScale] = useState<"linear" | "log">("log");
  const volume = sliderToVolume(pos);

  const model = candidates.find((m) => m.id === modelId) ?? candidates[0];
  const profile = useMemo(() => (model ? costProfile(model, closedRate) : null), [model, closedRate]);

  const data = useMemo(() => {
    if (!profile) return [];
    return logSpace(VOLUME_MIN_M, VOLUME_MAX_M, 90).map((v) => {
      const c = costsAt(profile, v);
      return { v, cloud: c.cloud, owned: c.owned, openrouter: c.openrouter, closed: c.closed };
    });
  }, [profile]);

  if (!model || !profile) {
    return (
      <section className="card p-5">
        <p className="text-muted">No models with hardware sizing are available.</p>
      </section>
    );
  }

  const now = costsAt(profile, volume);
  const options = (Object.keys(SERIES) as SeriesKey[])
    .map((k) => ({ key: k, monthly: now[k] }))
    .filter((o): o is { key: SeriesKey; monthly: number } => o.monthly !== null);
  const cheapest = options.reduce((a, b) => (b.monthly < a.monthly ? b : a), options[0]);

  const be = [
    { label: "Cloud GPU vs. Closed frontier", v: breakEven(profile.cloudMonthly, profile.closedRate), color: SERIES.cloud.color },
    { label: "Cloud GPU vs. OpenRouter", v: breakEven(profile.cloudMonthly, profile.openRouterRate), color: SERIES.openrouter.color },
    { label: "Owned 36-mo vs. Closed frontier", v: breakEven(profile.ownedMonthly, profile.closedRate), color: SERIES.owned.color },
    { label: "Owned 36-mo vs. OpenRouter", v: breakEven(profile.ownedMonthly, profile.openRouterRate), color: SERIES.owned.color },
  ];
  const inRange = (v: number | null): v is number => v !== null && v >= VOLUME_MIN_M && v <= VOLUME_MAX_M;
  const savingsVsClosed = cheapest ? (now.closed - cheapest.monthly) * 12 : 0;

  return (
    <section className="card p-5 print-avoid">
      <SectionHeader
        eyebrow="Exhibit 4"
        title="Enterprise Monthly Token Volume Simulator"
        subtitle="Build-vs-Buy cost curves for one model across four procurement paths. Self-hosting is a flat monthly cost; APIs scale linearly with volume — the crossover is the break-even."
        right={
          <div className="no-print flex items-center gap-2">
            <span className="text-[11.5px] text-muted">Cost axis</span>
            <Segmented
              value={yScale}
              onChange={setYScale}
              size="xs"
              options={[
                { value: "log", label: "Log" },
                { value: "linear", label: "Linear" },
              ]}
            />
          </div>
        }
      />

      <div className="grid gap-5 lg:grid-cols-[320px_1fr]">
        <div className="space-y-4">
          <label className="block">
            <span className="eyebrow mb-1.5 block">Model</span>
            <select
              value={model.id}
              onChange={(e) => setModelId(e.target.value)}
              className="h-9 w-full rounded-md border border-hairline bg-white px-2 text-[12.5px] text-ink focus:outline-none focus:ring-2 focus:ring-brand/20"
            >
              {candidates.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.display_name} · {m.composite_intelligence_score !== null ? fmtNum(m.composite_intelligence_score) : "n/s"} ·{" "}
                  {LINEAGE_META[m.lineage.lineage_type].label}
                </option>
              ))}
            </select>
            <button type="button" onClick={() => onOpenModel(model.id)} className="mt-1 text-[11.5px] font-medium text-brand-deep hover:underline">
              Open dossier →
            </button>
          </label>

          <div>
            <div className="mb-1.5 flex items-baseline justify-between">
              <span className="eyebrow">Monthly token volume</span>
              <span className="tnum font-serif text-[22px] font-medium text-ink">{fmtTokensM(volume)}</span>
            </div>
            <input
              type="range"
              min={0}
              max={1000}
              value={pos}
              onChange={(e) => setPos(Number(e.target.value))}
              className="slider w-full"
              aria-label="Monthly token volume"
              aria-valuetext={`${fmtTokensM(volume)} tokens per month`}
            />
            <div className="mt-1 flex justify-between text-[10.5px] text-muted tnum">
              <span>10M</span>
              <span>100M</span>
              <span>1B</span>
              <span>5B</span>
            </div>
          </div>

          <ul className="divide-y divide-hairline rounded-md border border-hairline">
            {(Object.keys(SERIES) as SeriesKey[]).map((k) => {
              const m = now[k];
              const best = cheapest?.key === k;
              return (
                <li key={k} className={`flex items-center justify-between gap-3 px-3 py-2 ${best ? "bg-brand-soft/60" : ""}`}>
                  <span className="flex min-w-0 items-center gap-2 text-[12px] text-ink-2">
                    <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: SERIES[k].color }} />
                    <span className="truncate">{SERIES[k].short}</span>
                    {best && <span className="rounded bg-brand px-1 text-[9.5px] font-bold uppercase tracking-wider text-white">Lowest</span>}
                  </span>
                  <span className="text-right">
                    <span className="tnum block text-[13px] font-semibold text-ink">{m === null ? "Not listed" : `${fmtUsd(m)}/mo`}</span>
                    {m !== null && <span className="tnum block text-[10.5px] text-muted">{fmtUsdCompact(m * 12)}/yr</span>}
                  </span>
                </li>
              );
            })}
          </ul>
          {cheapest && cheapest.key !== "closed" && (
            <p className="rounded-md bg-paper p-3 text-[12px] leading-snug text-ink-2">
              At <span className="tnum font-semibold">{fmtTokensM(volume)}</span>/mo, <span className="font-semibold">{SERIES[cheapest.key].short}</span> saves{" "}
              <span className="tnum font-semibold text-brand-deep">{fmtUsd(savingsVsClosed)}</span> per year versus the closed frontier API.
            </p>
          )}
        </div>

        <div>
          <div className="h-[380px]">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data} margin={{ top: 12, right: 20, bottom: 20, left: 8 }}>
                <CartesianGrid stroke="#eef2f6" />
                <XAxis
                  dataKey="v"
                  type="number"
                  scale="log"
                  domain={[VOLUME_MIN_M, VOLUME_MAX_M]}
                  ticks={TICKS}
                  tickFormatter={(v: number) => fmtTokensM(v)}
                  tick={{ fontSize: 11, fill: "#64748b" }}
                  tickLine={false}
                  axisLine={{ stroke: "#cbd5e1" }}
                  label={{ value: "Tokens per month (log scale)", position: "insideBottom", offset: -10, style: { fontSize: 11, fill: "#64748b" } }}
                />
                <YAxis
                  scale={yScale}
                  domain={yScale === "log" ? ["auto", "auto"] : [0, "auto"]}
                  allowDataOverflow={false}
                  tickFormatter={(v: number) => fmtUsdCompact(v)}
                  tick={{ fontSize: 11, fill: "#64748b" }}
                  tickLine={false}
                  axisLine={{ stroke: "#cbd5e1" }}
                  width={56}
                />
                <Tooltip content={<CostTooltip />} isAnimationActive={false} />
                <Legend
                  verticalAlign="top"
                  height={28}
                  iconType="plainline"
                  wrapperStyle={{ fontSize: 11.5 }}
                  formatter={(v: string) => <span className="text-ink-2">{SERIES[v as SeriesKey]?.short ?? v}</span>}
                />
                {be.map((b) =>
                  inRange(b.v) ? (
                    <ReferenceLine key={b.label} x={b.v} stroke={b.color} strokeOpacity={0.45} strokeDasharray="2 3" />
                  ) : null,
                )}
                <ReferenceLine
                  x={volume}
                  stroke="#0f172a"
                  strokeOpacity={0.6}
                  label={{ value: fmtTokensM(volume), position: "top", fontSize: 10.5, fill: "#0f172a" }}
                />
                {(Object.keys(SERIES) as SeriesKey[]).map((k) =>
                  data.some((d) => d[k] !== null) ? (
                    <Line
                      key={k}
                      dataKey={k}
                      name={k}
                      type="linear"
                      stroke={SERIES[k].color}
                      strokeWidth={k === "closed" ? 2 : 2.25}
                      strokeDasharray={k === "closed" ? "6 4" : k === "owned" ? "1 0" : undefined}
                      dot={false}
                      isAnimationActive={false}
                      connectNulls={false}
                    />
                  ) : null,
                )}
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
            {be.map((b) => (
              <div key={b.label} className="rounded-md border border-hairline p-2.5">
                <div className="flex items-center gap-1.5 text-[11px] text-muted">
                  <span className="h-2 w-2 rounded-full" style={{ background: b.color }} />
                  {b.label}
                </div>
                <div className="tnum mt-0.5 text-[15px] font-semibold text-ink">
                  {b.v === null ? DASH : `${fmtTokensM(b.v)} /mo`}
                </div>
                <div className="text-[10.5px] text-muted">
                  {b.v === null ? "No API price listed" : b.v > VOLUME_MAX_M ? "Beyond simulator range" : volume >= b.v ? "Self-host wins at this volume" : "API cheaper at this volume"}
                </div>
              </div>
            ))}
          </div>

          <p className="mt-3 text-[11px] leading-snug text-faint">
            {model.display_name}: {profile.option?.recommended_hardware} at {profile.option?.precision}. OpenRouter blended{" "}
            {fmtRate(profile.openRouterRate)}/1M (75% prompt / 25% completion); closed frontier blended {fmtRate(profile.closedRate)}/1M. Owned
            hardware: CapEx ÷ {OWNED_ASSUMPTIONS.amortizationMonths} months + {profile.option?.est_power_kw} kW × PUE {OWNED_ASSUMPTIONS.pue} × $
            {OWNED_ASSUMPTIONS.powerUsdPerKwh}/kWh ({fmtUsd(profile.ownedPowerMonthly)}/mo power). Self-host curves assume one replica is sufficient
            for the volume shown; excludes staff, networking and storage.
          </p>
        </div>
      </div>
    </section>
  );
}
