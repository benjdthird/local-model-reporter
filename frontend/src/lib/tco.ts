import type { HardwarePrecisionOption, ModelRecord } from "../types";
import { prodOption } from "./meta";

/** Explicit, CFO-visible assumptions for owned-hardware TCO. */
export const OWNED_ASSUMPTIONS = {
  amortizationMonths: 36,
  powerUsdPerKwh: 0.12,
  pue: 1.4,
  hoursPerMonth: 730,
};

export const VOLUME_MIN_M = 10;
export const VOLUME_MAX_M = 5000;

export interface CostProfile {
  option: HardwarePrecisionOption | null;
  /** (a) Dedicated cloud GPU rental, flat monthly. */
  cloudMonthly: number | null;
  /** (b) 36-month amortized CapEx + facility power, flat monthly. */
  ownedMonthly: number | null;
  ownedPowerMonthly: number | null;
  /** (c) Managed OpenRouter open-weight API, $/1M blended (75/25 prompt/completion). */
  openRouterRate: number | null;
  /** (d) Closed frontier API, $/1M blended. */
  closedRate: number;
}

export function costProfile(m: ModelRecord, closedRate: number): CostProfile {
  const option = prodOption(m);
  const cloudMonthly = m.tco.self_host_monthly_opex_usd ?? option?.est_monthly_cloud_opex_usd ?? null;
  let ownedMonthly: number | null = null;
  let ownedPowerMonthly: number | null = null;
  if (option) {
    const a = OWNED_ASSUMPTIONS;
    ownedPowerMonthly = option.est_power_kw * a.pue * a.hoursPerMonth * a.powerUsdPerKwh;
    ownedMonthly = option.est_capex_usd / a.amortizationMonths + ownedPowerMonthly;
  }
  return {
    option,
    cloudMonthly,
    ownedMonthly,
    ownedPowerMonthly,
    openRouterRate: m.tco.blended_api_per_1m_usd && m.tco.blended_api_per_1m_usd > 0 ? m.tco.blended_api_per_1m_usd : null,
    closedRate,
  };
}

export interface CostsAt {
  volumeM: number;
  cloud: number | null;
  owned: number | null;
  openrouter: number | null;
  closed: number;
}

export function costsAt(p: CostProfile, volumeM: number): CostsAt {
  return {
    volumeM,
    cloud: p.cloudMonthly,
    owned: p.ownedMonthly,
    openrouter: p.openRouterRate !== null ? volumeM * p.openRouterRate : null,
    closed: volumeM * p.closedRate,
  };
}

/** Monthly token volume (millions) at which a flat self-host cost equals a per-token API. */
export function breakEven(flatMonthly: number | null, ratePer1m: number | null): number | null {
  if (flatMonthly === null || ratePer1m === null || ratePer1m <= 0) return null;
  return flatMonthly / ratePer1m;
}

export function logSpace(min: number, max: number, n: number): number[] {
  const lo = Math.log10(min);
  const hi = Math.log10(max);
  return Array.from({ length: n }, (_, i) => 10 ** (lo + ((hi - lo) * i) / (n - 1)));
}

/** Slider position (0–1000) ↔ volume on a log scale. */
export const sliderToVolume = (pos: number) =>
  niceRound(10 ** (Math.log10(VOLUME_MIN_M) + (pos / 1000) * (Math.log10(VOLUME_MAX_M) - Math.log10(VOLUME_MIN_M))));

/** Round to 2 significant figures so the slider lands on board-friendly volumes (500M, 1.2B). */
function niceRound(v: number): number {
  const mag = 10 ** (Math.floor(Math.log10(v)) - 1);
  return Math.min(VOLUME_MAX_M, Math.max(VOLUME_MIN_M, Math.round(v / mag) * mag));
}
export const volumeToSlider = (v: number) =>
  Math.round(((Math.log10(v) - Math.log10(VOLUME_MIN_M)) / (Math.log10(VOLUME_MAX_M) - Math.log10(VOLUME_MIN_M))) * 1000);
