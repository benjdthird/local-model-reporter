"""Hugging Face Hub discovery collector (trending, abliterated, fine-tuned, derivative)."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone

import httpx

from app.collectors.utils import CACHE_DIR, ensure_data_dirs
from app.schemas import BenchmarkSourceInfo

HF_API_MODELS = "https://huggingface.co/api/models"
HF_HUB_URL = "https://huggingface.co/models?pipeline_tag=text-generation"

_DISCOVERY_QUERIES: tuple[tuple[str, dict[str, str]], ...] = (
    (
        "trending",
        {
            "pipeline_tag": "text-generation",
            "sort": "trendingScore",
            "direction": "-1",
            "limit": "35",
            "full": "true",
        },
    ),
    (
        "abliterated_downloads",
        {
            "search": "abliterated",
            "pipeline_tag": "text-generation",
            "sort": "downloads",
            "direction": "-1",
            "limit": "22",
            "full": "true",
        },
    ),
    (
        "heretic_downloads",
        {
            "search": "heretic",
            "pipeline_tag": "text-generation",
            "sort": "downloads",
            "direction": "-1",
            "limit": "10",
            "full": "true",
        },
    ),
    (
        "finetune_hermes",
        {
            "search": "Hermes",
            "pipeline_tag": "text-generation",
            "sort": "downloads",
            "direction": "-1",
            "limit": "10",
            "full": "true",
        },
    ),
    (
        "finetune_dolphin",
        {
            "search": "Dolphin",
            "pipeline_tag": "text-generation",
            "sort": "downloads",
            "direction": "-1",
            "limit": "10",
            "full": "true",
        },
    ),
    (
        "derivative_distill",
        {
            "search": "Distill",
            "pipeline_tag": "text-generation",
            "sort": "downloads",
            "direction": "-1",
            "limit": "15",
            "full": "true",
        },
    ),
    (
        "derivative_mergekit",
        {
            "search": "mergekit",
            "pipeline_tag": "text-generation",
            "sort": "downloads",
            "direction": "-1",
            "limit": "10",
            "full": "true",
        },
    ),
    (
        "bot_runtime_nemotron",
        {
            "author": "nvidia",
            "search": "Nemotron-3.5-Bolt",
            "sort": "downloads",
            "direction": "-1",
            "limit": "5",
            "full": "true",
        },
    ),
)


@dataclass
class HuggingFaceModelRaw:
    """Normalized model metadata retrieved from the Hugging Face Hub API."""

    model_id: str
    author: str
    likes: int
    downloads: int
    trending_score: float | None
    last_modified: str | None
    created_at: str | None
    tags: list[str] = field(default_factory=list)
    license_name: str | None = None
    base_model: str | None = None
    base_model_relation: str | None = None
    total_params: float | None = None
    context_length: int | None = None
    stream_sources: list[str] = field(default_factory=list)


@dataclass
class HuggingFaceCollectorResult:
    """Output bundle from the Hugging Face collector."""

    source_info: BenchmarkSourceInfo
    models: dict[str, HuggingFaceModelRaw]


def _extract_base_model(card_data: dict, tags: list[str]) -> str | None:
    bm = card_data.get("base_model")
    if isinstance(bm, list) and bm:
        return str(bm[0]).strip()
    if isinstance(bm, str) and bm.strip():
        return bm.strip()
    for tag in tags:
        if tag.startswith("base_model:") and not tag.startswith("base_model:quantized:") and not tag.startswith("base_model:finetune:"):
            parts = tag.split(":", 1)
            if len(parts) == 2 and parts[1]:
                return parts[1].strip()
    return None


def _extract_relation(card_data: dict, tags: list[str]) -> str | None:
    rel = card_data.get("base_model_relation")
    if isinstance(rel, str) and rel.strip():
        return rel.strip()
    for tag in tags:
        if tag.startswith("base_model:quantized:"):
            return "quantized"
        if tag.startswith("base_model:finetune:"):
            return "finetune"
        if tag.startswith("base_model:merge:"):
            return "merge"
        if tag.startswith("base_model:adapter:"):
            return "adapter"
    return None


def _extract_license(card_data: dict, tags: list[str]) -> str | None:
    lic_name = card_data.get("license_name")
    if isinstance(lic_name, str) and lic_name.strip():
        return lic_name.strip()
    lic = card_data.get("license")
    if isinstance(lic, str) and lic.strip() and lic.strip().lower() != "other":
        return lic.strip()
    if isinstance(lic, list) and lic:
        return str(lic[0]).strip()
    for tag in tags:
        if tag.startswith("license:"):
            val = tag.split(":", 1)[1].strip()
            if val.lower() != "other":
                return val
    return lic.strip() if isinstance(lic, str) and lic.strip() else None


def parse_hf_payload(item: dict, stream_name: str = "detail") -> HuggingFaceModelRaw | None:
    """Convert a raw Hugging Face API JSON object into a HuggingFaceModelRaw."""
    mid = str(item.get("id") or item.get("modelId") or "").strip()
    if not mid or item.get("private") or item.get("disabled"):
        return None

    tags = [str(t) for t in (item.get("tags") or [])]
    card_data = item.get("cardData") if isinstance(item.get("cardData"), dict) else {}
    safetensors = item.get("safetensors") if isinstance(item.get("safetensors"), dict) else {}
    gguf = item.get("gguf") if isinstance(item.get("gguf"), dict) else {}

    total_params = safetensors.get("total") or gguf.get("total")
    ctx_len = gguf.get("context_length")
    if ctx_len is None and isinstance(item.get("config"), dict):
        ctx_len = item["config"].get("max_position_embeddings")

    last_mod = str(item.get("lastModified") or "")[:10] or None
    created_at = str(item.get("createdAt") or "")[:10] or None

    return HuggingFaceModelRaw(
        model_id=mid,
        author=str(item.get("author") or (mid.split("/")[0] if "/" in mid else "Unknown")),
        likes=int(item.get("likes") or 0),
        downloads=int(item.get("downloads") or 0),
        trending_score=float(item["trendingScore"]) if item.get("trendingScore") is not None else None,
        last_modified=last_mod,
        created_at=created_at,
        tags=tags,
        license_name=_extract_license(card_data, tags),
        base_model=_extract_base_model(card_data, tags),
        base_model_relation=_extract_relation(card_data, tags),
        total_params=float(total_params) if total_params else None,
        context_length=int(ctx_len) if ctx_len else None,
        stream_sources=[stream_name],
    )


async def collect_huggingface(client: httpx.AsyncClient) -> HuggingFaceCollectorResult:
    """Sweep Hugging Face Hub for trending, abliterated, fine-tuned, and derivative models."""
    now_iso = datetime.now(timezone.utc).isoformat()
    ensure_data_dirs()
    cache_path = CACHE_DIR / "huggingface_sweep.json"

    async def _fetch_query(stream: str, params: dict[str, str]) -> tuple[str, list[dict]]:
        resp = await client.get(HF_API_MODELS, params=params, timeout=20.0)
        resp.raise_for_status()
        return stream, resp.json()

    is_live = True
    raw_batches: list[tuple[str, list[dict]]] = []
    try:
        results = await asyncio.gather(
            *(_fetch_query(name, params) for name, params in _DISCOVERY_QUERIES),
            return_exceptions=True,
        )
        for res in results:
            if isinstance(res, Exception):
                continue
            raw_batches.append(res)
        if not raw_batches:
            raise RuntimeError("All Hugging Face discovery queries failed.")
        cache_path.write_text(json.dumps(raw_batches), encoding="utf-8")
    except Exception as exc:
        is_live = False
        if cache_path.exists():
            raw_batches = json.loads(cache_path.read_text(encoding="utf-8"))
        else:
            return HuggingFaceCollectorResult(
                source_info=BenchmarkSourceInfo(
                    id="huggingface",
                    name="Hugging Face Hub Market Radar",
                    organization="Hugging Face",
                    category="model_hub",
                    methodology="Real-time open-weight repository sweep tracking trending releases, abliterated variants, fine-tunes, and merges/quantizations.",
                    independence_note="Primary open-weight model registry used for lineage tags, safetensors counts, and adoption telemetry.",
                    url=HF_HUB_URL,
                    api_endpoint=HF_API_MODELS,
                    status="error",
                    records_ingested=0,
                    last_updated=now_iso,
                    refresh_tier="Tier 1 (Daily Market Radar)",
                    error_message=str(exc),
                ),
                models={},
            )

    merged: dict[str, HuggingFaceModelRaw] = {}
    for stream_name, batch in raw_batches:
        for item in batch:
            parsed = parse_hf_payload(item, stream_name=stream_name)
            if not parsed:
                continue
            existing = merged.get(parsed.model_id)
            if existing is None:
                merged[parsed.model_id] = parsed
            else:
                if stream_name not in existing.stream_sources:
                    existing.stream_sources.append(stream_name)
                if parsed.total_params and not existing.total_params:
                    existing.total_params = parsed.total_params
                if parsed.base_model and not existing.base_model:
                    existing.base_model = parsed.base_model
                if parsed.base_model_relation and not existing.base_model_relation:
                    existing.base_model_relation = parsed.base_model_relation

    return HuggingFaceCollectorResult(
        source_info=BenchmarkSourceInfo(
            id="huggingface",
            name="Hugging Face Hub Market Radar",
            organization="Hugging Face",
            category="model_hub",
            methodology=(
                "Live API sweep across trending text-generation models, refusal-ablated (abliterated/heretic) "
                "variants, community fine-tunes, and distilled/merged derivatives."
            ),
            independence_note="Open-weight registry providing weight tensor counts, base_model provenance, and 30-day downloads.",
            url=HF_HUB_URL,
            api_endpoint=HF_API_MODELS,
            status="live" if is_live else "cached",
            records_ingested=len(merged),
            last_updated=now_iso,
            refresh_tier="Tier 1 (Daily Market Radar)",
        ),
        models=merged,
    )


async def fetch_hf_details(
    client: httpx.AsyncClient,
    hf_ids: list[str],
    existing: dict[str, HuggingFaceModelRaw],
) -> dict[str, HuggingFaceModelRaw]:
    """Fetch full HF model metadata (cardData, safetensors, downloads) for uncached HF IDs."""
    targets = [hid for hid in hf_ids if hid and hid not in existing][:25]
    if not targets:
        return {}

    sem = asyncio.Semaphore(8)

    async def _get_one(hid: str) -> HuggingFaceModelRaw | None:
        async with sem:
            try:
                resp = await client.get(f"{HF_API_MODELS}/{hid}", timeout=12.0)
                if resp.status_code != 200:
                    return None
                return parse_hf_payload(resp.json(), stream_name="enriched")
            except Exception:
                return None

    fetched = await asyncio.gather(*(_get_one(h) for h in targets))
    return {m.model_id: m for m in fetched if m is not None}
