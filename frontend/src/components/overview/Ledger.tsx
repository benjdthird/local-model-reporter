import { useMemo, useState, type ReactNode } from "react";
import { ArrowDown, ArrowUp, ArrowUpDown, CornerDownRight, Search, X } from "lucide-react";
import type { LicenseTier, LineageType, ModelRecord } from "../../types";
import { LICENSE_META, LINEAGE_META, LINEAGE_ORDER, STATUS_META, countryLabel, prodOption } from "../../lib/meta";
import { DASH, fmtCompact, fmtNum, fmtParams, fmtUsd, fmtUsdCompact } from "../../lib/format";
import { LicenseBadge, LineageBadge, ProvenanceBadges, RiskBadge, SectionHeader, StatusBadge } from "../ui/Badges";

export type LineageFilter = "all" | LineageType;
type LicenseFilter = "all" | LicenseTier;
type SortKey = "name" | "score" | "params" | "capex" | "opex" | "downloads";

interface Props {
  models: ModelRecord[];
  lineageFilter: LineageFilter;
  onLineageFilter: (f: LineageFilter) => void;
  onOpenModel: (id: string) => void;
}

const PAGE = 40;

function sortValue(m: ModelRecord, key: SortKey): number | string | null {
  const opt = prodOption(m);
  switch (key) {
    case "name":
      return m.display_name.toLowerCase();
    case "score":
      return m.composite_intelligence_score;
    case "params":
      return m.hardware.total_params_b;
    case "capex":
      return opt?.est_capex_usd ?? null;
    case "opex":
      return opt?.est_monthly_cloud_opex_usd ?? null;
    case "downloads":
      return m.downloads_30d;
  }
}

function matches(m: ModelRecord, q: string): boolean {
  if (!q) return true;
  const opt = prodOption(m);
  const hay = [
    m.display_name,
    m.id,
    m.organization,
    m.lineage.base_model,
    countryLabel(m.country),
    m.huggingface_id,
    m.license_name,
    opt?.recommended_hardware,
    opt?.gpu_model,
  ]
    .filter(Boolean)
    .join(" ")
    .toLowerCase();
  return q
    .toLowerCase()
    .split(/\s+/)
    .every((t) => hay.includes(t));
}

