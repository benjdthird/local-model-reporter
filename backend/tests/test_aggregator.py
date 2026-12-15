"""Unit tests for entity normalization, composite scoring, and non-fabrication rules."""

from app.aggregator import _WorkingModel, _compute_composite_score, _match_open_record
from app.collectors.utils import normalize_model_key


def test_normalize_model_key_preserves_variants():
    assert normalize_model_key("deepseek-ai/DeepSeek-V4.1-Flash-1214") == "deepseekv41flash1214"
    assert normalize_model_key("DeepSeek V4.1 Flash") != normalize_model_key("DeepSeek V4.1 Pro")
    assert normalize_model_key("Qwen3.8-27B") != normalize_model_key("Qwen3.8-27B-Abliterated")


def test_matching_never_merges_abliterated_into_native():
    native = _WorkingModel(
        key=normalize_model_key("Qwen3.8-27B"),
        display_name="Qwen3.8-27B",
        organization="Qwen",
    )
    records = {native.key: native}
    assert _match_open_record("Qwen3.8-27B-Abliterated-GGUF", records, allow_substring=True) is None
    assert _match_open_record("Qwen3.8-27B", records, allow_substring=True) is native


def test_composite_score_none_without_benchmarks():
    empty = _WorkingModel(key="untested", display_name="Untested-7B", organization="Org")
    assert _compute_composite_score(empty, 172.0, 1538.0) is None

    benchmarked = _WorkingModel(
        key="tested",
        display_name="Tested-70B",
        organization="Org",
        epoch_eci=158.0,
        lmarena_elo=1475.0,
        livebench_avg=82.0,
    )
    score = _compute_composite_score(benchmarked, 172.0, 1538.0)
    assert score is not None
    assert 75.0 <= score <= 95.0
