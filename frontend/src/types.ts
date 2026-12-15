// Mirrors backend/app/schemas.py (Pydantic v2) field-for-field.

export type LineageType = "native" | "abliterated" | "fine-tuned" | "derivative";
export type GovernanceRisk = "low" | "moderate" | "elevated" | "critical";
export type LicenseTier = "permissive" | "custom_open" | "non_commercial" | "unknown";
export type BenchmarkStatus = "verified_3rd_party" | "base_inherited_unverified" | "unbenchmarked";
export type DeploymentTier = "workstation" | "single_gpu" | "multi_gpu_node" | "hgx_8gpu" | "multi_node_cluster";
export type PrecisionLabel = "FP16/BF16" | "FP8" | "INT4 (Q4_K_M)" | "IQ2 (2-bit QAT · 24GB)";

export interface BenchmarkCitation {
  source_id: string;
  source_name: string;
  organization: string;
  metric_name: string;
  score: number;
  unit: string;
  scale_max: number | null;
  ci_low: number | null;
  ci_high: number | null;
  rank: number | null;
  sample_size: number | null;
  measured_date: string | null;
  url: string;
  is_inherited_from_base: boolean;
}

export interface HardwarePrecisionOption {
  precision: PrecisionLabel;
  weights_vram_gb: number;
  kv_cache_vram_gb: number;
  overhead_vram_gb: number;
  total_vram_gb: number;
  recommended_hardware: string;
  gpu_count: number;
  gpu_model: string;
  vram_per_gpu_gb: number;
  total_cluster_vram_gb: number;
  est_capex_usd: number;
  est_monthly_cloud_opex_usd: number;
  est_hourly_cloud_usd: number;
  est_power_kw: number;
  est_tokens_per_sec: number;
  deployment_tier: DeploymentTier;
}

export interface HardwareProfile {
  total_params_b: number | null;
  active_params_b: number | null;
  is_moe: boolean;
  param_source: string;
  context_length: number | null;
  recommended_production_precision: string;
  options: HardwarePrecisionOption[];
  min_vram_gb: number | null;
  min_monthly_cloud_opex_usd: number | null;
  min_capex_usd: number | null;
}

export interface TcoComparison {
  openrouter_prompt_per_1m_usd: number | null;
  openrouter_completion_per_1m_usd: number | null;
  blended_api_per_1m_usd: number | null;
  closed_frontier_blended_per_1m_usd: number;
  self_host_monthly_opex_usd: number | null;
  breakeven_monthly_tokens_m: number | null;
  annual_savings_at_500m_tokens_mo_usd: number | null;
  annual_savings_at_2b_tokens_mo_usd: number | null;
  recommendation: string;
}

export interface LineageInfo {
  lineage_type: LineageType;
  secondary_tags: string[];
  base_model: string | null;
  classification_reasons: string[];
  governance_risk: GovernanceRisk;
  cfo_governance_note: string;
}

export interface ModelRecord {
  id: string;
  display_name: string;
  organization: string;
  country: string | null;
  release_date: string | null;
  huggingface_id: string | null;
  openrouter_id: string | null;
  license_name: string;
  license_tier: LicenseTier;
  commercial_use_allowed: boolean | null;
  lineage: LineageInfo;
  benchmark_status: BenchmarkStatus;
  composite_intelligence_score: number | null;
  frontier_parity_pct: number | null;
  epoch_eci: number | null;
  lmarena_elo: number | null;
  livebench_avg: number | null;
  gpqa_diamond: number | null;
  swe_bench_verified: number | null;
  math_level_5: number | null;
  benchmarks: BenchmarkCitation[];
  hardware: HardwareProfile;
  tco: TcoComparison;
  downloads_30d: number | null;
  likes: number | null;
  trending_score: number | null;
  external_links: Record<string, string>;
  summary: string | null;
}

export interface BenchmarkSourceInfo {
  id: string;
  name: string;
  organization: string;
  category: "3rd_party_benchmark" | "market_catalog" | "model_hub" | "social_radar";
  methodology: string;
  independence_note: string;
  url: string;
  api_endpoint: string;
  status: "live" | "cached" | "api_key_required" | "error";
  records_ingested: number;
  last_updated: string | null;
  refresh_tier: string;
  error_message: string | null;
}

export interface FrontierReference {
  epoch_top_closed_model: string;
  epoch_top_closed_eci: number;
  epoch_top_open_model: string;
  epoch_top_open_eci: number;
  lmarena_top_closed_model: string;
  lmarena_top_closed_elo: number;
  lmarena_top_open_model: string;
  lmarena_top_open_elo: number;
  closed_frontier_blended_per_1m_usd: number;
  frontier_parity_pct: number;
}

export interface ScheduleTier {
  id: string;
  name: string;
  cadence_label: string;
  cron_expression: string;
  interval_hours: number;
  sources: string[];
  purpose: string;
  rationale: string;
  next_run_utc: string;
  last_run_utc: string | null;
  enabled: boolean;
}

export interface ScheduleConfig {
  recommended_strategy_summary: string;
  tiers: ScheduleTier[];
  flash_alert_rules: string[];
  updated_at: string;
}

export interface ScheduleTierPatch {
  id: string;
  enabled?: boolean | null;
  interval_hours?: number | null;
}

