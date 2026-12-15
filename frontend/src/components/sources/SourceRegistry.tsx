import { ArrowUpRight, KeyRound } from "lucide-react";
import type { BenchmarkSourceInfo } from "../../types";
import { SOURCE_STATUS_META } from "../../lib/meta";
import { fmtDateTime, fmtInt, fmtRelative } from "../../lib/format";
import { Pill, SectionHeader } from "../ui/Badges";

const CATEGORY_LABEL: Record<BenchmarkSourceInfo["category"], string> = {
  "3rd_party_benchmark": "Independent benchmark",
  market_catalog: "Market catalog",
  model_hub: "Model hub",
  social_radar: "Social & X.com radar",
};

export function SourceRegistry({ sources }: { sources: BenchmarkSourceInfo[] }) {
  const live = sources.filter((s) => s.status === "live").length;
  const records = sources.reduce((a, s) => a + s.records_ingested, 0);
  return (
    <section className="print-avoid">
      <SectionHeader
        eyebrow="Exhibit 6"
        title="3rd-Party Benchmark Provenance Registry"
        subtitle={
          <>
            Every score in this report traces to one of these sources. <span className="tnum font-medium text-ink-2">{live}</span> of{" "}
            <span className="tnum">{sources.length}</span> live · <span className="tnum font-medium text-ink-2">{fmtInt(records)}</span> records ingested this run.
          </>
        }
      />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {sources.map((s) => {
          const tone = SOURCE_STATUS_META[s.status];
          return (
            <article key={s.id} className="card flex flex-col p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="eyebrow">{CATEGORY_LABEL[s.category]}</div>
                  <h3 className="mt-0.5 font-serif text-[17px] font-medium leading-tight text-ink">{s.name}</h3>
                  <div className="text-[11.5px] text-muted">{s.organization}</div>
                </div>
                <Pill tone={tone}>{tone.label}</Pill>
              </div>

              <p className="mt-3 text-[12px] leading-relaxed text-ink-2">{s.methodology}</p>
              <p className="mt-2 border-l-2 border-hairline pl-2.5 text-[11.5px] italic leading-snug text-muted">{s.independence_note}</p>

              {s.status === "api_key_required" && (
                <div className="mt-3 flex gap-2 rounded-md bg-amber-50 p-2.5 text-[11.5px] leading-snug text-amber-900 ring-1 ring-amber-200">
                  <KeyRound className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <span>
                    Optional commercial connector. Artificial Analysis API v2 requires an API key; with <code className="font-mono">ARTIFICIAL_ANALYSIS_API_KEY</code>{" "}
                    unset in the backend <code className="font-mono">.env</code>, the scan skips it rather than scraping. All headline metrics rely on the free
                    independent sources above, so no score in this report depends on it.
                  </span>
                </div>
              )}
              {s.error_message && s.status !== "api_key_required" && (
                <div className="mt-3 rounded-md bg-red-50 p-2.5 text-[11.5px] text-red-800 ring-1 ring-red-200">{s.error_message}</div>
              )}

              <dl className="mt-auto grid grid-cols-2 gap-x-3 gap-y-1 border-t border-hairline pt-3 text-[11.5px]">
                <dt className="text-muted">Records ingested</dt>
                <dd className="tnum text-right font-semibold text-ink">{fmtInt(s.records_ingested)}</dd>
                <dt className="text-muted">Last updated</dt>
                <dd className="tnum text-right text-ink-2" title={fmtDateTime(s.last_updated)}>
                  {fmtRelative(s.last_updated)}
                </dd>
                <dt className="text-muted">Refresh tier</dt>
                <dd className="text-right text-ink-2">{s.refresh_tier}</dd>
              </dl>
              <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[11.5px]">
                <a href={s.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 font-medium text-brand-deep hover:underline">
                  Source <ArrowUpRight className="h-3 w-3" />
                </a>
                <a
                  href={s.api_endpoint}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex min-w-0 items-center gap-0.5 font-mono text-[10.5px] text-muted hover:text-ink"
                  title={s.api_endpoint}
                >
                  <span className="truncate">{s.api_endpoint.replace(/^https?:\/\//, "")}</span>
                  <ArrowUpRight className="h-3 w-3 shrink-0" />
                </a>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
