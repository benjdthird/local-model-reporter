"""Unit and API tests for NVIDIA Nemotron 3.5 Bolt 74B-A9B (24GB) analyst & hardware sizing."""

import json
import os

os.environ["DISABLE_BACKGROUND_SCHEDULER"] = "1"

import httpx
import pytest
from fastapi.testclient import TestClient

from app import aggregator, main
from app.hardware import (
    build_tco_comparison,
    detect_native_iq2_24gb,
    estimate_hardware_profile,
)
from app.lineage import classify_lineage
from app.llm_analyst import ask_cfo_analyst, synthesize_cfo_briefing
from app.scheduler import default_schedule_config
from app.schemas import (
    BenchmarkCitation,
    BenchmarkSourceInfo,
    ExecutiveSummary,
    FrontierReference,
    MarketAlert,
    MarketReport,
    ModelRecord,
    ReportDelta,
)


def _sample_report() -> MarketReport:
    hw = estimate_hardware_profile(
        74.0,
        9.0,
        True,
        "model_id_parsed",
        262144,
        is_native_iq2_24gb=True,
    )
    tco = build_tco_comparison(hw, None, None, 4.5)
    lineage = classify_lineage(
        model_id="nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-GGUF",
        display_name="NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-GGUF",
        organization="nvidia",
        tags=["gguf", "nemotron-3.5"],
        base_model="nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16",
        base_model_relation="quantized",
        license_tier="custom_open",
    )
    model = ModelRecord(
        id="nvidia-nemotron-3-5-bolt-74b-a9b-24gb-gguf",
        display_name="NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-GGUF",
        organization="nvidia",
        license_name="openmdw-1.1",
        license_tier="custom_open",
        commercial_use_allowed=True,
        lineage=lineage,
        benchmark_status="verified_3rd_party",
        composite_intelligence_score=82.0,
        frontier_parity_pct=82.0,
        gpqa_diamond=86.4,
        benchmarks=[
            BenchmarkCitation(
                source_id="epoch_ai",
                source_name="Epoch AI",
                organization="Epoch AI",
                metric_name="GPQA Diamond",
                score=86.4,
                unit="%",
                scale_max=100.0,
                measured_date="2026-10-15",
                url="https://epoch.ai/benchmarks",
            )
        ],
        hardware=hw,
        tco=tco,
    )
    return MarketReport(
        report_id="20261215-030000",
        generated_at="2026-12-15T03:00:00+00:00",
        report_period="December 2026 Market Snapshot",
        executive_summary=ExecutiveSummary(
            headline="Sample Nemotron 24GB report",
            total_models_tracked=1,
            benchmarked_models_count=1,
            lineage_counts={"native": 0, "fine-tuned": 0, "derivative": 1, "abliterated": 0},
            license_tier_counts={"custom_open": 1},
            country_counts={"United States": 1},
            frontier_parity_pct=82.0,
            abliterated_alert_count=0,
            key_takeaways=["Nemotron Bolt fits 24GB"],
            glossary_notes={"abliterated": "Refusal-ablated"},
        ),
        frontier_reference=FrontierReference(
            epoch_top_closed_model="Closed Frontier",
            epoch_top_closed_eci=172.0,
            epoch_top_open_model="Open Top",
            epoch_top_open_eci=160.0,
            lmarena_top_closed_model="Closed Arena",
            lmarena_top_closed_elo=1538.0,
            lmarena_top_open_model="Open Arena",
            lmarena_top_open_elo=1492.0,
            closed_frontier_blended_per_1m_usd=4.5,
            frontier_parity_pct=88.5,
        ),
        sources=[
            BenchmarkSourceInfo(
                id="huggingface",
                name="Hugging Face",
                organization="Hugging Face",
                category="model_hub",
                methodology="Hub API",
                independence_note="Registry",
                url="https://huggingface.co",
                api_endpoint="https://huggingface.co/api/models",
                status="live",
                records_ingested=1,
                refresh_tier="Tier 1",
            )
        ],
        alerts=[
            MarketAlert(
                severity="info",
                category="frontier_release",
                title="Test",
                detail="Test",
            )
        ],
        delta=ReportDelta(),
        schedule=default_schedule_config(),
        models=[model],
    )


