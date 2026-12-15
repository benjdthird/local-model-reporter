"""LiveBench contamination-free monthly benchmark collector."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

from app.collectors.utils import CACHE_DIR, ensure_data_dirs
from app.schemas import BenchmarkCitation, BenchmarkSourceInfo

LIVEBENCH_GH_PUBLIC_API = "https://api.github.com/repos/LiveBench/livebench.github.io/contents/public"
LIVEBENCH_RAW_BASE = "https://raw.githubusercontent.com/LiveBench/livebench.github.io/main/public"
LIVEBENCH_URL = "https://livebench.ai"


@dataclass
class LiveBenchModelRaw:
    """LiveBench evaluation record for one model."""

    model_name: str
    global_average: float
    category_scores: dict[str, float]
    release_tag_date: str
    citation: BenchmarkCitation


@dataclass
class LiveBenchCollectorResult:
    """Output bundle from the LiveBench collector."""

    source_info: BenchmarkSourceInfo
    models: list[LiveBenchModelRaw]


def _extract_date_from_filename(filename: str) -> str:
    # e.g. table_2026_06_25.csv -> 2026-06-25
    parts = filename.replace(".csv", "").replace(".json", "").split("_")
    if len(parts) >= 4:
        return f"{parts[-3]}-{parts[-2]}-{parts[-1]}"
    return filename


async def collect_livebench(client: httpx.AsyncClient) -> LiveBenchCollectorResult:
    """Fetch the latest LiveBench evaluation CSV and category mapping."""
    now_iso = datetime.now(timezone.utc).isoformat()
    ensure_data_dirs()
    cache_path = CACHE_DIR / "livebench_latest.json"

    try:
        resp = await client.get(LIVEBENCH_GH_PUBLIC_API, timeout=20.0)
        resp.raise_for_status()
        files = resp.json()
        table_files = sorted(f["name"] for f in files if f["name"].startswith("table_") and f["name"].endswith(".csv"))
        cat_files = sorted(f["name"] for f in files if f["name"].startswith("categories_") and f["name"].endswith(".json"))
        if not table_files:
            raise RuntimeError("No LiveBench table CSV files found in public directory.")

        latest_table = table_files[-1]
        latest_cat = cat_files[-1] if cat_files else None
        date_str = _extract_date_from_filename(latest_table)

        tbl_resp = await client.get(f"{LIVEBENCH_RAW_BASE}/{latest_table}", timeout=20.0)
        tbl_resp.raise_for_status()
        csv_text = tbl_resp.text

        categories_map: dict[str, list[str]] = {}
        if latest_cat:
            cat_resp = await client.get(f"{LIVEBENCH_RAW_BASE}/{latest_cat}", timeout=20.0)
            if cat_resp.status_code == 200:
                categories_map = cat_resp.json()

        cache_path.write_text(
            json.dumps({"date": date_str, "csv": csv_text, "categories": categories_map}),
            encoding="utf-8",
        )
        is_live = True
    except Exception as exc:
        is_live = False
        if cache_path.exists():
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            date_str = cached["date"]
            csv_text = cached["csv"]
            categories_map = cached["categories"]
        else:
            return LiveBenchCollectorResult(
                source_info=BenchmarkSourceInfo(
                    id="livebench",
                    name="LiveBench (Contamination-Free)",
                    organization="LiveBench / Abacus.AI & NYU",
                    category="3rd_party_benchmark",
                    methodology="Contamination-free monthly questions automatically graded across Reasoning, Coding, Math, Data Analysis, Language, and IF.",
                    independence_note="Independent contamination-free academic & industry benchmark.",
                    url=LIVEBENCH_URL,
                    api_endpoint=LIVEBENCH_GH_PUBLIC_API,
                    status="error",
                    records_ingested=0,
                    last_updated=now_iso,
                    refresh_tier="Tier 2 (Twice Weekly: Mon & Thu)",
                    error_message=str(exc),
                ),
                models=[],
            )

    rows = list(csv.DictReader(io.StringIO(csv_text)))
    models: list[LiveBenchModelRaw] = []
    for row in rows:
        m_name = (row.get("model") or "").strip()
        if not m_name:
            continue

        numeric_cols: dict[str, float] = {}
        for k, v in row.items():
            if k == "model" or not v:
                continue
            try:
                numeric_cols[k] = float(v)
            except ValueError:
                continue

        if not numeric_cols:
            continue

        cat_scores: dict[str, float] = {}
        if categories_map:
            for cat_name, tasks in categories_map.items():
                vals = [numeric_cols[t] for t in tasks if t in numeric_cols]
                if vals:
                    cat_scores[cat_name] = round(sum(vals) / len(vals), 2)

        global_avg = (
            round(sum(cat_scores.values()) / len(cat_scores), 2)
            if cat_scores
            else round(sum(numeric_cols.values()) / len(numeric_cols), 2)
        )

        models.append(
            LiveBenchModelRaw(
                model_name=m_name,
                global_average=global_avg,
                category_scores=cat_scores,
                release_tag_date=date_str,
                citation=BenchmarkCitation(
                    source_id="livebench",
                    source_name="LiveBench Global Average",
                    organization="LiveBench",
                    metric_name="Global Avg",
                    score=global_avg,
                    unit="%",
                    scale_max=100.0,
                    measured_date=date_str,
                    url=LIVEBENCH_URL,
                ),
            )
        )

    return LiveBenchCollectorResult(
        source_info=BenchmarkSourceInfo(
            id="livebench",
            name="LiveBench (Contamination-Free)",
            organization="LiveBench / NYU & Abacus.AI",
            category="3rd_party_benchmark",
            methodology=(
                "Periodically refreshed contamination-free benchmark across Coding, Math, Reasoning, "
                "Data Analysis, Language, and Instruction Following with deterministic grading."
            ),
            independence_note="Independent contamination-free evaluation suite; avoids static test leakage.",
            url=LIVEBENCH_URL,
            api_endpoint=LIVEBENCH_GH_PUBLIC_API,
            status="live" if is_live else "cached",
            records_ingested=len(models),
            last_updated=now_iso,
            refresh_tier="Tier 2 (Twice Weekly: Mon & Thu)",
        ),
        models=models,
    )