export function Ledger({ models, lineageFilter, onLineageFilter, onOpenModel }: Props) {
  const [query, setQuery] = useState("");
  const [license, setLicense] = useState<LicenseFilter>("all");
  const [jurisdiction, setJurisdiction] = useState("all");
  const [benchOnly, setBenchOnly] = useState(false);
  const [sort, setSort] = useState<{ key: SortKey; dir: "asc" | "desc" }>({ key: "score", dir: "desc" });
  const [limit, setLimit] = useState(PAGE);

  const jurisdictions = useMemo(() => {
    const counts = new Map<string, number>();
    for (const m of models) counts.set(countryLabel(m.country), (counts.get(countryLabel(m.country)) ?? 0) + 1);
    return [...counts.entries()].sort((a, b) => b[1] - a[1]);
  }, [models]);

  // Everything except lineage → drives the live counts on lineage pills.
  const baseFiltered = useMemo(
    () =>
      models.filter(
        (m) =>
          matches(m, query.trim()) &&
          (license === "all" || m.license_tier === license) &&
          (jurisdiction === "all" || countryLabel(m.country) === jurisdiction) &&
          (!benchOnly || m.benchmark_status === "verified_3rd_party"),
      ),
    [models, query, license, jurisdiction, benchOnly],
  );

  const lineageCounts = useMemo(() => {
    const c: Record<string, number> = { all: baseFiltered.length };
    for (const l of LINEAGE_ORDER) c[l] = 0;
    for (const m of baseFiltered) c[m.lineage.lineage_type]++;
    return c;
  }, [baseFiltered]);

  const rows = useMemo(() => {
    const list = lineageFilter === "all" ? baseFiltered : baseFiltered.filter((m) => m.lineage.lineage_type === lineageFilter);
    const dir = sort.dir === "asc" ? 1 : -1;
    return [...list].sort((a, b) => {
      const va = sortValue(a, sort.key);
      const vb = sortValue(b, sort.key);
      if (va === null && vb === null) return a.display_name.localeCompare(b.display_name);
      if (va === null) return 1; // nulls always last
      if (vb === null) return -1;
      if (va < vb) return -1 * dir;
      if (va > vb) return 1 * dir;
      return a.display_name.localeCompare(b.display_name);
    });
  }, [baseFiltered, lineageFilter, sort]);

  const anyFilter = query || license !== "all" || jurisdiction !== "all" || benchOnly || lineageFilter !== "all";

  const reset = () => {
    setQuery("");
    setLicense("all");
    setJurisdiction("all");
    setBenchOnly(false);
    onLineageFilter("all");
  };

  const sortTh = (k: SortKey, children: ReactNode, align: "left" | "right" = "right") => {
    const active = sort.key === k;
    const Icon = !active ? ArrowUpDown : sort.dir === "desc" ? ArrowDown : ArrowUp;
    return (
      <th
        key={k}
        scope="col"
        aria-sort={active ? (sort.dir === "asc" ? "ascending" : "descending") : "none"}
        className={`px-3 py-2 font-semibold ${align === "right" ? "text-right" : "text-left"}`}
      >
        <button
          type="button"
          onClick={() => setSort((s) => ({ key: k, dir: s.key === k && s.dir === "desc" ? "asc" : k === "name" && s.key !== k ? "asc" : "desc" }))}
          className={`inline-flex items-center gap-1 uppercase tracking-wider hover:text-ink ${active ? "text-ink" : ""}`}
        >
          {children}
          <Icon className={`h-3 w-3 ${active ? "" : "opacity-40"}`} />
        </button>
      </th>
    );
  };

  return (
    <section className="card no-print overflow-hidden" id="ledger">
      <div className="p-5 pb-3">
        <SectionHeader
          eyebrow="Exhibit 3"
          title="Model Intelligence, Lineage & Hardware Ledger"
          subtitle="Every tracked open-weight model with independent benchmark provenance, production hardware sizing and governance risk. Click a row for its executive dossier."
        />

        <div className="flex flex-wrap items-center gap-2">
          <label className="relative min-w-[240px] flex-1 md:max-w-sm">
            <span className="sr-only">Search models</span>
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
            <input
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                setLimit(PAGE);
              }}
              placeholder="Search model, org, base model, country, hardware…"
              className="h-8 w-full rounded-md border border-hairline bg-white pl-8 pr-7 text-[12.5px] placeholder:text-faint focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
            />
            {query && (
              <button type="button" onClick={() => setQuery("")} className="absolute right-2 top-1/2 -translate-y-1/2 text-muted hover:text-ink" aria-label="Clear search">
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </label>

          <select
            value={license}
            onChange={(e) => setLicense(e.target.value as LicenseFilter)}
            className="h-8 rounded-md border border-hairline bg-white px-2 text-[12px] text-ink-2 focus:outline-none focus:ring-2 focus:ring-brand/20"
            aria-label="License filter"
          >
            <option value="all">All licenses</option>
            <option value="permissive">Permissive (MIT/Apache)</option>
            <option value="custom_open">Custom Open</option>
            <option value="non_commercial">Non-Commercial</option>
            <option value="unknown">Unspecified / Review</option>
          </select>

          <select
            value={jurisdiction}
            onChange={(e) => setJurisdiction(e.target.value)}
            className="h-8 rounded-md border border-hairline bg-white px-2 text-[12px] text-ink-2 focus:outline-none focus:ring-2 focus:ring-brand/20"
            aria-label="Jurisdiction filter"
          >
            <option value="all">All jurisdictions</option>
            {jurisdictions.map(([c, n]) => (
              <option key={c} value={c}>
                {c} ({n})
              </option>
            ))}
          </select>

          <label className="inline-flex h-8 cursor-pointer select-none items-center gap-2 rounded-md border border-hairline bg-white px-2.5 text-[12px] text-ink-2">
            <input
              type="checkbox"
              checked={benchOnly}
              onChange={(e) => setBenchOnly(e.target.checked)}
              className="h-3.5 w-3.5 accent-[#059669]"
            />
            3rd-party benchmarked only
          </label>

          {anyFilter && (
            <button type="button" onClick={reset} className="h-8 px-2 text-[12px] font-medium text-muted hover:text-ink">
              Reset
            </button>
          )}
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-1.5" role="group" aria-label="Lineage filter">
          {(["all", ...LINEAGE_ORDER] as LineageFilter[]).map((l) => {
            const active = lineageFilter === l;
            const meta = l === "all" ? null : LINEAGE_META[l];
            return (
              <button
                key={l}
                type="button"
                aria-pressed={active}
                onClick={() => {
                  onLineageFilter(l);
                  setLimit(PAGE);
                }}
                className={`inline-flex h-7 items-center gap-1.5 rounded-full border px-3 text-[12px] font-medium transition-colors ${
                  active ? "border-ink bg-ink text-white" : "border-hairline bg-white text-ink-2 hover:border-slate-300"
                }`}
              >
                {meta && <span className="h-2 w-2 rounded-full" style={{ background: meta.dot }} />}
                {meta ? meta.label : "All"}
                <span className={`tnum ${active ? "text-white/70" : "text-muted"}`}>{lineageCounts[l]}</span>
              </button>
            );
          })}
          <span className="ml-auto text-[11.5px] text-muted">
            Showing <span className="tnum">{Math.min(limit, rows.length)}</span> of <span className="tnum">{rows.length}</span>
          </span>
        </div>
      </div>

      <div className="max-h-[720px] overflow-auto border-t border-hairline">
        <table className="ledger w-full border-collapse text-[12.5px]">
          <thead className="text-[10.5px] text-muted">
            <tr className="border-b border-hairline">
              {sortTh("name", "Model", "left")}
              {sortTh("score", "Score")}
              <th scope="col" className="px-3 py-2 text-left font-semibold uppercase tracking-wider">
                3rd-Party Provenance
              </th>
              {sortTh("params", "Params (MoE act.)")}
              <th scope="col" className="px-3 py-2 text-left font-semibold uppercase tracking-wider">
                Prod Hardware
              </th>
              {sortTh("capex", "CapEx")}
              {sortTh("opex", "Cloud $/mo")}
              <th scope="col" className="px-3 py-2 text-left font-semibold uppercase tracking-wider">
                Lineage
              </th>
              <th scope="col" className="px-3 py-2 text-left font-semibold uppercase tracking-wider">
                Governance
              </th>
              <th scope="col" className="px-3 py-2 text-left font-semibold uppercase tracking-wider">
                License
              </th>
              {sortTh("downloads", "Downloads 30d")}
            </tr>
          </thead>
          <tbody>
            {rows.slice(0, limit).map((m) => {
              const opt = prodOption(m);
              const unverified = m.benchmark_status !== "verified_3rd_party";
              return (
                <tr
                  key={m.id}
                  tabIndex={0}
                  onClick={() => onOpenModel(m.id)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onOpenModel(m.id);
                    }
                  }}
                  className={`cursor-pointer border-b border-hairline/70 align-top outline-none transition-colors hover:bg-[#f6f8f7] focus-visible:bg-brand-soft ${
                    m.lineage.lineage_type === "abliterated" ? "bg-red-50/30" : ""
                  }`}
                >
                  <td className="max-w-[300px] px-3 py-2.5">
                    <div className="truncate font-medium text-ink" title={m.display_name}>
                      {m.display_name}
                    </div>
                    <div className="truncate text-[11px] text-muted">
                      {m.organization} · {countryLabel(m.country)}
                    </div>
                    {m.lineage.base_model && (
                      <div className="mt-0.5 flex items-center gap-1 truncate font-mono text-[10.5px] text-faint" title={`Base model: ${m.lineage.base_model}`}>
                        <CornerDownRight className="h-2.5 w-2.5 shrink-0" />
                        {m.lineage.base_model}
                      </div>
                    )}
                    {unverified && (
                      <div className="mt-1">
                        <StatusBadge status={m.benchmark_status} />
                      </div>
                    )}
                  </td>
                  <td className="px-3 py-2.5 text-right">
                    {m.composite_intelligence_score !== null ? (
                      <>
                        <div className="tnum text-[14px] font-semibold text-ink">{fmtNum(m.composite_intelligence_score)}</div>
                        <div className="ml-auto mt-1 h-1 w-14 overflow-hidden rounded-full bg-slate-100">
                          <div
                            className="h-full rounded-full"
                            style={{ width: `${Math.min(100, m.composite_intelligence_score)}%`, background: LINEAGE_META[m.lineage.lineage_type].dot }}
                          />
                        </div>
                      </>
                    ) : (
                      <span className="text-[11px] italic text-faint" title={STATUS_META[m.benchmark_status].long}>
                        not scored
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2.5">
                    <div className="w-[230px] whitespace-normal">
                      <ProvenanceBadges model={m} />
                    </div>
                  </td>
                  <td className="px-3 py-2.5 text-right tnum text-ink-2">
                    {fmtParams(m.hardware.total_params_b, m.hardware.active_params_b, m.hardware.is_moe)}
                  </td>
                  <td className="max-w-[220px] px-3 py-2.5">
                    {opt ? (
                      <>
                        <div className="truncate text-ink-2" title={opt.recommended_hardware}>
                          {opt.recommended_hardware}
                        </div>
                        <div className="font-mono text-[10.5px] text-muted">{opt.precision}</div>
                      </>
                    ) : (
                      <span className="text-[11px] italic text-faint">Params unknown</span>
                    )}
                  </td>
                  <td className="px-3 py-2.5 text-right tnum text-ink-2">{opt ? fmtUsdCompact(opt.est_capex_usd) : DASH}</td>
                  <td className="px-3 py-2.5 text-right tnum font-medium text-ink">{opt ? fmtUsd(opt.est_monthly_cloud_opex_usd) : DASH}</td>
                  <td className="px-3 py-2.5">
                    <LineageBadge type={m.lineage.lineage_type} />
                  </td>
                  <td className="px-3 py-2.5">
                    <RiskBadge risk={m.lineage.governance_risk} />
                  </td>
                  <td className="px-3 py-2.5">
                    <LicenseBadge tier={m.license_tier} name={m.license_name} />
                  </td>
                  <td className="px-3 py-2.5 text-right tnum text-ink-2">{fmtCompact(m.downloads_30d)}</td>
                </tr>
              );
            })}
            {rows.length === 0 && (
              <tr>
                <td colSpan={11} className="px-3 py-10 text-center text-[13px] text-muted">
                  No models match these filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {rows.length > limit && (
        <div className="flex justify-center gap-2 border-t border-hairline p-3">
          <button
            type="button"
            onClick={() => setLimit((l) => l + PAGE)}
            className="rounded-md border border-hairline bg-white px-3 py-1.5 text-[12px] font-medium text-ink-2 hover:bg-slate-50"
          >
            Show {Math.min(PAGE, rows.length - limit)} more
          </button>
          <button
            type="button"
            onClick={() => setLimit(rows.length)}
            className="rounded-md px-3 py-1.5 text-[12px] font-medium text-muted hover:text-ink"
          >
            Show all {rows.length}
          </button>
        </div>
      )}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-hairline bg-paper px-5 py-2.5 text-[11px] text-muted">
        <span className="inline-flex items-center gap-1">
          <span className="rounded-[3px] border border-hairline bg-slate-50 px-1">ECI</span> direct 3rd-party citation (links to source)
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="inline-flex items-center gap-0.5 rounded-[3px] border border-dashed border-amber-400 bg-amber-50 px-1 text-amber-800">
            <CornerDownRight className="h-2.5 w-2.5" />
            ECI
          </span>
          inherited from base model — not measured on this variant
        </span>
        <span>CapEx / Cloud $/mo at recommended production precision.</span>
      </div>
    </section>
  );
}

/** Static, chrome-free top-of-ledger table rendered only when printing the Board Pack. */
export function PrintLedger({ models }: { models: ModelRecord[] }) {
  const top = models
    .filter((m) => m.composite_intelligence_score !== null)
    .sort((a, b) => (b.composite_intelligence_score ?? 0) - (a.composite_intelligence_score ?? 0))
    .slice(0, 25);
  return (
    <section className="print-only print-break">
      <h2 className="mb-1 font-serif text-[18px] font-medium">Exhibit 3 · Top 25 Independently Benchmarked Open-Weight Models</h2>
      <p className="mb-2 text-[10px] text-muted">Ranked by 3rd-party composite intelligence. Hardware at recommended production precision.</p>
      <table className="w-full border-collapse text-[9.5px]">
        <thead>
          <tr className="border-y border-ink text-left">
            <th className="py-1 pr-2">#</th>
            <th className="py-1 pr-2">Model</th>
            <th className="py-1 pr-2">Org</th>
            <th className="py-1 pr-2 text-right">Score</th>
            <th className="py-1 pr-2 text-right">ECI</th>
            <th className="py-1 pr-2 text-right">Elo</th>
            <th className="py-1 pr-2">Lineage</th>
            <th className="py-1 pr-2">License</th>
            <th className="py-1 pr-2">Prod Hardware</th>
            <th className="py-1 pr-2 text-right">CapEx</th>
            <th className="py-1 text-right">Cloud $/mo</th>
          </tr>
        </thead>
        <tbody>
          {top.map((m, i) => {
            const o = prodOption(m);
            return (
              <tr key={m.id} className="border-b border-hairline">
                <td className="py-0.5 pr-2 tnum">{i + 1}</td>
                <td className="py-0.5 pr-2 font-medium">{m.display_name}</td>
                <td className="py-0.5 pr-2">{m.organization}</td>
                <td className="py-0.5 pr-2 text-right tnum">{fmtNum(m.composite_intelligence_score)}</td>
                <td className="py-0.5 pr-2 text-right tnum">{fmtNum(m.epoch_eci)}</td>
                <td className="py-0.5 pr-2 text-right tnum">{fmtNum(m.lmarena_elo, 0)}</td>
                <td className="py-0.5 pr-2">{LINEAGE_META[m.lineage.lineage_type].label}</td>
                <td className="py-0.5 pr-2">{LICENSE_META[m.license_tier].label}</td>
                <td className="py-0.5 pr-2">{o?.recommended_hardware ?? DASH}</td>
                <td className="py-0.5 pr-2 text-right tnum">{fmtUsdCompact(o?.est_capex_usd)}</td>
                <td className="py-0.5 text-right tnum">{fmtUsd(o?.est_monthly_cloud_opex_usd)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </section>
  );
}
