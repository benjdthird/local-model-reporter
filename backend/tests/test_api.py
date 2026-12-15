"""FastAPI endpoint contract tests using isolated temp report fixtures."""

import os

os.environ["DISABLE_BACKGROUND_SCHEDULER"] = "1"

from fastapi.testclient import TestClient

from app import aggregator, main
from app.hardware import build_tco_comparison, estimate_hardware_profile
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


def _sample_report() -> MarketReport:
    hw = estimate_hardware_profile(70.0, 70.0, False, "epoch_ai", 131072)
    tco = build_tco_comparison(hw, 0.5, 1.5, 6.0)
    lineage = classify_lineage(
        model_id="org/Test-70B",
        display_name="Test 70B",
        organization="TestOrg",
        license_tier="permissive",
    )
    model = ModelRecord(
        id="test-70b",
        display_name="Test 70B",
        organization="TestOrg",
        country="United States",
        release_date="2026-12-01",
        license_name="Apache 2.0",
        license_tier="permissive",
        commercial_use_allowed=True,
        lineage=lineage,
        benchmark_status="verified_3rd_party",
        composite_intelligence_score=84.5,
        frontier_parity_pct=84.5,
        epoch_eci=158.0,
        lmarena_elo=1470.0,
        benchmarks=[
            BenchmarkCitation(
                source_id="epoch_ai",
                source_name="Epoch Capabilities Index (ECI)",
                organization="Epoch AI",
                metric_name="ECI Score",
                score=158.0,
                unit="ECI points",
                scale_max=172.0,
                measured_date="2026-12-01",
                url="https://epoch.ai/benchmarks",
            )
        ],
        hardware=hw,
        tco=tco,
    )
    sched = default_schedule_config()
    return MarketReport(
        report_id="20261215-000000",
        generated_at="2026-12-15T00:00:00+00:00",
        report_period="December 2026 Market Snapshot",
        executive_summary=ExecutiveSummary(
            headline="Sample CFO report",
            total_models_tracked=1,
            benchmarked_models_count=1,
            lineage_counts={"native": 1, "fine-tuned": 0, "derivative": 0, "abliterated": 0},
            license_tier_counts={"permissive": 1},
            country_counts={"United States": 1},
            frontier_parity_pct=84.5,
            abliterated_alert_count=0,
            key_takeaways=["Sample takeaway"],
            glossary_notes={"abliterated": "Refusal-ablated"},
        ),
        frontier_reference=FrontierReference(
            epoch_top_closed_model="Closed Frontier",
            epoch_top_closed_eci=172.0,
            epoch_top_open_model="Test 70B",
            epoch_top_open_eci=158.0,
            lmarena_top_closed_model="Closed Arena",
            lmarena_top_closed_elo=1535.0,
            lmarena_top_open_model="Test 70B",
            lmarena_top_open_elo=1470.0,
            closed_frontier_blended_per_1m_usd=6.0,
            frontier_parity_pct=84.5,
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
        alerts=[
            MarketAlert(
                severity="info",
                category="frontier_release",
                title="Test alert",
                detail="Detail",
            )
        ],
        delta=ReportDelta(),
        schedule=sched,
        models=[model],
    )


def test_api_endpoints_with_mocked_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(aggregator, "DATA_DIR", tmp_path)
    monkeypatch.setattr(aggregator, "SNAPSHOTS_DIR", tmp_path / "snapshots")
    monkeypatch.setattr(aggregator, "LATEST_REPORT_FILE", tmp_path / "latest-report.json")
    (tmp_path / "snapshots").mkdir(parents=True, exist_ok=True)

    sample = _sample_report()
    (tmp_path / "latest-report.json").write_text(sample.model_dump_json(), encoding="utf-8")
    (tmp_path / "snapshots" / f"report-{sample.report_id}.json").write_text(
        sample.model_dump_json(), encoding="utf-8"
    )

    from app import scheduler as sched_mod

    monkeypatch.setattr(sched_mod, "SCHEDULE_FILE", tmp_path / "schedule_config.json")

    with TestClient(main.app) as client:
        assert client.get("/api/health").status_code == 200

        rep = client.get("/api/report/latest")
        assert rep.status_code == 200
        assert rep.json()["report_id"] == "20261215-000000"

        hist = client.get("/api/report/history")
        assert hist.status_code == 200
        assert len(hist.json()) == 1

        snap = client.get("/api/report/snapshots/20261215-000000")
        assert snap.status_code == 200

        status = client.get("/api/bot/status")
        assert status.status_code == 200
        assert status.json()["scheduler_active"] is False

        put_sched = client.put(
            "/api/schedule",
            json={"tiers": [{"id": "daily_radar", "interval_hours": 12, "enabled": True}]},
        )
        assert put_sched.status_code == 200
        daily = next(t for t in put_sched.json()["tiers"] if t["id"] == "daily_radar")
        assert daily["interval_hours"] == 12

        md = client.get("/api/report/export/markdown")
        assert md.status_code == 200
        assert "Test 70B" in md.text

        csv_resp = client.get("/api/report/export/csv")
        assert csv_resp.status_code == 200
        assert "test-70b" in csv_resp.text
