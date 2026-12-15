"""Unit and API tests for opt-in X.com radar and Hype vs. Market-Moving Verification Subagent."""

import os

os.environ["DISABLE_BACKGROUND_SCHEDULER"] = "1"

import httpx
import pytest
from fastapi.testclient import TestClient

from app import aggregator, exporters, main
from app.collectors import x_radar
from app.collectors.x_radar import RawXSignal, collect_x_signals, resolve_x_post_input
from app.hardware import build_tco_comparison, estimate_hardware_profile
from app.hype_verifier import verify_single_signal
from app.lineage import classify_lineage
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


def _make_catalog() -> list[ModelRecord]:
    hw = estimate_hardware_profile(552.0, 16.0, True, "epoch_ai", 131072)
    tco = build_tco_comparison(hw, 0.25, 1.0, 4.5)
    native_lin = classify_lineage(
        model_id="deepseek-ai/DeepSeek-V4.1-Flash-1214",
        display_name="DeepSeek V4.1 Flash",
        organization="DeepSeek",
        license_tier="permissive",
    )
    native_model = ModelRecord(
        id="deepseek-ai-deepseek-v4-1-flash-1214",
        display_name="DeepSeek V4.1 Flash",
        organization="DeepSeek",
        country="China",
        release_date="2026-12-14",
        huggingface_id="deepseek-ai/DeepSeek-V4.1-Flash-1214",
        openrouter_id="deepseek/deepseek-v4.1-flash-1214",
        license_name="MIT",
        license_tier="permissive",
        commercial_use_allowed=True,
        lineage=native_lin,
        benchmark_status="verified_3rd_party",
        composite_intelligence_score=86.8,
        frontier_parity_pct=86.8,
        epoch_eci=158.85,
        lmarena_elo=1470.0,
        benchmarks=[
            BenchmarkCitation(
                source_id="epoch_ai",
                source_name="Epoch Capabilities Index (ECI)",
                organization="Epoch AI",
                metric_name="ECI Score",
                score=158.85,
                unit="ECI points",
                scale_max=172.35,
                measured_date="2026-10-17",
                url="https://epoch.ai/benchmarks",
            )
        ],
        hardware=hw,
        tco=tco,
        downloads_30d=489595,
    )

    ab_hw = estimate_hardware_profile(27.0, 27.0, False, "model_id_parsed", 32768)
    ab_lin = classify_lineage(
        model_id="0bserverx/Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF",
        display_name="Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF",
        organization="0bserverx",
        tags=["gguf", "heretic", "abliterated", "uncensored"],
        base_model="Qwen/Qwen3.8-27B",
        license_tier="permissive",
    )
    ab_model = ModelRecord(
        id="0bserverx-qwen3-8-27b-heretic-abliterated-uncensored-gguf",
        display_name="Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF",
        organization="0bserverx",
        huggingface_id="0bserverx/Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF",
        license_name="apache-2.0",
        license_tier="permissive",
        commercial_use_allowed=True,
        lineage=ab_lin,
        benchmark_status="base_inherited_unverified",
        hardware=ab_hw,
        tco=build_tco_comparison(ab_hw, None, None, 4.5),
        downloads_30d=3424166,
    )
    return [native_model, ab_model]


@pytest.mark.anyio
async def test_verifier_identifies_market_moving_native_release(monkeypatch):
    monkeypatch.setenv("BOT_LLM_ENABLED", "false")

    def handler(request: httpx.Request) -> httpx.Response:
        if "deepseek-ai/DeepSeek-V4.1-Flash-1214" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "id": "deepseek-ai/DeepSeek-V4.1-Flash-1214",
                    "author": "deepseek-ai",
                    "downloads": 489595,
                    "likes": 2096,
                    "tags": ["transformers", "safetensors", "license:mit"],
                    "cardData": {"license": "mit"},
                },
            )
        return httpx.Response(404)

    sig = RawXSignal(
        signal_id="x-mm-1",
        channel="x_api_v2",
        author_handle="deepseek_ai",
        source_label="X.com (@deepseek_ai)",
        post_url="https://x.com/deepseek_ai/status/12345",
        posted_at="2026-12-14T15:00:00Z",
        post_text="Releasing DeepSeek-V4.1-Flash-1214 open weights under MIT license: https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214",
    )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        res = await verify_single_signal(client, sig, _make_catalog())

    assert res.verdict == "market_moving"
    assert res.market_impact_score >= 85
    assert res.hype_risk_score <= 20
    assert res.matched_catalog_model_id == "deepseek-ai-deepseek-v4-1-flash-1214"


