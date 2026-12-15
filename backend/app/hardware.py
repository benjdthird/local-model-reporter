"""Hardware VRAM sizing, CapEx/Cloud OpEx mapping, and Build-vs-Buy TCO modeling."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.schemas import (
    DeploymentTier,
    HardwarePrecisionOption,
    HardwareProfile,
    PrecisionLabel,
    TcoComparison,
)


@dataclass(frozen=True)
class HardwareSpec:
    """Reference enterprise GPU topology pricing and performance spec (2026 rates)."""

    max_vram_gb: float
    recommended_hardware: str
    gpu_count: int
    gpu_model: str
    vram_per_gpu_gb: int
    total_cluster_vram_gb: int
    mem_bandwidth_gb_s: float
    est_capex_usd: int
    est_hourly_cloud_usd: float
    est_power_kw: float
    deployment_tier: DeploymentTier


# Ordered from smallest workstation card to multi-node rack slices.
HARDWARE_CATALOG: tuple[HardwareSpec, ...] = (
    HardwareSpec(
        max_vram_gb=28.0,
        recommended_hardware="1x NVIDIA RTX 5090 (32GB)",
        gpu_count=1,
        gpu_model="RTX 5090",
        vram_per_gpu_gb=32,
        total_cluster_vram_gb=32,
        mem_bandwidth_gb_s=1792.0,
        est_capex_usd=2_500,
        est_hourly_cloud_usd=0.55,
        est_power_kw=0.58,
        deployment_tier="workstation",
    ),
    HardwareSpec(
        max_vram_gb=74.0,
        recommended_hardware="1x NVIDIA H100 80GB SXM",
        gpu_count=1,
        gpu_model="H100 SXM",
        vram_per_gpu_gb=80,
        total_cluster_vram_gb=80,
        mem_bandwidth_gb_s=3350.0,
        est_capex_usd=30_000,
        est_hourly_cloud_usd=2.40,
        est_power_kw=0.70,
        deployment_tier="single_gpu",
    ),
    HardwareSpec(
        max_vram_gb=132.0,
        recommended_hardware="1x NVIDIA H200 141GB SXM",
        gpu_count=1,
        gpu_model="H200 SXM",
        vram_per_gpu_gb=141,
        total_cluster_vram_gb=141,
        mem_bandwidth_gb_s=4800.0,
        est_capex_usd=38_000,
        est_hourly_cloud_usd=3.20,
        est_power_kw=0.70,
        deployment_tier="single_gpu",
    ),
    HardwareSpec(
        max_vram_gb=172.0,
        recommended_hardware="1x NVIDIA B200 180GB",
        gpu_count=1,
        gpu_model="B200 SXM",
        vram_per_gpu_gb=180,
        total_cluster_vram_gb=180,
        mem_bandwidth_gb_s=8000.0,
        est_capex_usd=48_000,
        est_hourly_cloud_usd=4.50,
        est_power_kw=1.00,
        deployment_tier="single_gpu",
    ),
    HardwareSpec(
        max_vram_gb=270.0,
        recommended_hardware="2x NVIDIA H200 141GB (282GB)",
        gpu_count=2,
        gpu_model="H200 SXM",
        vram_per_gpu_gb=141,
        total_cluster_vram_gb=282,
        mem_bandwidth_gb_s=9600.0,
        est_capex_usd=82_000,
        est_hourly_cloud_usd=6.40,
        est_power_kw=1.40,
        deployment_tier="multi_gpu_node",
    ),
    HardwareSpec(
        max_vram_gb=540.0,
        recommended_hardware="4x NVIDIA H200 141GB (564GB)",
        gpu_count=4,
        gpu_model="H200 SXM",
        vram_per_gpu_gb=141,
        total_cluster_vram_gb=564,
        mem_bandwidth_gb_s=19200.0,
        est_capex_usd=165_000,
        est_hourly_cloud_usd=12.80,
        est_power_kw=2.80,
        deployment_tier="multi_gpu_node",
    ),
    HardwareSpec(
        max_vram_gb=1080.0,
        recommended_hardware="1x HGX H200 Node (8x 141GB = 1,128GB)",
        gpu_count=8,
        gpu_model="H200 SXM",
        vram_per_gpu_gb=141,
        total_cluster_vram_gb=1128,
        mem_bandwidth_gb_s=38400.0,
        est_capex_usd=340_000,
        est_hourly_cloud_usd=24.50,
        est_power_kw=6.50,
        deployment_tier="hgx_8gpu",
    ),
    HardwareSpec(
        max_vram_gb=1380.0,
        recommended_hardware="1x HGX B200 Node (8x 180GB = 1,440GB)",
        gpu_count=8,
        gpu_model="B200 SXM",
        vram_per_gpu_gb=180,
        total_cluster_vram_gb=1440,
        mem_bandwidth_gb_s=64000.0,
        est_capex_usd=430_000,
        est_hourly_cloud_usd=34.00,
        est_power_kw=10.20,
        deployment_tier="hgx_8gpu",
    ),
    HardwareSpec(
        max_vram_gb=2760.0,
        recommended_hardware="2x HGX B200 Nodes (16x 180GB = 2,880GB)",
        gpu_count=16,
        gpu_model="B200 SXM",
        vram_per_gpu_gb=180,
        total_cluster_vram_gb=2880,
        mem_bandwidth_gb_s=128000.0,
        est_capex_usd=860_000,
        est_hourly_cloud_usd=68.00,
        est_power_kw=20.40,
        deployment_tier="multi_node_cluster",
    ),
)

LARGEST_SPEC = HardwareSpec(
    max_vram_gb=float("inf"),
    recommended_hardware="NVIDIA GB200 NVL72 Rack Slice (36x B200 = 6,480GB)",
    gpu_count=36,
    gpu_model="GB200 NVL72",
    vram_per_gpu_gb=180,
    total_cluster_vram_gb=6480,
    mem_bandwidth_gb_s=288000.0,
    est_capex_usd=1_950_000,
    est_hourly_cloud_usd=145.00,
    est_power_kw=48.00,
    deployment_tier="multi_node_cluster",
)

PRECISION_BYTES: tuple[tuple[PrecisionLabel, float], ...] = (
    ("FP16/BF16", 2.0),
    ("FP8", 1.0),
    ("INT4 (Q4_K_M)", 0.55),
)

HOURS_PER_MONTH = 720

_MOE_PATTERN = re.compile(
    r"(?<![a-z0-9])(\d+(?:\.\d+)?)\s*[bB]\s*[-_/]?\s*[aA](\d+(?:\.\d+)?)\s*[bB](?![a-z0-9])"
)
_DENSE_PATTERN = re.compile(r"(?<![a-z0-9.])(\d+(?:\.\d+)?)\s*[bB](?![a-z0-9])")


_IQ2_24GB_RE = re.compile(
    r"(?:nemotron.*bolt.*74b.*24gb|iq2.*24gb|74b[-_ ]a9b[-_ ]24gb)",
    re.IGNORECASE,
)


def detect_native_iq2_24gb(*texts: str | None) -> bool:
    """Return True when a model is specifically distributed with native 2-bit QAT for 24GB GPUs."""
    combined = " ".join(t for t in texts if t)
    return bool(combined and _IQ2_24GB_RE.search(combined))


def parse_params_from_text(*texts: str | None) -> tuple[float | None, float | None]:
    """Extract (total_params_b, active_params_b) from model identifiers or titles."""
    combined = " ".join(t for t in texts if t)
    if not combined:
        return None, None

    moe_match = _MOE_PATTERN.search(combined)
    if moe_match:
        total_b = float(moe_match.group(1))
        active_b = float(moe_match.group(2))
        if 0.5 <= total_b <= 10_000 and 0.1 <= active_b <= total_b:
            return total_b, active_b

    dense_matches = [float(m.group(1)) for m in _DENSE_PATTERN.finditer(combined)]
    valid = [v for v in dense_matches if 0.5 <= v <= 10_000]
    if valid:
        total_b = max(valid)
        return total_b, total_b

    return None, None


def resolve_parameter_counts(
    epoch_params: float | None = None,
    epoch_active_params: float | None = None,
    hf_total_params: float | None = None,
    *name_candidates: str | None,
) -> tuple[float | None, float | None, bool, str]:
    """Resolve parameter counts in billions using verified Epoch/HF metadata then name fallback."""
    if epoch_params and epoch_params > 0:
        total_b = round(epoch_params / 1e9, 2)
        if epoch_active_params and epoch_active_params > 0:
            active_b = round(epoch_active_params / 1e9, 2)
        else:
            _, parsed_active = parse_params_from_text(*name_candidates)
            active_b = parsed_active if parsed_active and parsed_active <= total_b else total_b
        is_moe = active_b < total_b * 0.85
        return total_b, active_b, is_moe, "epoch_ai"

    if hf_total_params and hf_total_params > 0:
        total_b = round(hf_total_params / 1e9, 2)
        parsed_total, parsed_active = parse_params_from_text(*name_candidates)
        if parsed_active and parsed_total and parsed_active < parsed_total * 0.85:
            ratio = parsed_active / parsed_total
            active_b = round(total_b * ratio, 2)
            return total_b, active_b, True, "huggingface_metadata"
        return total_b, total_b, False, "huggingface_metadata"

    parsed_total, parsed_active = parse_params_from_text(*name_candidates)
    if parsed_total is not None:
        active_b = parsed_active if parsed_active is not None else parsed_total
        is_moe = active_b < parsed_total * 0.85
        return round(parsed_total, 2), round(active_b, 2), is_moe, "model_id_parsed"

    return None, None, False, "unknown"


def _select_hardware_spec(total_vram_gb: float) -> HardwareSpec:
    for spec in HARDWARE_CATALOG:
        if total_vram_gb <= spec.max_vram_gb:
            return spec
    return LARGEST_SPEC


def estimate_hardware_profile(
    total_params_b: float | None,
    active_params_b: float | None,
    is_moe: bool,
    param_source: str,
    context_length: int | None = None,
    is_native_iq2_24gb: bool = False,
) -> HardwareProfile:
    """Compute realistic enterprise GPU requirements across FP16, FP8, INT4, and optional 24GB IQ2 QAT."""
    if total_params_b is None or total_params_b <= 0:
        return HardwareProfile(
            total_params_b=None,
            active_params_b=None,
            is_moe=False,
            param_source=param_source,
            context_length=context_length,
            recommended_production_precision="FP8",
            options=[],
            min_vram_gb=None,
            min_monthly_cloud_opex_usd=None,
            min_capex_usd=None,
        )

    eff_active = active_params_b if active_params_b and active_params_b > 0 else total_params_b
    # Scale KV-cache memory conservatively for an enterprise serving pool (32k ctx, 8 streams).
    kv_cache_vram_gb = round(max(2.0, min(64.0, 0.12 * total_params_b + 4.0)), 1)

    options: list[HardwarePrecisionOption] = []
    for precision, bytes_per_param in PRECISION_BYTES:
        weights_vram_gb = round(total_params_b * bytes_per_param, 1)
        overhead_vram_gb = round(0.15 * (weights_vram_gb + kv_cache_vram_gb), 1)
        total_vram_gb = round(weights_vram_gb + kv_cache_vram_gb + overhead_vram_gb, 1)
        spec = _select_hardware_spec(total_vram_gb)

        # Memory-bandwidth bound autoregressive decode throughput scaled by 0.55 serving efficiency
        # and inter-GPU communication factor for multi-GPU tensor parallelism.
        tp_efficiency = 1.0 if spec.gpu_count == 1 else max(0.45, 0.85 - 0.02 * spec.gpu_count)
        raw_tps = (spec.mem_bandwidth_gb_s / max(0.8, eff_active * bytes_per_param)) * 0.55 * tp_efficiency
        est_tps = int(max(8, min(420, round(raw_tps))))

        monthly_opex = int(round(spec.est_hourly_cloud_usd * HOURS_PER_MONTH))
        options.append(
            HardwarePrecisionOption(
                precision=precision,
                weights_vram_gb=weights_vram_gb,
                kv_cache_vram_gb=kv_cache_vram_gb,
                overhead_vram_gb=overhead_vram_gb,
                total_vram_gb=total_vram_gb,
                recommended_hardware=spec.recommended_hardware,
                gpu_count=spec.gpu_count,
                gpu_model=spec.gpu_model,
                vram_per_gpu_gb=spec.vram_per_gpu_gb,
                total_cluster_vram_gb=spec.total_cluster_vram_gb,
                est_capex_usd=spec.est_capex_usd,
                est_monthly_cloud_opex_usd=monthly_opex,
                est_hourly_cloud_usd=spec.est_hourly_cloud_usd,
                est_power_kw=spec.est_power_kw,
                est_tokens_per_sec=est_tps,
                deployment_tier=spec.deployment_tier,
            )
        )

    iq2_opt: HardwarePrecisionOption | None = None
    if is_native_iq2_24gb:
        # Native 2-bit QAD/IQ2 expert compression with compact Mamba-2 hybrid q8_0 KV cache
        iq2_bpp = 0.29
        iq2_weights = round(total_params_b * iq2_bpp, 1)
        iq2_kv = 2.0
        iq2_overhead = round(max(0.5, 24.0 - iq2_weights - iq2_kv), 1)
        iq2_total = round(iq2_weights + iq2_kv + iq2_overhead, 1)
        ws_spec = HARDWARE_CATALOG[0]
        raw_iq2_tps = (ws_spec.mem_bandwidth_gb_s / max(0.8, eff_active * iq2_bpp)) * 0.30
        iq2_tps = int(max(45, min(180, round(raw_iq2_tps))))
        iq2_opt = HardwarePrecisionOption(
            precision="IQ2 (2-bit QAT · 24GB)",
            weights_vram_gb=iq2_weights,
            kv_cache_vram_gb=iq2_kv,
            overhead_vram_gb=iq2_overhead,
            total_vram_gb=iq2_total,
            recommended_hardware="1x NVIDIA RTX 4090 / RTX 5090 (24–32GB)",
            gpu_count=1,
            gpu_model="RTX 4090 / 5090",
            vram_per_gpu_gb=24,
            total_cluster_vram_gb=24,
            est_capex_usd=ws_spec.est_capex_usd,
            est_monthly_cloud_opex_usd=int(round(ws_spec.est_hourly_cloud_usd * HOURS_PER_MONTH)),
            est_hourly_cloud_usd=ws_spec.est_hourly_cloud_usd,
            est_power_kw=ws_spec.est_power_kw,
            est_tokens_per_sec=iq2_tps,
            deployment_tier="workstation",
        )
        options.append(iq2_opt)

    fp8_opt = next((o for o in options if o.precision == "FP8"), options[0])
    int4_opt = next((o for o in options if o.precision == "INT4 (Q4_K_M)"), options[-1])
    if iq2_opt is not None:
        rec_precision = iq2_opt.precision
        min_vram = iq2_opt.total_vram_gb
        prod_opex = iq2_opt.est_monthly_cloud_opex_usd
        prod_capex = iq2_opt.est_capex_usd
    else:
        rec_precision = (
            "INT4 (Q4_K_M)"
            if int4_opt.deployment_tier == "workstation" and total_params_b <= 35
            else "FP8"
        )
        min_vram = int4_opt.total_vram_gb
        prod_opex = fp8_opt.est_monthly_cloud_opex_usd
        prod_capex = fp8_opt.est_capex_usd

    return HardwareProfile(
        total_params_b=round(total_params_b, 2),
        active_params_b=round(eff_active, 2),
        is_moe=is_moe,
        param_source=param_source,
        context_length=context_length,
        recommended_production_precision=rec_precision,
        options=options,
        min_vram_gb=min_vram,
        min_monthly_cloud_opex_usd=prod_opex,
        min_capex_usd=prod_capex,
    )


def build_tco_comparison(
    hardware: HardwareProfile,
    prompt_per_1m_usd: float | None,
    completion_per_1m_usd: float | None,
    closed_frontier_blended_per_1m_usd: float,
) -> TcoComparison:
    """Compute Build-vs-Buy monthly token break-even and annual CFO savings."""
    blended_api: float | None = None
    if prompt_per_1m_usd is not None and completion_per_1m_usd is not None:
        blended_api = round(0.75 * prompt_per_1m_usd + 0.25 * completion_per_1m_usd, 4)

    # Prefer FP8 dedicated cloud OpEx as the standard enterprise production baseline.
    prod_opt = next(
        (o for o in hardware.options if o.precision == hardware.recommended_production_precision),
        hardware.options[0] if hardware.options else None,
    )
    self_host_opex = prod_opt.est_monthly_cloud_opex_usd if prod_opt else None

    comparison_rate = blended_api if (blended_api and blended_api > 0) else closed_frontier_blended_per_1m_usd

    breakeven_m: float | None = None
    savings_500m: int | None = None
    savings_2b: int | None = None

    if self_host_opex is not None and comparison_rate > 0:
        breakeven_m = round(self_host_opex / comparison_rate, 1)
        savings_500m = int(round((500.0 * closed_frontier_blended_per_1m_usd - self_host_opex) * 12))
        savings_2b = int(round((2000.0 * closed_frontier_blended_per_1m_usd - self_host_opex) * 12))

    if self_host_opex is None:
        recommendation = "Verify parameter count on model card before capital budgeting."
    elif blended_api is not None and blended_api > 0:
        or_breakeven = round(self_host_opex / blended_api, 1)
        if or_breakeven <= 250:
            recommendation = (
                f"Self-host at >= {or_breakeven:,.0f}M tokens/mo vs. OpenRouter API "
                f"(${blended_api:.2f}/1M); use API below that threshold."
            )
        else:
            recommendation = (
                f"Buy managed OpenRouter API (${blended_api:.2f}/1M) below {or_breakeven:,.0f}M tokens/mo; "
                f"self-host dedicated {prod_opt.gpu_model if prod_opt else 'GPU'} only for strict data residency or >{or_breakeven:,.0f}M/mo."
            )
    else:
        recommendation = (
            f"Self-host break-even vs. closed frontier (${closed_frontier_blended_per_1m_usd:.2f}/1M): "
            f"{breakeven_m:,.0f}M tokens/mo."
        )

    return TcoComparison(
        openrouter_prompt_per_1m_usd=round(prompt_per_1m_usd, 4) if prompt_per_1m_usd is not None else None,
        openrouter_completion_per_1m_usd=round(completion_per_1m_usd, 4) if completion_per_1m_usd is not None else None,
        blended_api_per_1m_usd=blended_api,
        closed_frontier_blended_per_1m_usd=round(closed_frontier_blended_per_1m_usd, 4),
        self_host_monthly_opex_usd=self_host_opex,
        breakeven_monthly_tokens_m=breakeven_m,
        annual_savings_at_500m_tokens_mo_usd=savings_500m,
        annual_savings_at_2b_tokens_mo_usd=savings_2b,
        recommendation=recommendation,
    )