def test_nemotron_bolt_24gb_iq2_hardware_sizing():
    assert detect_native_iq2_24gb("nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-GGUF") is True
    assert detect_native_iq2_24gb("Qwen/Qwen3.8-27B") is False

    hw = estimate_hardware_profile(
        74.0,
        9.0,
        True,
        "model_id_parsed",
        262144,
        is_native_iq2_24gb=True,
    )
    assert hw.recommended_production_precision == "IQ2 (2-bit QAT · 24GB)"
    iq2 = next(o for o in hw.options if o.precision == "IQ2 (2-bit QAT · 24GB)")
    assert iq2.total_vram_gb <= 24.5
    assert iq2.deployment_tier == "workstation"
    assert hw.min_vram_gb is not None and hw.min_vram_gb <= 24.5


@pytest.mark.anyio
async def test_synthesize_cfo_briefing_live_mock_with_think_block(monkeypatch):
    monkeypatch.setenv("BOT_LLM_BASE_URL", "http://127.0.0.1:18080/v1")
    monkeypatch.setenv("BOT_LLM_MODEL", "NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB")
    monkeypatch.setenv("BOT_LLM_ENABLED", "true")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(
                200,
                json={"data": [{"id": "NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB"}]},
            )
        if request.url.path.endswith("/chat/completions"):
            content = (
                "<think>Checking parity and 24GB hardware math...</think>\n```json\n"
                + json.dumps(
                    {
                        "executive_headline": "Open weights hit 88.5% parity; 24GB Bolt enables zero-CapEx edge ops.",
                        "cfo_memo_narrative": "Open-weight models cover 88.5% of frontier capability while cutting unit costs.",
                        "key_takeaways": ["Takeaway A", "Takeaway B"],
                        "recommended_actions": ["Action 1", "Action 2", "Action 3"],
                    }
                )
                + "\n```"
            )
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": content}}]},
            )
        return httpx.Response(404)

    rep = _sample_report()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        info, headline, takeaways = await synthesize_cfo_briefing(
            client,
            frontier_ref=rep.frontier_reference,
            models=rep.models,
            alerts=rep.alerts,
            delta=rep.delta,
            best_native=rep.models[0],
            best_value=rep.models[0],
            fallback_headline="Fallback headline",
            fallback_takeaways=["Fallback takeaway"],
        )
    assert info.status == "live_local_llm"
    assert "88.5%" in headline
    assert takeaways == ["Takeaway A", "Takeaway B"]
    assert info.cfo_memo_narrative is not None and "88.5%" in info.cfo_memo_narrative
    assert info.recommended_actions == ["Action 1", "Action 2", "Action 3"]


@pytest.mark.anyio
async def test_synthesize_and_ask_offline_fallback(monkeypatch):
    monkeypatch.setenv("BOT_LLM_BASE_URL", "http://127.0.0.1:19999/v1")
    monkeypatch.setenv("BOT_LLM_ENABLED", "true")

    def fail_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    rep = _sample_report()
    async with httpx.AsyncClient(transport=httpx.MockTransport(fail_handler)) as client:
        info, headline, takeaways = await synthesize_cfo_briefing(
            client,
            frontier_ref=rep.frontier_reference,
            models=rep.models,
            alerts=rep.alerts,
            delta=rep.delta,
            best_native=rep.models[0],
            best_value=rep.models[0],
            fallback_headline="Fallback headline",
            fallback_takeaways=["Fallback takeaway"],
        )
        ans = await ask_cfo_analyst(rep, "Which model fits 24GB VRAM?", client=client)

    assert info.status == "offline_fallback"
    assert headline == "Fallback headline"
    assert takeaways == ["Fallback takeaway"]
    assert info.cfo_memo_narrative is not None
    assert ans.status == "offline_fallback"
    assert "NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-GGUF" in ans.answer


def test_bot_llm_and_ask_api_endpoints(tmp_path, monkeypatch):
    monkeypatch.setattr(aggregator, "DATA_DIR", tmp_path)
    monkeypatch.setattr(aggregator, "SNAPSHOTS_DIR", tmp_path / "snapshots")
    monkeypatch.setattr(aggregator, "LATEST_REPORT_FILE", tmp_path / "latest-report.json")
    (tmp_path / "snapshots").mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("BOT_LLM_ENABLED", "false")

    rep = _sample_report()
    (tmp_path / "latest-report.json").write_text(rep.model_dump_json(), encoding="utf-8")

    with TestClient(main.app) as client:
        llm_resp = client.get("/api/bot/llm")
        assert llm_resp.status_code == 200
        assert llm_resp.json()["vram_target_gb"] == 24
        assert llm_resp.json()["status"] == "disabled"

        ask_resp = client.post("/api/bot/ask", json={"question": "What runs in 24GB?"})
        assert ask_resp.status_code == 200
        assert ask_resp.json()["status"] == "disabled"
        assert "Nemotron" in ask_resp.json()["answer"]