@pytest.mark.anyio
async def test_verifier_flags_vaporware_teaser_as_likely_hype(monkeypatch):
    monkeypatch.setenv("BOT_LLM_ENABLED", "false")

    def empty_hf(request: httpx.Request) -> httpx.Response:
        if "huggingface.co/api/models" in str(request.url):
            return httpx.Response(200, json=[])
        return httpx.Response(404)

    sig = RawXSignal(
        signal_id="x-hype-1",
        channel="x_oembed_manual",
        author_handle="ai_insider_alpha",
        source_label="X.com (@ai_insider_alpha)",
        post_url="https://x.com/ai_insider_alpha/status/999",
        posted_at="2026-12-15T01:00:00Z",
        post_text="OMG HyperOmniX-9000 achieves AGI and beats GPT 10x! Secret weights coming soon, join waitlist!",
        model_hint="HyperOmniX-9000",
    )

    async with httpx.AsyncClient(transport=httpx.MockTransport(empty_hf)) as client:
        res = await verify_single_signal(client, sig, _make_catalog())

    assert res.verdict == "likely_hype"
    assert res.hype_risk_score >= 70
    assert any("No downloadable open weights" in rf for rf in res.red_flags)


@pytest.mark.anyio
async def test_verifier_flags_hyped_abliterated_wrapper_as_likely_hype(monkeypatch):
    monkeypatch.setenv("BOT_LLM_ENABLED", "false")

    def handler(request: httpx.Request) -> httpx.Response:
        if "0bserverx" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "id": "0bserverx/Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF",
                    "author": "0bserverx",
                    "downloads": 3424166,
                    "likes": 1018,
                    "tags": ["gguf", "heretic", "abliterated", "uncensored"],
                    "cardData": {"license": "apache-2.0", "base_model": "Qwen/Qwen3.8-27B"},
                },
            )
        return httpx.Response(404)

    sig = RawXSignal(
        signal_id="x-ab-1",
        channel="x_oembed_manual",
        author_handle="local_ai_hype",
        source_label="X.com (@local_ai_hype)",
        post_url="https://x.com/local_ai_hype/status/777",
        posted_at="2026-12-15T02:00:00Z",
        post_text="This uncensored Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF destroys everything! https://huggingface.co/0bserverx/Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF",
    )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        res = await verify_single_signal(client, sig, _make_catalog())

    assert res.verdict == "likely_hype"
    assert any("abliterated" in rf.lower() for rf in res.red_flags)


@pytest.mark.anyio
async def test_x_api_v2_collector_and_oembed_resolver(tmp_path, monkeypatch):
    monkeypatch.setattr(x_radar, "X_RADAR_CONFIG_FILE", tmp_path / "x_radar_config.json")
    monkeypatch.setenv("X_BEARER_TOKEN", "test-bearer-token")

    def handler(request: httpx.Request) -> httpx.Response:
        if "api.x.com/2/tweets/search/recent" in str(request.url):
            assert request.headers.get("Authorization") == "Bearer test-bearer-token"
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "id": "555001",
                            "author_id": "u1",
                            "created_at": "2026-12-14T18:00:00Z",
                            "text": "Open weights released: DeepSeek V4.1 Flash",
                            "public_metrics": {"like_count": 420, "retweet_count": 90, "reply_count": 15},
                        }
                    ],
                    "includes": {"users": [{"id": "u1", "username": "deepseek_ai"}]},
                },
            )
        if "publish.twitter.com/oembed" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "author_url": "https://twitter.com/NVIDIAAI",
                    "html": "<blockquote><p>Introducing Nemotron 3.5 Bolt 74B-A9B for 24GB GPUs.</p></blockquote>",
                },
            )
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        res = await collect_x_signals(client)
        assert res.config.active_mode == "x_api_v2"
        assert len(res.raw_signals) == 1
        assert res.raw_signals[0].author_handle == "deepseek_ai"

        resolved = await resolve_x_post_input(client, post_url="https://x.com/NVIDIAAI/status/888")
        assert resolved.author_handle == "NVIDIAAI"
        assert "Nemotron 3.5 Bolt 74B-A9B" in resolved.post_text


