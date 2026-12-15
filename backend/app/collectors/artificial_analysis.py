"""Optional Artificial Analysis API v2 connector (requires ARTIFICIAL_ANALYSIS_API_KEY)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

from app.schemas import BenchmarkCitation, BenchmarkSourceInfo

AA_API_URL = "https://artificialanalysis.ai/api/v2/language/models/free"
AA_DOCS_URL = "https://artificialanalysis.ai/insights/api"


@dataclass
class ArtificialAnalysisModelRaw:
    """Artificial Analysis Intelligence Index entry."""

    name: str
    slug: str
    intelligence_index: float | None
    tokens_per_sec: float | None
    citation: BenchmarkCitation | None


@dataclass
class ArtificialAnalysisCollectorResult:
    """Output bundle from the optional Artificial Analysis connector."""

    source_info: BenchmarkSourceInfo
    models: list[ArtificialAnalysisModelRaw]


async def collect_artificial_analysis(
    client: httpx.AsyncClient,
) -> ArtificialAnalysisCollectorResult:
    """Query Artificial Analysis API v2 when an API key is configured; otherwise report status cleanly."""
    now_iso = datetime.now(timezone.utc).isoformat()
    api_key = (os.getenv("ARTIFICIAL_ANALYSIS_API_KEY") or "").strip()

    if not api_key:
        return ArtificialAnalysisCollectorResult(
            source_info=BenchmarkSourceInfo(
                id="artificial_analysis",
                name="Artificial Analysis Intelligence Index",
                organization="Artificial Analysis",
                category="3rd_party_benchmark",
                methodology=(
                    "Independent composite Intelligence Index, output throughput (tok/s), time-to-first-token, "
                    "and API cost-per-task evaluations."
                ),
                independence_note="Optional commercial benchmark connector; set ARTIFICIAL_ANALYSIS_API_KEY in .env to enable live ingestion.",
                url=AA_DOCS_URL,
                api_endpoint=AA_API_URL,
                status="api_key_required",
                records_ingested=0,
                last_updated=now_iso,
                refresh_tier="Tier 2 (Twice Weekly: Mon & Thu)",
                error_message="Optional API key not configured (ARTIFICIAL_ANALYSIS_API_KEY unset).",
            ),
            models=[],
        )

    try:
        resp = await client.get(
            AA_API_URL,
            headers={"x-api-key": api_key},
            timeout=15.0,
        )
        resp.raise_for_status()
        payload = resp.json()
        raw_items = payload.get("data", []) if isinstance(payload, dict) else []

        parsed: list[ArtificialAnalysisModelRaw] = []
        for item in raw_items:
            name = str(item.get("name") or "").strip()
            slug = str(item.get("slug") or "").strip()
            evals = item.get("evaluations") or {}
            idx = evals.get("artificial_analysis_intelligence_index")
            tps = item.get("median_output_tokens_per_second")
            if not name:
                continue

            citation = None
            if idx is not None:
                citation = BenchmarkCitation(
                    source_id="artificial_analysis",
                    source_name="Artificial Analysis Intelligence Index",
                    organization="Artificial Analysis",
                    metric_name="AA Intelligence Index",
                    score=round(float(idx), 2),
                    unit="index points",
                    scale_max=100.0,
                    measured_date=now_iso[:10],
                    url=AA_DOCS_URL,
                )

            parsed.append(
                ArtificialAnalysisModelRaw(
                    name=name,
                    slug=slug,
                    intelligence_index=float(idx) if idx is not None else None,
                    tokens_per_sec=float(tps) if tps is not None else None,
                    citation=citation,
                )
            )

        return ArtificialAnalysisCollectorResult(
            source_info=BenchmarkSourceInfo(
                id="artificial_analysis",
                name="Artificial Analysis Intelligence Index",
                organization="Artificial Analysis",
                category="3rd_party_benchmark",
                methodology="Independent composite Intelligence Index, latency, and throughput benchmarks.",
                independence_note="Authenticated live feed via Artificial Analysis API v2.",
                url=AA_DOCS_URL,
                api_endpoint=AA_API_URL,
                status="live",
                records_ingested=len(parsed),
                last_updated=now_iso,
                refresh_tier="Tier 2 (Twice Weekly: Mon & Thu)",
            ),
            models=parsed,
        )
    except Exception as exc:
        return ArtificialAnalysisCollectorResult(
            source_info=BenchmarkSourceInfo(
                id="artificial_analysis",
                name="Artificial Analysis Intelligence Index",
                organization="Artificial Analysis",
                category="3rd_party_benchmark",
                methodology="Independent composite Intelligence Index, latency, and throughput benchmarks.",
                independence_note="Optional commercial benchmark connector.",
                url=AA_DOCS_URL,
                api_endpoint=AA_API_URL,
                status="error",
                records_ingested=0,
                last_updated=now_iso,
                refresh_tier="Tier 2 (Twice Weekly: Mon & Thu)",
                error_message=str(exc),
            ),
            models=[],
        )
