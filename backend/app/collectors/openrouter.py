"""OpenRouter market catalog & live API token pricing collector."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from statistics import median

import httpx

from app.collectors.utils import CACHE_DIR, ensure_data_dirs
from app.schemas import BenchmarkSourceInfo

OPENROUTER_MODELS_API = "https://openrouter.ai/api/v1/models"
OPENROUTER_SITE_URL = "https://openrouter.ai/models"


@dataclass
class OpenRouterModelRaw:
    """Open-weight catalog entry and live token pricing from OpenRouter."""

    openrouter_id: str
    name: str
    hugging_face_id: str | None
    context_length: int | None
    created_date: str | None
    description: str | None
    prompt_per_1m_usd: float | None
    completion_per_1m_usd: float | None
    url: str


@dataclass
class OpenRouterCollectorResult:
    """Output bundle from the OpenRouter collector."""

    source_info: BenchmarkSourceInfo
    closed_frontier_blended_per_1m_usd: float
    models: list[OpenRouterModelRaw]


def _to_per_1m(val: str | float | None) -> float | None:
    if val is None or val == "":
        return None
    try:
        num = float(val)
        if num < 0:
            return None
        return round(num * 1_000_000, 4)
    except (ValueError, TypeError):
        return None


async def collect_openrouter(client: httpx.AsyncClient) -> OpenRouterCollectorResult:
    """Fetch open-weight models and live token pricing from OpenRouter."""
    now_iso = datetime.now(timezone.utc).isoformat()
    ensure_data_dirs()
    cache_path = CACHE_DIR / "openrouter_models.json"
    is_live = True

    try:
        resp = await client.get(OPENROUTER_MODELS_API, timeout=20.0)
        resp.raise_for_status()
        payload = resp.json()
        raw_list = payload.get("data", [])
        cache_path.write_text(json.dumps(raw_list), encoding="utf-8")
    except Exception as exc:
        is_live = False
        if cache_path.exists():
            raw_list = json.loads(cache_path.read_text(encoding="utf-8"))
        else:
            return OpenRouterCollectorResult(
                source_info=BenchmarkSourceInfo(
                    id="openrouter",
                    name="OpenRouter Market Catalog & Pricing",
                    organization="OpenRouter",
                    category="market_catalog",
                    methodology="Live aggregation of hosted open-weight and proprietary API pricing, context windows, and Hugging Face weight links.",
                    independence_note="Independent multi-provider inference marketplace.",
                    url=OPENROUTER_SITE_URL,
                    api_endpoint=OPENROUTER_MODELS_API,
                    status="error",
                    records_ingested=0,
                    last_updated=now_iso,
                    refresh_tier="Tier 1 (Daily Market Radar)",
                    error_message=str(exc),
                ),
                closed_frontier_blended_per_1m_usd=6.0,
                models=[],
            )

    # Estimate closed frontier blended rate (75% prompt / 25% completion) from flagship closed models.
    closed_blends: list[float] = []
    open_models: list[OpenRouterModelRaw] = []

    for item in raw_list:
        pricing = item.get("pricing") or {}
        prompt_m = _to_per_1m(pricing.get("prompt"))
        comp_m = _to_per_1m(pricing.get("completion"))
        is_open = bool(item.get("is_open_weight"))
        mid = str(item.get("id") or "")

        if not is_open and prompt_m is not None and comp_m is not None:
            if any(k in mid.lower() for k in ("opus", "gpt-5", "gpt-6", "gemini-3", "gemini-4")):
                blended = 0.75 * prompt_m + 0.25 * comp_m
                if 1.0 <= blended <= 40.0:
                    closed_blends.append(blended)
            continue

        if not is_open:
            continue

        created_ts = item.get("created")
        created_date: str | None = None
        if isinstance(created_ts, (int, float)) and created_ts > 0:
            created_date = datetime.fromtimestamp(created_ts, tz=timezone.utc).strftime("%Y-%m-%d")

        hf_id = item.get("hugging_face_id")
        open_models.append(
            OpenRouterModelRaw(
                openrouter_id=mid,
                name=str(item.get("name") or mid),
                hugging_face_id=str(hf_id).strip() if hf_id else None,
                context_length=int(item["context_length"]) if item.get("context_length") else None,
                created_date=created_date,
                description=str(item.get("description") or "").strip() or None,
                prompt_per_1m_usd=prompt_m,
                completion_per_1m_usd=comp_m,
                url=f"https://openrouter.ai/{mid}",
            )
        )

    closed_ref_price = round(median(closed_blends), 2) if closed_blends else 6.0

    return OpenRouterCollectorResult(
        source_info=BenchmarkSourceInfo(
            id="openrouter",
            name="OpenRouter Market Catalog & Pricing",
            organization="OpenRouter",
            category="market_catalog",
            methodology=(
                "Live hosted API pricing ($/1M prompt & completion tokens), context window limits, "
                "and Hugging Face weight provenance across inference providers."
            ),
            independence_note="Multi-provider API pricing feed used for Build-vs-Buy TCO break-even calculations.",
            url=OPENROUTER_SITE_URL,
            api_endpoint=OPENROUTER_MODELS_API,
            status="live" if is_live else "cached",
            records_ingested=len(open_models),
            last_updated=now_iso,
            refresh_tier="Tier 1 (Daily Market Radar)",
        ),
        closed_frontier_blended_per_1m_usd=closed_ref_price,
        models=open_models,
    )
