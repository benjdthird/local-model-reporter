"""Canonical Pydantic v2 schemas for the Local Model Reporter API and report contract."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

LineageType = Literal["native", "abliterated", "fine-tuned", "derivative"]
GovernanceRisk = Literal["low", "moderate", "elevated", "critical"]
LicenseTier = Literal["permissive", "custom_open", "non_commercial", "unknown"]
BenchmarkStatus = Literal[
    "verified_3rd_party",
    "base_inherited_unverified",
    "unbenchmarked",
]
DeploymentTier = Literal[
    "workstation",
    "single_gpu",
    "multi_gpu_node",
    "hgx_8gpu",
    "multi_node_cluster",
]
PrecisionLabel = Literal["FP16/BF16", "FP8", "INT4 (Q4_K_M)", "IQ2 (2-bit QAT · 24GB)"]


class BenchmarkCitation(BaseModel):
    """A single verifiable 3rd-party benchmark citation for a model."""

    source_id: str
    source_name: str
    organization: str
    metric_name: str
    score: float
    unit: str
    scale_max: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    rank: int | None = None
    sample_size: int | None = None
    measured_date: str | None = None
    url: str
    is_inherited_from_base: bool = False


class HardwarePrecisionOption(BaseModel):
    """Hardware footprint, CapEx, OpEx, and throughput for a serving precision."""

    precision: PrecisionLabel
    weights_vram_gb: float
    kv_cache_vram_gb: float
    overhead_vram_gb: float
    total_vram_gb: float
    recommended_hardware: str
    gpu_count: int
    gpu_model: str
    vram_per_gpu_gb: int
    total_cluster_vram_gb: int
    est_capex_usd: int
    est_monthly_cloud_opex_usd: int
    est_hourly_cloud_usd: float
    est_power_kw: float
    est_tokens_per_sec: int
    deployment_tier: DeploymentTier


class HardwareProfile(BaseModel):
    """Parameter profile and precision-by-precision hardware sizing."""

    total_params_b: float | None = None
    active_params_b: float | None = None
    is_moe: bool = False
    param_source: str = "unknown"
    context_length: int | None = None
    recommended_production_precision: str = "FP8"
    options: list[HardwarePrecisionOption] = Field(default_factory=list)
    min_vram_gb: float | None = None
    min_monthly_cloud_opex_usd: int | None = None
    min_capex_usd: int | None = None


class TcoComparison(BaseModel):
    """Build-vs-Buy financial comparison between self-hosting and API procurement."""

    openrouter_prompt_per_1m_usd: float | None = None
    openrouter_completion_per_1m_usd: float | None = None
    blended_api_per_1m_usd: float | None = None
    closed_frontier_blended_per_1m_usd: float
    self_host_monthly_opex_usd: int | None = None
    breakeven_monthly_tokens_m: float | None = None
    annual_savings_at_500m_tokens_mo_usd: int | None = None
    annual_savings_at_2b_tokens_mo_usd: int | None = None
    recommendation: str


class LineageInfo(BaseModel):
    """Model lineage classification and CFO governance assessment."""

    lineage_type: LineageType
    secondary_tags: list[str] = Field(default_factory=list)
    base_model: str | None = None
    classification_reasons: list[str] = Field(default_factory=list)
    governance_risk: GovernanceRisk
    cfo_governance_note: str


class ModelRecord(BaseModel):
    """Unified intelligence, lineage, hardware, and TCO profile for one open-weight model."""

    id: str
    display_name: str
    organization: str
    country: str | None = None
    release_date: str | None = None
    huggingface_id: str | None = None
    openrouter_id: str | None = None
    license_name: str = "Unknown"
    license_tier: LicenseTier = "unknown"
    commercial_use_allowed: bool | None = None
    lineage: LineageInfo
    benchmark_status: BenchmarkStatus
    composite_intelligence_score: float | None = None
    frontier_parity_pct: float | None = None
    epoch_eci: float | None = None
    lmarena_elo: float | None = None
    livebench_avg: float | None = None
    gpqa_diamond: float | None = None
    swe_bench_verified: float | None = None
    math_level_5: float | None = None
    benchmarks: list[BenchmarkCitation] = Field(default_factory=list)
    hardware: HardwareProfile
    tco: TcoComparison
    downloads_30d: int | None = None
    likes: int | None = None
    trending_score: float | None = None
    external_links: dict[str, str] = Field(default_factory=dict)
    summary: str | None = None


class BenchmarkSourceInfo(BaseModel):
    """Provenance and live ingestion status for a 3rd-party benchmark or catalog source."""

    id: str
    name: str
    organization: str
    category: Literal["3rd_party_benchmark", "market_catalog", "model_hub", "social_radar"]
    methodology: str
    independence_note: str
    url: str
    api_endpoint: str
    status: Literal["live", "cached", "api_key_required", "error"]
    records_ingested: int = 0
    last_updated: str | None = None
    refresh_tier: str
    error_message: str | None = None


class FrontierReference(BaseModel):
    """Closed-weight frontier benchmark ceilings used to quantify open-weight parity."""

    epoch_top_closed_model: str
    epoch_top_closed_eci: float
    epoch_top_open_model: str
    epoch_top_open_eci: float
    lmarena_top_closed_model: str
    lmarena_top_closed_elo: float
    lmarena_top_open_model: str
    lmarena_top_open_elo: float
    closed_frontier_blended_per_1m_usd: float
    frontier_parity_pct: float


class ScheduleTier(BaseModel):
    """Configuration for one tier of the automated market monitoring cadence."""

    id: str
    name: str
    cadence_label: str
    cron_expression: str
    interval_hours: int = Field(ge=1, le=720)
    sources: list[str]
    purpose: str
    rationale: str
    next_run_utc: str
    last_run_utc: str | None = None
    enabled: bool = True


class ScheduleConfig(BaseModel):
    """Complete 3-tier monitoring schedule and flash-alert policy."""

    recommended_strategy_summary: str
    tiers: list[ScheduleTier]
    flash_alert_rules: list[str]
    updated_at: str


class ScheduleTierPatch(BaseModel):
    """Partial update payload for a single schedule tier."""

    id: str
    enabled: bool | None = None
    interval_hours: int | None = Field(default=None, ge=1, le=720)


class ScheduleUpdateRequest(BaseModel):
    """Request body for PUT /api/schedule."""

    tiers: list[ScheduleTierPatch]


class MarketAlert(BaseModel):
    """Actionable CFO / CISO market or governance alert."""

    severity: Literal["info", "warning", "critical"]
    category: Literal[
        "frontier_release",
        "governance_abliterated",
        "license_risk",
        "cost_shift",
    ]
    title: str
    detail: str
    model_id: str | None = None


class ReportDelta(BaseModel):
    """Week-over-week or run-over-run differences against the prior snapshot."""

    previous_snapshot_id: str | None = None
    new_models_count: int = 0
    new_model_names: list[str] = Field(default_factory=list)
    new_abliterated_count: int = 0
    frontier_parity_change_pct: float | None = None


class ExecutiveSummary(BaseModel):
    """Boardroom-level summary metrics, top picks, and CFO takeaways."""

    headline: str
    generated_for: str = "Chief Financial Officer & AI Capital Allocation Committee"
    total_models_tracked: int
    benchmarked_models_count: int
    lineage_counts: dict[str, int]
    license_tier_counts: dict[str, int]
    country_counts: dict[str, int]
    frontier_parity_pct: float
    best_enterprise_native_pick: dict | None = None
    best_value_pick: dict | None = None
    lowest_cost_capable_pick: dict | None = None
    abliterated_alert_count: int
    key_takeaways: list[str]
    glossary_notes: dict[str, str]


class BotLlmInfo(BaseModel):
    """Configuration and runtime telemetry for the bot's local Nemotron 24GB analyst LLM."""

    model_name: str = "NVIDIA Nemotron 3.5 Bolt 74B-A9B (24GB IQ2)"
    hf_repo: str = "nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-GGUF"
    gguf_file: str = "NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB.gguf"
    drafter_repo: str = "nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-LiLiCorr-GGUF"
    vram_target_gb: int = 24
    architecture: str = (
        "Hybrid Mamba-2 + Transformer LatentMoE (74B total / 9B active, native 2-bit QAT/IQ2)"
    )
    license_name: str = "OpenMDW-1.1"
    endpoint_url: str
    configured_model_id: str
    status: Literal["live_local_llm", "offline_fallback", "disabled", "error"]
    latency_ms: int | None = None
    cfo_memo_narrative: str | None = None
    recommended_actions: list[str] = Field(default_factory=list)
    fallback_reason: str | None = None


