"""Epoch AI Benchmarking Hub and AI Models database collector."""

from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone

import httpx

from app.collectors.utils import CACHE_DIR, ensure_data_dirs, normalize_model_key
from app.schemas import BenchmarkCitation, BenchmarkSourceInfo

EPOCH_BENCHMARK_ZIP_URL = "https://epoch.ai/data/benchmark_data.zip"
EPOCH_MODELS_CSV_URL = "https://epoch.ai/data/all_ai_models.csv"
EPOCH_BENCH_HUB_URL = "https://epoch.ai/benchmarks"
EPOCH_MODELS_PAGE_URL = "https://epoch.ai/data/ai-models"

SUB_BENCHMARKS: tuple[tuple[str, str, float, str], ...] = (
    ("gpqa_diamond.csv", "GPQA Diamond", 100.0, "%"),
    ("swe_bench_verified.csv", "SWE-bench Verified", 100.0, "%"),
    ("math_level_5.csv", "MATH Level 5", 100.0, "%"),
    ("simpleqa_verified.csv", "SimpleQA Verified", 100.0, "%"),
    ("hle_external.csv", "Humanity's Last Exam", 100.0, "%"),
    ("terminalbench_external.csv", "Terminal-Bench", 100.0, "%"),
    ("aider_polyglot_external.csv", "Aider Polyglot", 100.0, "%"),
)


@dataclass
class EpochModelRaw:
    """Normalized record collected from Epoch AI datasets."""

    display_name: str
    organization: str
    country: str | None = None
    release_date: str | None = None
    accessibility: str = "Open weights"
    eci: float | None = None
    eci_ci_low: float | None = None
    eci_ci_high: float | None = None
    parameters: float | None = None
    active_parameters: float | None = None
    base_model: str | None = None
    finetune_compute: float | None = None
    reference_url: str | None = None
    gpqa_diamond: float | None = None
    swe_bench_verified: float | None = None
    math_level_5: float | None = None
    citations: list[BenchmarkCitation] = field(default_factory=list)


@dataclass
class EpochCollectorResult:
    """Output bundle from the Epoch AI collector."""

    source_info: BenchmarkSourceInfo
    top_closed_model: str
    top_closed_eci: float
    top_open_model: str
    top_open_eci: float
    models: list[EpochModelRaw]
    all_models_lookup: dict[str, dict[str, str]]


def _parse_float(val: str | None) -> float | None:
    if not val:
        return None
    cleaned = val.strip().replace(",", "")
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _strip_row(row: dict[str, str | None]) -> dict[str, str]:
    return {(k or "").strip(): (v or "").strip() for k, v in row.items() if k is not None}


async def _fetch_bytes_with_cache(
    client: httpx.AsyncClient,
    url: str,
    cache_name: str,
) -> tuple[bytes, bool]:
    ensure_data_dirs()
    cache_path = CACHE_DIR / cache_name
    try:
        resp = await client.get(url, timeout=30.0, follow_redirects=True)
        resp.raise_for_status()
        cache_path.write_bytes(resp.content)
        return resp.content, True
    except Exception:
        if cache_path.exists():
            return cache_path.read_bytes(), False
        raise