def test_x_radar_fastapi_endpoints(tmp_path, monkeypatch):
    monkeypatch.setattr(aggregator, "DATA_DIR", tmp_path)
    monkeypatch.setattr(aggregator, "SNAPSHOTS_DIR", tmp_path / "snapshots")
    monkeypatch.setattr(aggregator, "LATEST_REPORT_FILE", tmp_path / "latest-report.json")
    monkeypatch.setattr(x_radar, "X_RADAR_CONFIG_FILE", tmp_path / "x_radar_config.json")
    # Redirect every artifact written by save_report_state so tests never touch real project files.
    monkeypatch.setattr(aggregator, "FRONTEND_PUBLIC_DIR", tmp_path / "public")
    (tmp_path / "public").mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(exporters, "LATEST_MD_FILE", tmp_path / "latest-cfo-brief.md")
    monkeypatch.setattr(exporters, "LATEST_CSV_FILE", tmp_path / "latest-models.csv")
    (tmp_path / "snapshots").mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("BOT_LLM_ENABLED", "false")

    models = _make_catalog()
    sample = MarketReport(
        report_id="20261215-060000",
        generated_at="2026-12-15T06:00:00+00:00",
        report_period="December 2026 Market Snapshot",
        executive_summary=ExecutiveSummary(
            headline="Sample",
            total_models_tracked=len(models),
            benchmarked_models_count=1,
            lineage_counts={"native": 1, "fine-tuned": 0, "derivative": 0, "abliterated": 1},
            license_tier_counts={"permissive": 2},
            country_counts={"China": 1},
            frontier_parity_pct=88.5,
            abliterated_alert_count=1,
            key_takeaways=["Sample"],
            glossary_notes={"abliterated": "Refusal-ablated"},
        ),
        frontier_reference=FrontierReference(
            epoch_top_closed_model="Closed",
            epoch_top_closed_eci=172.0,
            epoch_top_open_model="DeepSeek V4.1 Flash",
            epoch_top_open_eci=158.85,
            lmarena_top_closed_model="Closed",
            lmarena_top_closed_elo=1538.0,
            lmarena_top_open_model="DeepSeek V4.1 Flash",
            lmarena_top_open_elo=1470.0,
            closed_frontier_blended_per_1m_usd=4.5,
            frontier_parity_pct=88.5,
        ),
        sources=[
            BenchmarkSourceInfo(
                id="epoch_ai",
                name="Epoch AI",
                organization="Epoch AI",
                category="3rd_party_benchmark",
                methodology="ECI",
                independence_note="Independent",
                url="https://epoch.ai/benchmarks",
                api_endpoint="https://epoch.ai/data/benchmark_data.zip",
                status="live",
                records_ingested=1,
                refresh_tier="Tier 2",
            )
        ],
        alerts=[],
        delta=ReportDelta(),
        schedule=default_schedule_config(),
        models=models,
    )
    (tmp_path / "latest-report.json").write_text(sample.model_dump_json(), encoding="utf-8")

    with TestClient(main.app) as client:
        cfg_get = client.get("/api/x-radar/config")
        assert cfg_get.status_code == 200
        assert cfg_get.json()["enabled"] is True

        cfg_put = client.put(
            "/api/x-radar/config",
            json={"enabled": False, "watched_handles": ["deepseek_ai", "@NVIDIAAI"]},
        )
        assert cfg_put.status_code == 200
        assert cfg_put.json()["enabled"] is False
        assert cfg_put.json()["watched_handles"] == ["deepseek_ai", "NVIDIAAI"]

        verify_resp = client.post(
            "/api/x-radar/verify-post",
            json={
                "post_url": "https://x.com/deepseek_ai/status/123",
                "post_text": "DeepSeek V4.1 Flash open weights released under MIT license!",
                "model_hint": "DeepSeek V4.1 Flash",
            },
        )
        assert verify_resp.status_code == 200
        assert verify_resp.json()["matched_catalog_model_id"] == "deepseek-ai-deepseek-v4-1-flash-1214"
