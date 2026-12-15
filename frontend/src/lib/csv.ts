import type { MarketReport } from "../types";
import { countryLabel, prodOption } from "./meta";

/** Client-side ledger CSV used only in Static Snapshot Mode (server export is authoritative when live). */
export function reportToCsv(report: MarketReport): string {
  const header = [
    "id", "display_name", "organization", "country", "release_date", "license_name", "license_tier",
    "lineage_type", "governance_risk", "base_model", "benchmark_status", "composite_intelligence_score",
    "frontier_parity_pct", "epoch_eci", "lmarena_elo", "livebench_avg", "gpqa_diamond", "swe_bench_verified",
    "total_params_b", "active_params_b", "is_moe", "production_precision", "production_hardware",
    "est_capex_usd", "est_monthly_cloud_opex_usd", "blended_api_per_1m_usd", "breakeven_monthly_tokens_m",
    "downloads_30d",
  ];
  const rows = report.models.map((m) => {
    const o = prodOption(m);
    return [
      m.id, m.display_name, m.organization, countryLabel(m.country), m.release_date, m.license_name, m.license_tier,
      m.lineage.lineage_type, m.lineage.governance_risk, m.lineage.base_model, m.benchmark_status,
      m.composite_intelligence_score, m.frontier_parity_pct, m.epoch_eci, m.lmarena_elo, m.livebench_avg,
      m.gpqa_diamond, m.swe_bench_verified, m.hardware.total_params_b, m.hardware.active_params_b, m.hardware.is_moe,
      o?.precision, o?.recommended_hardware, o?.est_capex_usd, o?.est_monthly_cloud_opex_usd,
      m.tco.blended_api_per_1m_usd, m.tco.breakeven_monthly_tokens_m, m.downloads_30d,
    ];
  });
  return [header, ...rows].map((r) => r.map(cell).join(",")).join("\r\n");
}

function cell(v: unknown): string {
  if (v === null || v === undefined) return "";
  const s = String(v);
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}
