"""LMArena (LMSYS Chatbot Arena) blind human-preference Elo leaderboard collector."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

from app.collectors.utils import CACHE_DIR, ensure_data_dirs
from app.schemas import BenchmarkCitation, BenchmarkSourceInfo

LMARENA_ROWS_ENDPOINT = (
    "https://datasets-server.huggingface.co/rows"
    "?dataset=lmarena-ai%2Fleaderboard-dataset&config=text&split=latest"
)
LMARENA_URL = "https://huggingface.co/spaces/lmarena-ai/arena-leaderboard"


@dataclass
class LmArenaModelRaw:
    """Open-weight LMArena leaderboard entry."""

    model_name: str
    organization: str
    license_name: str
    rating: float
    rating_lower: float | None
    rating_upper: float | None
    vote_count: int | None
    rank: int | None
    publish_date: str | None
    citation: BenchmarkCitation


@dataclass
class LmArenaCollectorResult:
    """Output bundle from the LMArena collector."""

    source_info: BenchmarkSourceInfo
    top_closed_model: str
    top_closed_elo: float
    top_open_model: str
    top_open_elo: float
    models: list[LmArenaModelRaw]


async def collect_lmarena(client: httpx.AsyncClient) -> LmArenaCollectorResult:
    """Fetch open-weight and top proprietary Elo baselines from LMArena datasets-server."""
    now_iso = datetime.now(timezone.utc).isoformat()
    ensure_data_dirs()
    cache_path = CACHE_DIR / "lmarena_latest.json"
    rows: list[dict] = []
    is_live = True

    try:
        for offset in (0, 100, 200):
            url = f"{LMARENA_ROWS_ENDPOINT}&offset={offset}&limit=100"
            resp = await client.get(url, timeout=20.0)
            resp.raise_for_status()
            payload = resp.json()
            batch = [item.get("row", {}) for item in payload.get("rows", [])]
            if not batch:
                break
            rows.extend(batch)
            total = payload.get("num_rows_total", 0)
            # Once rows move past the 'overall' category, stop paginating.
            if offset + 100 >= total or all(r.get("category") != "overall" for r in batch):
                break
        cache_path.write_text(json.dumps(rows), encoding="utf-8")
    except Exception as exc:
        is_live = False
        if cache_path.exists():
            rows = json.loads(cache_path.read_text(encoding="utf-8"))
        else:
            return LmArenaCollectorResult(
                source_info=BenchmarkSourceInfo(
                    id="lmarena",
                    name="LMArena (LMSYS Chatbot Arena)",
                    organization="LMArena / UC Berkeley SkyLab",
                    category="3rd_party_benchmark",
                    methodology="Crowdsourced blind side-by-side human preference battles scored via Bradley-Terry Elo.",
                    independence_note="Independent academic/nonprofit blind human-evaluation arena.",
                    url=LMARENA_URL,
                    api_endpoint=LMARENA_ROWS_ENDPOINT,
                    status="error",
                    records_ingested=0,
                    last_updated=now_iso,
                    refresh_tier="Tier 2 (Twice Weekly: Mon & Thu)",
                    error_message=str(exc),
                ),
                top_closed_model="Closed Frontier",
                top_closed_elo=1530.0,
                top_open_model="Open Frontier",
                top_open_elo=1480.0,
                models=[],
            )

    overall_rows = [r for r in rows if (r.get("category") or "").lower() == "overall"]
    top_closed_model = "Closed Frontier"
    top_closed_elo = 1530.0
    top_open_model = "Open Frontier"
    top_open_elo = 1480.0

    closed_rows = [
        r for r in overall_rows if (r.get("license") or "").strip().lower() == "proprietary"
    ]
    if closed_rows:
        best_closed = max(closed_rows, key=lambda r: float(r.get("rating") or 0.0))
        top_closed_model = str(best_closed.get("model_name") or top_closed_model)
        top_closed_elo = round(float(best_closed.get("rating") or top_closed_elo), 1)

    models: list[LmArenaModelRaw] = []
    for r in overall_rows:
        lic = (r.get("license") or "").strip()
        if not lic or lic.lower() == "proprietary":
            continue
        rating = r.get("rating")
        if rating is None:
            continue
        elo = round(float(rating), 1)
        m_name = str(r.get("model_name") or "").strip()
        if not m_name:
            continue
        if elo > top_open_elo or top_open_model == "Open Frontier":
            top_open_model = m_name
            top_open_elo = elo

        ci_low = round(float(r["rating_lower"]), 1) if r.get("rating_lower") is not None else None
        ci_high = round(float(r["rating_upper"]), 1) if r.get("rating_upper") is not None else None
        votes = int(r["vote_count"]) if r.get("vote_count") is not None else None
        rank = int(r["rank"]) if r.get("rank") is not None else None
        pub_date = str(r.get("leaderboard_publish_date") or "") or None

        models.append(
            LmArenaModelRaw(
                model_name=m_name,
                organization=str(r.get("organization") or "Unknown").strip(),
                license_name=lic,
                rating=elo,
                rating_lower=ci_low,
                rating_upper=ci_high,
                vote_count=votes,
                rank=rank,
                publish_date=pub_date,
                citation=BenchmarkCitation(
                    source_id="lmarena",
                    source_name="LMArena Text Leaderboard (Overall)",
                    organization="LMArena / LMSYS",
                    metric_name="Arena Elo",
                    score=elo,
                    unit="Elo",
                    scale_max=top_closed_elo,
                    ci_low=ci_low,
                    ci_high=ci_high,
                    rank=rank,
                    sample_size=votes,
                    measured_date=pub_date,
                    url=LMARENA_URL,
                ),
            )
        )

    return LmArenaCollectorResult(
        source_info=BenchmarkSourceInfo(
            id="lmarena",
            name="LMArena (LMSYS Chatbot Arena)",
            organization="LMArena / UC Berkeley SkyLab",
            category="3rd_party_benchmark",
            methodology=(
                "Crowdsourced blind side-by-side human preference battles scored via Bradley-Terry Elo "
                "with 95% bootstrap confidence intervals."
            ),
            independence_note="Independent blind human-preference arena; model names hidden during voting.",
            url=LMARENA_URL,
            api_endpoint=LMARENA_ROWS_ENDPOINT,
            status="live" if is_live else "cached",
            records_ingested=len(models),
            last_updated=now_iso,
            refresh_tier="Tier 2 (Twice Weekly: Mon & Thu)",
        ),
        top_closed_model=top_closed_model,
        top_closed_elo=top_closed_elo,
        top_open_model=top_open_model,
        top_open_elo=top_open_elo,
        models=models,
    )
