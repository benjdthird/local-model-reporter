import { useMemo, useState } from "react";
import {
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import type { FrontierReference, LineageType, ModelRecord } from "../../types";
import { LICENSE_META, LINEAGE_META, LINEAGE_ORDER, TIER_META, prodOption } from "../../lib/meta";
import { fmtParams, fmtUsd, fmtUsdCompact } from "../../lib/format";
import { Segmented, SectionHeader } from "../ui/Badges";

interface Point {
  id: string;
  x: number;
  y: number;
  name: string;
  org: string;
  lineage: LineageType;
  params: string;
  license: string;
  licenseTier: string;
  hardware: string;
  tier: string;
  precision: string;
  opex: number;
  capex: number;
}

type XMetric = "opex" | "capex";
type Scale = "log" | "linear";

function ScatterTooltip({ active, payload }: { active?: boolean; payload?: ReadonlyArray<{ payload?: Point }> }) {
  const p = active ? payload?.[0]?.payload : undefined;
  if (!p) return null;
  const lin = LINEAGE_META[p.lineage];
  return (
    <div className="w-[300px] rounded-lg border border-hairline bg-white p-3 text-[12px] shadow-lg">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="truncate font-serif text-[15px] font-medium leading-tight text-ink">{p.name}</div>
          <div className="truncate text-[11.5px] text-muted">{p.org}</div>
        </div>
        <div className="text-right">
          <div className="tnum font-serif text-[20px] font-semibold leading-none text-ink">{p.y.toFixed(1)}</div>
          <div className="text-[10px] uppercase tracking-wider text-muted">composite</div>
        </div>
      </div>
      <dl className="mt-2.5 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 border-t border-hairline pt-2.5">
        <dt className="text-muted">Lineage</dt>
        <dd className="font-medium" style={{ color: lin.fg }}>
          {lin.label}
        </dd>
        <dt className="text-muted">Params</dt>
        <dd className="tnum text-ink-2">{p.params}</dd>
        <dt className="text-muted">License</dt>
        <dd className="truncate text-ink-2">
          {p.license} <span className="text-muted">· {p.licenseTier}</span>
        </dd>
        <dt className="text-muted">Hardware</dt>
        <dd className="text-ink-2">
          {p.hardware} <span className="font-mono text-[10.5px] text-muted">{p.precision}</span>
        </dd>
        <dt className="text-muted">Tier</dt>
        <dd className="text-ink-2">{p.tier}</dd>
        <dt className="text-muted">Cloud OpEx</dt>
        <dd className="tnum text-ink-2">{fmtUsd(p.opex)}/mo</dd>
        <dt className="text-muted">Est. CapEx</dt>
        <dd className="tnum text-ink-2">{fmtUsd(p.capex)}</dd>
      </dl>
      <div className="mt-2 text-[10.5px] text-brand-deep">Click to open executive dossier →</div>
    </div>
  );
}

export function IntelligenceScatter({
  models,
  frontier,
  onOpenModel,
}: {
  models: ModelRecord[];
  frontier: FrontierReference;
  onOpenModel: (id: string) => void;
}) {
  const [metric, setMetric] = useState<XMetric>("opex");
  const [scale, setScale] = useState<Scale>("log");
  const [hidden, setHidden] = useState<Set<LineageType>>(new Set());

  const { points, excluded } = useMemo(() => {
    const pts: Point[] = [];
    let skipped = 0;
    for (const m of models) {
      const opt = prodOption(m);
      if (m.composite_intelligence_score === null || !opt) {
        skipped++;
        continue;
      }
      const opex = m.hardware.min_monthly_cloud_opex_usd ?? opt.est_monthly_cloud_opex_usd;
      const capex = m.hardware.min_capex_usd ?? opt.est_capex_usd;
      pts.push({
        id: m.id,
        x: metric === "opex" ? opex : capex,
        y: m.composite_intelligence_score,
        name: m.display_name,
        org: m.organization,
        lineage: m.lineage.lineage_type,
        params: fmtParams(m.hardware.total_params_b, m.hardware.active_params_b, m.hardware.is_moe),
        license: m.license_name,
        licenseTier: LICENSE_META[m.license_tier].label,
        hardware: opt.recommended_hardware,
        tier: TIER_META[opt.deployment_tier].label,
        precision: opt.precision,
        opex,
        capex,
      });
    }
    return { points: pts, excluded: skipped };
  }, [models, metric]);

  const yMin = useMemo(() => {
    const min = Math.min(...points.map((p) => p.y), 100);
    return Math.max(0, Math.floor((min - 4) / 10) * 10);
  }, [points]);

  const { logDomain, logTicks } = useMemo(() => {
    const xs = points.map((p) => p.x).filter((x) => x > 0);
    const lo = xs.length ? Math.min(...xs) : 100;
    const hi = xs.length ? Math.max(...xs) : 100000;
    const steps = [1, 2.5, 5];
    const ticks: number[] = [];
    for (let e = 1; e <= 8; e++) for (const s of steps) ticks.push(s * 10 ** e);
    const dLo = [...ticks].reverse().find((t) => t <= lo) ?? lo;
    const dHi = ticks.find((t) => t >= hi) ?? hi;
    return { logDomain: [dLo, dHi] as [number, number], logTicks: ticks.filter((t) => t >= dLo && t <= dHi) };
  }, [points]);

  const byLineage = LINEAGE_ORDER.map((l) => ({ lineage: l, data: points.filter((p) => p.lineage === l) }));

  const handleClick = (d: unknown) => {
    const rec = d as { payload?: Point; id?: string } | undefined;
    const id = rec?.payload?.id ?? rec?.id;
    if (id) onOpenModel(id);
  };

  const toggle = (l: LineageType) =>
    setHidden((prev) => {
      const next = new Set(prev);
      if (next.has(l)) next.delete(l);
      else next.add(l);
      return next;
    });

  const ceilingLabel = `Closed Frontier Ceiling = 100 · ${frontier.epoch_top_closed_model} (ECI ${frontier.epoch_top_closed_eci.toFixed(1)}) · ${frontier.lmarena_top_closed_model} (Elo ${frontier.lmarena_top_closed_elo.toFixed(0)})`;

  return (
    <section className="card p-5 print-avoid">
      <SectionHeader
        eyebrow="Exhibit 1"
        title="Frontier Intelligence vs. Infrastructure Cost"
        subtitle={
          <>
            3rd-party composite intelligence (closed frontier = 100) against production-precision{" "}
            {metric === "opex" ? "monthly cloud GPU OpEx" : "estimated hardware CapEx"}. Top-left is the efficient frontier: more capability per dollar.
          </>
        }
        right={
          <div className="no-print flex flex-wrap items-center gap-2">
            <Segmented
              value={metric}
              onChange={setMetric}
              options={[
                { value: "opex", label: "Cloud OpEx / mo" },
                { value: "capex", label: "Est. CapEx" },
              ]}
            />
            <Segmented
              value={scale}
              onChange={setScale}
              options={[
                { value: "log", label: "Log" },
                { value: "linear", label: "Linear" },
              ]}
            />
          </div>
        }
      />

      <div className="mb-2 flex flex-wrap items-center gap-x-4 gap-y-2">
        {byLineage.map(({ lineage, data }) => {
          const meta = LINEAGE_META[lineage];
          const off = hidden.has(lineage);
          return (
            <button
              key={lineage}
              type="button"
              onClick={() => toggle(lineage)}
              aria-pressed={!off}
              className={`inline-flex items-center gap-1.5 text-[12px] transition-opacity ${off ? "opacity-35" : ""}`}
              title={off ? `Show ${meta.label}` : `Hide ${meta.label}`}
            >
              <span className="h-2.5 w-2.5 rounded-full" style={{ background: meta.dot }} />
              <span className="font-medium text-ink-2">{meta.label}</span>
              <span className="tnum text-muted">{data.length}</span>
            </button>
          );
        })}
        <span className="ml-auto text-[11.5px] text-muted">
          <span className="tnum">{points.length}</span> plotted · <span className="tnum">{excluded}</span> excluded (no composite score or hardware sizing)
        </span>
      </div>

      <div className="h-[440px] w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 28, right: 24, bottom: 28, left: 8 }}>
            <CartesianGrid stroke="#eef2f6" />
            <XAxis
              type="number"
              dataKey="x"
              name={metric === "opex" ? "Monthly Cloud OpEx" : "Est. CapEx"}
              scale={scale}
              domain={scale === "log" ? logDomain : [0, "auto"]}
              ticks={scale === "log" ? logTicks : undefined}
              tickFormatter={(v: number) => fmtUsdCompact(v)}
              tick={{ fontSize: 11, fill: "#64748b" }}
              tickLine={false}
              axisLine={{ stroke: "#cbd5e1" }}
              allowDataOverflow={false}
              label={{
                value: metric === "opex" ? "Monthly cloud OpEx (USD, production precision)" : "Estimated hardware CapEx (USD)",
                position: "insideBottom",
                offset: -16,
                style: { fontSize: 11, fill: "#64748b" },
              }}
            />
            <YAxis
              type="number"
              dataKey="y"
              name="Composite score"
              domain={[yMin, 104]}
              ticks={Array.from({ length: Math.floor((100 - yMin) / 10) + 1 }, (_, i) => yMin + i * 10)}
              tick={{ fontSize: 11, fill: "#64748b" }}
              tickLine={false}
              axisLine={{ stroke: "#cbd5e1" }}
              width={44}
              label={{
                value: "3rd-party composite intelligence (0–100)",
                angle: -90,
                position: "insideLeft",
                offset: 12,
                style: { fontSize: 11, fill: "#64748b", textAnchor: "middle" },
              }}
            />
            <ZAxis range={[64, 64]} />
            <ReferenceLine
              y={100}
              stroke="#0f172a"
              strokeDasharray="6 4"
              strokeWidth={1.25}
              label={{ value: ceilingLabel, position: "insideTopLeft", fill: "#0f172a", fontSize: 11, offset: 8 }}
            />
            <Tooltip content={<ScatterTooltip />} cursor={{ strokeDasharray: "3 3", stroke: "#94a3b8" }} isAnimationActive={false} />
            {byLineage.map(({ lineage, data }) =>
              hidden.has(lineage) ? null : (
                <Scatter
                  key={lineage}
                  name={LINEAGE_META[lineage].label}
                  data={data}
                  fill={LINEAGE_META[lineage].dot}
                  fillOpacity={0.82}
                  stroke="#ffffff"
                  strokeWidth={1}
                  onClick={handleClick}
                  cursor="pointer"
                  isAnimationActive={false}
                />
              ),
            )}
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-1 text-[11px] leading-snug text-faint">
        Composite blends independent Epoch AI ECI, LMArena Elo and LiveBench results normalised to the best closed-weight model. Base-inherited
        and unbenchmarked models are deliberately excluded — they have no directly measured score.
      </p>
    </section>
  );
}
