"""Unit tests for lineage classification and license risk assessment."""

from app.lineage import classify_license, classify_lineage


def test_abliterated_takes_precedence_over_quantized_gguf():
    info = classify_lineage(
        model_id="0bserverx/Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF",
        display_name="Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF",
        organization="0bserverx",
        tags=["gguf", "heretic", "abliterated", "uncensored"],
        base_model="Qwen/Qwen3.8-27B",
        license_tier="permissive",
    )
    assert info.lineage_type == "abliterated"
    assert info.governance_risk == "critical"
    assert "quantized-gguf" in info.secondary_tags
    assert "derivative" in info.secondary_tags
    assert "alliterated" in info.cfo_governance_note.lower()


def test_alliterated_spelling_also_captured_as_abliterated():
    info = classify_lineage(
        model_id="community/Llama-3.3-70B-Alliterated",
        display_name="Llama-3.3-70B-Alliterated",
        organization="community",
        tags=[],
    )
    assert info.lineage_type == "abliterated"
    assert info.governance_risk == "critical"


def test_derivative_distill_and_community_quant():
    distill = classify_lineage(
        model_id="deepseek-ai/DeepSeek-R1-Distill-Qwen-32B",
        display_name="DeepSeek-R1-Distill-Qwen-32B",
        organization="DeepSeek",
        base_model="Qwen/Qwen2.5-32B",
    )
    assert distill.lineage_type == "derivative"
    assert "distilled" in distill.secondary_tags

    quant = classify_lineage(
        model_id="bartowski/Qwen3-32B-GGUF",
        display_name="Qwen3-32B-GGUF",
        organization="bartowski",
        tags=["gguf"],
        base_model="Qwen/Qwen3-32B",
        base_model_relation="quantized",
    )
    assert quant.lineage_type == "derivative"
    assert quant.governance_risk == "elevated"
    assert "quantized-gguf" in quant.secondary_tags


def test_fine_tuned_cross_org_and_explicit_markers():
    hermes = classify_lineage(
        model_id="NousResearch/Hermes-4-70B",
        display_name="Hermes 4 70B",
        organization="NousResearch",
        base_model="meta-llama/Llama-3.3-70B",
        base_model_relation="finetune",
    )
    assert hermes.lineage_type == "fine-tuned"
    assert hermes.governance_risk == "moderate"

    nemotron = classify_lineage(
        model_id="nvidia/Nemotron-Cascade-14B",
        display_name="Nemotron-Cascade 14B",
        organization="Nvidia",
        base_model="Qwen3-14B",
    )
    assert nemotron.lineage_type == "fine-tuned"


def test_native_first_party_release():
    info = classify_lineage(
        model_id="deepseek-ai/DeepSeek-V4.1-Flash-1214",
        display_name="DeepSeek V4.1 Flash 1214",
        organization="DeepSeek",
        tags=["transformers", "safetensors", "fp8", "license:mit"],
        license_tier="permissive",
    )
    assert info.lineage_type == "native"
    assert info.governance_risk == "low"

    same_org_base = classify_lineage(
        model_id="thinkingmachines/Inkling-2-Mini",
        display_name="Inkling 2 Mini",
        organization="Thinking Machines",
        base_model="thinkingmachines/Inkling-2-Mini-Base",
        base_model_relation="finetune",
        license_tier="permissive",
    )
    assert same_org_base.lineage_type == "native"


def test_license_classification():
    assert classify_license("MIT")[1:] == ("permissive", True)
    assert classify_license("Apache 2.0")[1:] == ("permissive", True)
    assert classify_license("Kimi K3 license", "Open weights (non-commercial)")[1:] == (
        "non_commercial",
        False,
    )
    assert classify_license("OpenMDW-1.1", "Open weights (restricted use)")[1:] == (
        "custom_open",
        True,
    )