async def collect_epoch_ai(client: httpx.AsyncClient) -> EpochCollectorResult:
    """Collect Epoch Capabilities Index, sub-benchmarks, and model parameters."""
    now_iso = datetime.now(timezone.utc).isoformat()
    try:
        zip_bytes, zip_live = await _fetch_bytes_with_cache(
            client, EPOCH_BENCHMARK_ZIP_URL, "epoch_benchmark_data.zip"
        )
        models_csv_bytes, csv_live = await _fetch_bytes_with_cache(
            client, EPOCH_MODELS_CSV_URL, "epoch_all_ai_models.csv"
        )
        is_live = zip_live and csv_live

        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))

        # 1. Build all_ai_models lookup keyed by normalized model name.
        all_models_lookup: dict[str, dict[str, str]] = {}
        models_txt = models_csv_bytes.decode("utf-8", errors="replace")
        for raw in csv.DictReader(io.StringIO(models_txt)):
            row = _strip_row(raw)
            key = normalize_model_key(row.get("Model"))
            if key and key not in all_models_lookup:
                all_models_lookup[key] = row

        # 2. Build model_version -> canonical display_name/model_group map from model_metadata.csv
        version_to_group: dict[str, str] = {}
        if "model_metadata.csv" in zf.namelist():
            meta_txt = zf.read("model_metadata.csv").decode("utf-8", errors="replace")
            for raw in csv.DictReader(io.StringIO(meta_txt)):
                row = _strip_row(raw)
                ver = row.get("model_version", "")
                grp = row.get("model_group", "") or row.get("display_name", "")
                if ver and grp:
                    version_to_group[normalize_model_key(ver)] = grp

        # 3. Parse ECI scores (Open weights + Closed frontier ceiling)
        eci_txt = zf.read("epoch_capabilities_index/eci_scores.csv").decode("utf-8", errors="replace")
        eci_rows = [_strip_row(r) for r in csv.DictReader(io.StringIO(eci_txt))]

        top_closed_model = "Closed Frontier"
        top_closed_eci = 170.0
        top_open_model = "Open Frontier"
        top_open_eci = 155.0

        closed_candidates = [
            (r.get("Display name") or r.get("Model", ""), _parse_float(r.get("eci")))
            for r in eci_rows
            if (r.get("Accessibility group") or "").lower() == "closed weights"
        ]
        closed_valid = [(m, s) for m, s in closed_candidates if s is not None]
        if closed_valid:
            top_closed_model, top_closed_eci = max(closed_valid, key=lambda x: x[1])

        open_rows = [
            r
            for r in eci_rows
            if (r.get("Accessibility group") or "").lower() == "open weights"
            or "open weights" in (r.get("Model accessibility") or "").lower()
        ]
        # Sort newest / highest ECI first and keep modern/relevant cohort (2024+ or top 70).
        model_map: dict[str, EpochModelRaw] = {}
        for r in open_rows:
            eci_val = _parse_float(r.get("eci"))
            if eci_val is None:
                continue
            date_str = r.get("date") or ""
            if date_str and date_str < "2024-06-01" and len(model_map) >= 60:
                continue
            disp = r.get("Display name") or r.get("Model") or ""
            if not disp:
                continue
            if eci_val > top_open_eci or top_open_model == "Open Frontier":
                top_open_model = disp
                top_open_eci = eci_val

            key = normalize_model_key(disp)
            meta = all_models_lookup.get(key, {})
            ci_low = _parse_float(r.get("eci_ci_low"))
            ci_high = _parse_float(r.get("eci_ci_high"))
            citations = [
                BenchmarkCitation(
                    source_id="epoch_ai",
                    source_name="Epoch Capabilities Index (ECI)",
                    organization="Epoch AI",
                    metric_name="ECI Score",
                    score=round(eci_val, 2),
                    unit="ECI points",
                    scale_max=round(top_closed_eci, 1),
                    ci_low=round(ci_low, 2) if ci_low is not None else None,
                    ci_high=round(ci_high, 2) if ci_high is not None else None,
                    measured_date=date_str or None,
                    url=EPOCH_BENCH_HUB_URL,
                )
            ]

            model_map[key] = EpochModelRaw(
                display_name=disp,
                organization=r.get("Organization") or meta.get("Organization") or "Unknown",
                country=r.get("Country (of organization)") or meta.get("Country (of organization)") or None,
                release_date=date_str or meta.get("Publication date") or None,
                accessibility=r.get("Model accessibility") or meta.get("Model accessibility") or "Open weights",
                eci=round(eci_val, 2),
                eci_ci_low=round(ci_low, 2) if ci_low is not None else None,
                eci_ci_high=round(ci_high, 2) if ci_high is not None else None,
                parameters=_parse_float(meta.get("Parameters")),
                active_parameters=_parse_float(meta.get("Active parameters")),
                base_model=meta.get("Base model") or None,
                finetune_compute=_parse_float(meta.get("Finetune compute (FLOP)")),
                reference_url=meta.get("Link") or None,
                citations=citations,
            )

        # 4. Attach sub-benchmark scores from Epoch ZIP (GPQA Diamond, SWE-bench Verified, MATH L5, etc.)
        for fname, label, scale, unit in SUB_BENCHMARKS:
            if fname not in zf.namelist():
                continue
            sub_txt = zf.read(fname).decode("utf-8", errors="replace")
            best_by_key: dict[str, tuple[float, str | None]] = {}
            for raw in csv.DictReader(io.StringIO(sub_txt)):
                row = _strip_row(raw)
                ver = row.get("Model version") or row.get("Model") or ""
                if not ver:
                    continue
                score = _parse_float(row.get("Best score (across scorers)")) or _parse_float(
                    row.get("mean_score")
                )
                if score is None:
                    continue
                pct_score = round(score * scale if score <= 1.0 else score, 2)
                rel_date = row.get("Release date") or None

                candidates = {normalize_model_key(ver)}
                mapped_group = version_to_group.get(normalize_model_key(ver))
                if mapped_group:
                    candidates.add(normalize_model_key(mapped_group))

                for cand_key in candidates:
                    if not cand_key:
                        continue
                    prev = best_by_key.get(cand_key)
                    if prev is None or pct_score > prev[0]:
                        best_by_key[cand_key] = (pct_score, rel_date)

            for key, model in model_map.items():
                matched = best_by_key.get(key)
                if not matched:
                    continue
                pct_score, m_date = matched
                if fname == "gpqa_diamond.csv":
                    model.gpqa_diamond = pct_score
                elif fname == "swe_bench_verified.csv":
                    model.swe_bench_verified = pct_score
                elif fname == "math_level_5.csv":
                    model.math_level_5 = pct_score

                model.citations.append(
                    BenchmarkCitation(
                        source_id="epoch_ai",
                        source_name="Epoch AI Benchmarking Hub",
                        organization="Epoch AI",
                        metric_name=label,
                        score=pct_score,
                        unit=unit,
                        scale_max=100.0,
                        measured_date=m_date or model.release_date,
                        url=EPOCH_BENCH_HUB_URL,
                    )
                )

        # Keep top 65 most relevant open-weight models by ECI score & recency.
        models = sorted(
            model_map.values(),
            key=lambda m: (m.eci or 0.0, m.release_date or ""),
            reverse=True,
        )[:65]

        source_info = BenchmarkSourceInfo(
            id="epoch_ai",
            name="Epoch AI Benchmarking Hub & AI Models DB",
            organization="Epoch AI",
            category="3rd_party_benchmark",
            methodology=(
                "Independent nonprofit benchmark aggregator & capability index (ECI) normalizing "
                "GPQA Diamond, FrontierMath, SWE-bench Verified, MATH Level 5, SimpleQA, and HLE "
                "across standardized model evaluations."
            ),
            independence_note="Independent 501(c)(3) AI research institute; no model-vendor hosting revenue.",
            url=EPOCH_BENCH_HUB_URL,
            api_endpoint=EPOCH_BENCHMARK_ZIP_URL,
            status="live" if is_live else "cached",
            records_ingested=len(models),
            last_updated=now_iso,
            refresh_tier="Tier 2 (Twice Weekly: Mon & Thu)",
        )
        return EpochCollectorResult(
            source_info=source_info,
            top_closed_model=top_closed_model,
            top_closed_eci=round(top_closed_eci, 2),
            top_open_model=top_open_model,
            top_open_eci=round(top_open_eci, 2),
            models=models,
            all_models_lookup=all_models_lookup,
        )

    except Exception as exc:
        source_info = BenchmarkSourceInfo(
            id="epoch_ai",
            name="Epoch AI Benchmarking Hub & AI Models DB",
            organization="Epoch AI",
            category="3rd_party_benchmark",
            methodology="Independent capability index (ECI) and standardized scientific/coding evals.",
            independence_note="Independent 501(c)(3) AI research institute.",
            url=EPOCH_BENCH_HUB_URL,
            api_endpoint=EPOCH_BENCHMARK_ZIP_URL,
            status="error",
            records_ingested=0,
            last_updated=now_iso,
            refresh_tier="Tier 2 (Twice Weekly: Mon & Thu)",
            error_message=str(exc),
        )
        return EpochCollectorResult(
            source_info=source_info,
            top_closed_model="Closed Frontier",
            top_closed_eci=170.0,
            top_open_model="Open Frontier",
            top_open_eci=155.0,
            models=[],
            all_models_lookup={},
        )