class BotAskRequest(BaseModel):
    """Question submitted by the CFO to the local Nemotron 24GB analyst."""

    question: str = Field(min_length=3, max_length=1000)


class BotAskResponse(BaseModel):
    """Grounded CFO analyst answer from Nemotron 24GB or deterministic fallback."""

    question: str
    answer: str
    model_name: str
    status: Literal["live_local_llm", "offline_fallback", "disabled", "error"]
    latency_ms: int | None = None
    cited_model_ids: list[str] = Field(default_factory=list)


VerdictType = Literal[
    "market_moving",
    "credible_watchlist",
    "unverified_early",
    "likely_hype",
]
SignalChannel = Literal[
    "x_api_v2",
    "x_rss_feed",
    "x_oembed_manual",
    "public_social_radar",
]


class XRadarConfig(BaseModel):
    """Persistent opt-in configuration for X.com and public social launch monitoring."""

    enabled: bool = True
    watched_handles: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    rss_feed_urls: list[str] = Field(default_factory=list)
    include_public_fallback: bool = True
    x_api_configured: bool = False
    active_mode: Literal["x_api_v2", "x_rss_feed", "public_social_radar", "disabled"] = (
        "public_social_radar"
    )
    updated_at: str


class XRadarConfigUpdate(BaseModel):
    """Partial update payload for PUT /api/x-radar/config."""

    enabled: bool | None = None
    watched_handles: list[str] | None = None
    keywords: list[str] | None = None
    rss_feed_urls: list[str] | None = None
    include_public_fallback: bool | None = None


