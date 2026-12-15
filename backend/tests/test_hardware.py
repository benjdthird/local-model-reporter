"""Unit tests for hardware sizing, MoE throughput, and TCO break-even calculations."""

from app.hardware import (
    build_tco_comparison,
    estimate_hardware_profile,
    parse_params_from_text,
    resolve_parameter_counts,
)


def test_parse_moe_and_dense_params():
    assert parse_params_from_text("DeepSeek-671B-A37B-Instruct") == (671.0, 37.0)
    assert parse_params_from_text("Qwen3-30B-A3B") == (30.0, 3.0)
    assert parse_params_from_text("Qwen3.8-27B-Heretic") == (27.0, 27.0)


def test_small_dense_workstation_sizing():
    total_b, active_b, is_moe, src = resolve_parameter_counts(None, None, None, "Nanbeige4.3-3B")
    assert (total_b, active_b, is_moe, src) == (3.0, 3.0, False, "model_id_parsed")
    hw = estimate_hardware_profile(total_b, active_b, is_moe, src, context_length=32768)
    assert len(hw.options) == 3
    int4_opt = next(o for o in hw.options if o.precision == "INT4 (Q4_K_M)")
    assert int4_opt.deployment_tier == "workstation"
    assert "RTX 5090" in int4_opt.recommended_hardware
    assert hw.min_vram_gb is not None and hw.min_vram_gb < 15.0


def test_large_moe_cluster_sizing_and_throughput():
    total_b, active_b, is_moe, src = resolve_parameter_counts(
        552e9, 16e9, None, "DeepSeek V4.1 Flash"
    )
    assert is_moe is True
    assert total_b == 552.0
    assert active_b == 16.0
    hw = estimate_hardware_profile(total_b, active_b, is_moe, src)
    fp8_opt = next(o for o in hw.options if o.precision == "FP8")
    assert fp8_opt.gpu_count == 8
    assert fp8_opt.deployment_tier == "hgx_8gpu"
    assert fp8_opt.est_tokens_per_sec >= 80


def test_tco_breakeven_calculation():
    hw = estimate_hardware_profile(32.0, 32.0, False, "model_id_parsed")
    tco = build_tco_comparison(
        hardware=hw,
        prompt_per_1m_usd=0.60,
        completion_per_1m_usd=1.80,
        closed_frontier_blended_per_1m_usd=6.00,
    )
    assert tco.blended_api_per_1m_usd == 0.9
    assert tco.self_host_monthly_opex_usd is not None
    assert tco.breakeven_monthly_tokens_m is not None
    assert tco.annual_savings_at_2b_tokens_mo_usd is not None
    assert tco.annual_savings_at_2b_tokens_mo_usd > 0