export interface ScheduleUpdateRequest {
  tiers: ScheduleTierPatch[];
}

export interface MarketAlert {
  severity: "info" | "warning" | "critical";
  category: "frontier_release" | "governance_abliterated" | "license_risk" | "cost_shift";
  title: string;
  detail: string;
  model_id: string | null;
}

export interface ReportDelta {
  previous_snapshot_id: string | null;
  new_models_count: number;
  new_model_names: string[];
  new_abliterated_count: number;
  frontier_parity_change_pct: number | null;
}

/** ExecutiveSummary pick dicts (typed `dict` server-side) as emitted by aggregator.py. */
export interface PickSummary {
  id: string;
  display_name: string;
  organization: string;
  lineage_type?: LineageType;
  license_name?: string;
  composite_intelligence_score?: number | null;
  epoch_eci?: number | null;
  lmarena_elo?: number | null;
  recommended_hardware?: string | null;
  monthly_opex_usd?: number | null;
  est_capex_usd?: number | null;
  blended_api_per_1m_usd?: number | null;
}

export interface ExecutiveSummary {
  headline: string;
  generated_for: string;
  total_models_tracked: number;
  benchmarked_models_count: number;
  lineage_counts: Record<string, number>;
  license_tier_counts: Record<string, number>;
  country_counts: Record<string, number>;
  frontier_parity_pct: number;
  best_enterprise_native_pick: PickSummary | null;
  best_value_pick: PickSummary | null;
  lowest_cost_capable_pick: PickSummary | null;
  abliterated_alert_count: number;
  key_takeaways: string[];
  glossary_notes: Record<string, string>;
}

export interface BotLlmInfo {
  model_name: string;
  hf_repo: string;
  gguf_file: string;
  drafter_repo: string;
  vram_target_gb: number;
  architecture: string;
  license_name: string;
  endpoint_url: string;
  configured_model_id: string;
  status: "live_local_llm" | "offline_fallback" | "disabled" | "error";
  latency_ms: number | null;
  cfo_memo_narrative: string | null;
  recommended_actions: string[];
  fallback_reason: string | null;
}

export interface BotAskResponse {
  question: string;
  answer: string;
  model_name: string;
  status: "live_local_llm" | "offline_fallback" | "disabled" | "error";
  latency_ms: number | null;
  cited_model_ids: string[];
}

export type VerdictType = "market_moving" | "credible_watchlist" | "unverified_early" | "likely_hype";
export type SignalChannel = "x_api_v2" | "x_rss_feed" | "x_oembed_manual" | "public_social_radar";

export interface XRadarConfig {
  enabled: boolean;
  watched_handles: string[];
  keywords: string[];
  rss_feed_urls: string[];
  include_public_fallback: boolean;
  x_api_configured: boolean;
  active_mode: "x_api_v2" | "x_rss_feed" | "public_social_radar" | "disabled";
  updated_at: string;
}

export interface XRadarConfigUpdate {
  enabled?: boolean | null;
  watched_handles?: string[] | null;
  keywords?: string[] | null;
  rss_feed_urls?: string[] | null;
  include_public_fallback?: boolean | null;
}

export interface VerificationCheck {
  key: string;
  label: string;
  passed: boolean;
  score: number;
  max_score: number;
  evidence: string;
}

export interface VerifiedXSignal {
  signal_id: string;
  channel: SignalChannel;
  author_handle: string;
  source_label: string;
  post_url: string;
  posted_at: string | null;
  post_text: string;
  engagement: Record<string, number>;
  extracted_model_name: string;
  matched_hf_id: string | null;
  matched_catalog_model_id: string | null;
  verdict: VerdictType;
  market_impact_score: number;
  hype_risk_score: number;
  confidence: "high" | "medium" | "low";
  checks: VerificationCheck[];
  red_flags: string[];
  subagent_rationale: string;
  cfo_action: string;
  verified_by: string;
  verified_at: string;
}

export interface VerifyPostRequest {
  post_url?: string | null;
  post_text?: string | null;
  author_handle?: string | null;
  model_hint?: string | null;
}

export interface MarketReport {
  report_id: string;
  generated_at: string;
  report_period: string;
  executive_summary: ExecutiveSummary;
  frontier_reference: FrontierReference;
  sources: BenchmarkSourceInfo[];
  alerts: MarketAlert[];
  delta: ReportDelta;
  schedule: ScheduleConfig;
  bot_llm?: BotLlmInfo | null;
  x_radar_config?: XRadarConfig | null;
  x_signals?: VerifiedXSignal[];
  models: ModelRecord[];
}

export interface SnapshotSummary {
  report_id: string;
  generated_at: string;
  total_models_tracked: number;
  benchmarked_models_count: number;
  frontier_parity_pct: number;
}

export interface BotStatusResponse {
  is_running_scan: boolean;
  last_scan_started_at: string | null;
  last_scan_finished_at: string | null;
  last_report_id: string | null;
  last_error: string | null;
  scheduler_active: boolean;
  schedule: ScheduleConfig;
  bot_llm?: BotLlmInfo | null;
}

export type DataMode = "live" | "static";
export type RefreshTier = "full" | "radar" | "benchmarks";