class VerificationCheck(BaseModel):
    """Single evidence check executed by the Hype vs. Market-Moving Subagent."""

    key: str
    label: str
    passed: bool
    score: int
    max_score: int
    evidence: str


class VerifiedXSignal(BaseModel):
    """Social/X.com model signal audited by the verification subagent."""

    signal_id: str
    channel: SignalChannel
    author_handle: str
    source_label: str
    post_url: str
    posted_at: str | None = None
    post_text: str
    engagement: dict[str, int] = Field(default_factory=dict)
    extracted_model_name: str
    matched_hf_id: str | None = None
    matched_catalog_model_id: str | None = None
    verdict: VerdictType
    market_impact_score: int = Field(ge=0, le=100)
    hype_risk_score: int = Field(ge=0, le=100)
    confidence: Literal["high", "medium", "low"]
    checks: list[VerificationCheck] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    subagent_rationale: str
    cfo_action: str
    verified_by: str
    verified_at: str


class VerifyPostRequest(BaseModel):
    """Manual X.com post URL or model rumor payload for on-demand subagent verification."""

    post_url: str | None = None
    post_text: str | None = None
    author_handle: str | None = None
    model_hint: str | None = None


class MarketReport(BaseModel):
    """Root report artifact served by FastAPI and exported to Markdown/CSV."""

    report_id: str
    generated_at: str
    report_period: str
    executive_summary: ExecutiveSummary
    frontier_reference: FrontierReference
    sources: list[BenchmarkSourceInfo]
    alerts: list[MarketAlert]
    delta: ReportDelta
    schedule: ScheduleConfig
    bot_llm: BotLlmInfo | None = None
    x_radar_config: XRadarConfig | None = None
    x_signals: list[VerifiedXSignal] = Field(default_factory=list)
    models: list[ModelRecord]


class SnapshotSummary(BaseModel):
    """Metadata summary for a persisted historical report snapshot."""

    report_id: str
    generated_at: str
    total_models_tracked: int
    benchmarked_models_count: int
    frontier_parity_pct: float


class BotStatusResponse(BaseModel):
    """Operational telemetry returned by GET /api/bot/status."""

    is_running_scan: bool
    last_scan_started_at: str | None = None
    last_scan_finished_at: str | None = None
    last_report_id: str | None = None
    last_error: str | None = None
    scheduler_active: bool
    schedule: ScheduleConfig
    bot_llm: BotLlmInfo | None = None
