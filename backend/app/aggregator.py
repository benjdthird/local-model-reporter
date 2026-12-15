"""Core entity-resolution, composite intelligence scoring, CFO synthesis, and snapshot persistence."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import httpx

from app.collectors.artificial_analysis import collect_artificial_analysis
from app.collectors.epoch_ai import collect_epoch_ai
from app.collectors.huggingface import (
    HuggingFaceModelRaw,
    collect_huggingface,
    fetch_hf_details,
)
from app.collectors.livebench import collect_livebench
from app.collectors.lmarena import collect_lmarena
from app.collectors.openrouter import collect_openrouter
from app.collectors.utils import (
    DATA_DIR,
    FRONTEND_PUBLIC_DIR,
    SNAPSHOTS_DIR,
    ensure_data_dirs,
    normalize_family_key,
    normalize_model_key,
)
from app.collectors.x_radar import collect_x_signals, load_x_radar_config
from app.exporters import export_report_artifacts
from app.hardware import (
    build_tco_comparison,
    detect_native_iq2_24gb,
    estimate_hardware_profile,
    resolve_parameter_counts,
)
from app.hype_verifier import verify_signals_batch
from app.lineage import classify_lineage, classify_license
from app.llm_analyst import NEMOTRON_HF_REPO, synthesize_cfo_briefing
from app.scheduler import load_schedule_config, mark_tiers_executed
from app.schemas import (
    BenchmarkCitation,
    ExecutiveSummary,
    FrontierReference,
    MarketAlert,
    MarketReport,
    ModelRecord,
    ReportDelta,
    SnapshotSummary,
)

LATEST_REPORT_FILE = DATA_DIR / "latest-report.json"

_VARIANT_MODIFIERS: tuple[str, ...] = (
    "abliterated",
    "alliterated",
    "heretic",
    "uncensored",
    "gguf",
    "awq",
    "gptq",
    "exl2",
    "exl3",
    "mlx",
    "qat",
    "distill",
    "merge",
    "mergekit",
    "hermes",
    "dolphin",
    "tulu",
    "lora",
    "coder",
    "math",
    "flash",
    "pro",
    "mini",
    "small",
    "medium",
    "large",
    "max",
    "air",
    "lite",
    "nano",
    "ultra",
    "turbo",
)

_SIZE_TOKEN_RE = re.compile(r"(?<![a-z0-9])(\d+(?:\.\d+)?)\s*[bB](?![a-z0-9])")


def _variant_signature(name: str | None) -> tuple[frozenset[str], str | None]:
    low = (name or "").lower()
    mods = frozenset(m for m in _VARIANT_MODIFIERS if re.search(rf"(?:^|[^a-z0-9]){m}(?:$|[^a-z0-9])", low))
    sizes = _SIZE_TOKEN_RE.findall(low)
    size_sig = sizes[0] if sizes else None
    return mods, size_sig


def _has_blocking_lineage_modifier(name: str | None) -> bool:
    low = (name or "").lower()
    return any(
        tok in low
        for tok in (
            "abliterat",
            "alliterat",
            "heretic",
            "uncensored",
            "gguf",
            "awq",
            "gptq",
            "exl2",
            "mlx",
            "qat",
            "distill",
            "merge",
            "hermes",
            "dolphin",
        )
    )


@dataclass
class _WorkingModel:
    """Mutable builder accumulating cross-source metadata before Pydantic validation."""

    key: str
    display_name: str
    organization: str
    country: str | None = None
    release_date: str | None = None
    huggingface_id: str | None = None
    openrouter_id: str | None = None
    license_name: str | None = None
    epoch_accessibility: str | None = None
    epoch_params: float | None = None
    epoch_active_params: float | None = None
    epoch_base_model: str | None = None
    epoch_finetune_compute: float | None = None
    hf_total_params: float | None = None
    hf_base_model: str | None = None
    hf_base_relation: str | None = None
    hf_tags: list[str] = field(default_factory=list)
    context_length: int | None = None
    downloads_30d: int | None = None
    likes: int | None = None
    trending_score: float | None = None
    epoch_eci: float | None = None
    lmarena_elo: float | None = None
    livebench_avg: float | None = None
    gpqa_diamond: float | None = None
    swe_bench_verified: float | None = None
    math_level_5: float | None = None
    aa_index: float | None = None
    prompt_per_1m_usd: float | None = None
    completion_per_1m_usd: float | None = None
    summary: str | None = None
    external_links: dict[str, str] = field(default_factory=dict)
    citations: list[BenchmarkCitation] = field(default_factory=list)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "model"


def _compute_composite_score(
    m: _WorkingModel,
    top_closed_eci: float,
    top_closed_elo: float,
) -> float | None:
    """Calculate 0-100 normalized composite intelligence strictly from 3rd-party evals."""
    weighted_terms: list[tuple[float, float]] = []

    if m.epoch_eci is not None:
        eci_span = max(20.0, top_closed_eci - 80.0)
        norm_eci = max(0.0, min(100.0, (m.epoch_eci - 80.0) / eci_span * 100.0))
        weighted_terms.append((norm_eci, 0.42))

    if m.lmarena_elo is not None:
        elo_span = max(100.0, top_closed_elo - 1100.0)
        norm_elo = max(0.0, min(100.0, (m.lmarena_elo - 1100.0) / elo_span * 100.0))
        weighted_terms.append((norm_elo, 0.30))

    if m.livebench_avg is not None:
        weighted_terms.append((max(0.0, min(100.0, m.livebench_avg)), 0.14))

    if m.gpqa_diamond is not None:
        weighted_terms.append((max(0.0, min(100.0, m.gpqa_diamond)), 0.09))

    if m.swe_bench_verified is not None:
        weighted_terms.append((max(0.0, min(100.0, m.swe_bench_verified)), 0.05))

    if m.aa_index is not None:
        weighted_terms.append((max(0.0, min(100.0, m.aa_index)), 0.15))

    if not weighted_terms:
        return None

    total_weight = sum(w for _, w in weighted_terms)
    score = sum(val * w for val, w in weighted_terms) / total_weight
    return round(score, 1)


def _match_open_record(
    candidate_name: str,
    records_by_key: dict[str, _WorkingModel],
    allow_substring: bool = False,
) -> _WorkingModel | None:
    key = normalize_model_key(candidate_name)
    if not key:
        return None
    if key in records_by_key:
        return records_by_key[key]

    if not allow_substring:
        return None

    cand_mods, cand_size = _variant_signature(candidate_name)
    cand_blocked = _has_blocking_lineage_modifier(candidate_name)
    best: _WorkingModel | None = None
    best_len_diff = 999

    for rec_key, rec in records_by_key.items():
        if _has_blocking_lineage_modifier(rec.display_name) != cand_blocked:
            continue
        rec_mods, rec_size = _variant_signature(rec.display_name)
        if cand_size != rec_size:
            continue
        if cand_mods != rec_mods:
            continue
        if len(key) >= 6 and (key in rec_key or rec_key in key):
            diff = abs(len(key) - len(rec_key))
            if diff < best_len_diff:
                best = rec
                best_len_diff = diff
    return best


def _apply_hf_metadata(target: _WorkingModel, hf: HuggingFaceModelRaw) -> None:
    if not target.huggingface_id:
        target.huggingface_id = hf.model_id
    target.external_links.setdefault("huggingface", f"https://huggingface.co/{hf.model_id}")
    if hf.total_params and not target.hf_total_params:
        target.hf_total_params = hf.total_params
    if hf.base_model and not target.hf_base_model:
        target.hf_base_model = hf.base_model
    if hf.base_model_relation and not target.hf_base_relation:
        target.hf_base_relation = hf.base_model_relation
    if hf.tags:
        for t in hf.tags:
            if t not in target.hf_tags:
                target.hf_tags.append(t)
    if hf.license_name and not target.license_name:
        target.license_name = hf.license_name
    if hf.context_length and not target.context_length:
        target.context_length = hf.context_length
    target.downloads_30d = max(target.downloads_30d or 0, hf.downloads)
    target.likes = max(target.likes or 0, hf.likes)
    if hf.trending_score is not None:
        target.trending_score = hf.trending_score
    if not target.release_date and (hf.created_at or hf.last_modified):
        target.release_date = hf.created_at or hf.last_modified


def _pick_summary_dict(m: ModelRecord | None) -> dict | None:
    if m is None:
        return None
    hw = next(
        (o for o in m.hardware.options if o.precision == m.hardware.recommended_production_precision),
        m.hardware.options[0] if m.hardware.options else None,
    )
    return {
        "id": m.id,
        "display_name": m.display_name,
        "organization": m.organization,
        "lineage_type": m.lineage.lineage_type,
        "license_name": m.license_name,
        "composite_intelligence_score": m.composite_intelligence_score,
        "epoch_eci": m.epoch_eci,
        "lmarena_elo": m.lmarena_elo,
        "recommended_hardware": hw.recommended_hardware if hw else "Unknown",
        "monthly_opex_usd": hw.est_monthly_cloud_opex_usd if hw else None,
        "est_capex_usd": hw.est_capex_usd if hw else None,
        "blended_api_per_1m_usd": m.tco.blended_api_per_1m_usd,
    }


def _load_previous_snapshot() -> MarketReport | None:
    if not SNAPSHOTS_DIR.exists():
        return None
    files = sorted(SNAPSHOTS_DIR.glob("report-*.json"))
    if not files:
        return None
    try:
        return MarketReport.model_validate_json(files[-1].read_text(encoding="utf-8"))
    except Exception:
        return None


def list_snapshots() -> list[SnapshotSummary]:
    """Return metadata for stored historical report snapshots newest-first."""
    ensure_data_dirs()
    summaries: list[SnapshotSummary] = []
    for path in sorted(SNAPSHOTS_DIR.glob("report-*.json"), reverse=True):
        try:
            rep = MarketReport.model_validate_json(path.read_text(encoding="utf-8"))
            summaries.append(
                SnapshotSummary(
                    report_id=rep.report_id,
                    generated_at=rep.generated_at,
                    total_models_tracked=rep.executive_summary.total_models_tracked,
                    benchmarked_models_count=rep.executive_summary.benchmarked_models_count,
                    frontier_parity_pct=rep.executive_summary.frontier_parity_pct,
                )
            )
        except Exception:
            continue
    return summaries


def load_report_by_id(report_id: str) -> MarketReport | None:
    """Load a specific stored snapshot by report_id."""
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", report_id)
    path = SNAPSHOTS_DIR / f"report-{safe_id}.json"
    if not path.exists():
        return None
    return MarketReport.model_validate_json(path.read_text(encoding="utf-8"))


def load_latest_report() -> MarketReport | None:
    """Load the latest persisted report from disk if available."""
    if not LATEST_REPORT_FILE.exists():
        return None
    try:
        return MarketReport.model_validate_json(LATEST_REPORT_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None


async def run_market_scan(triggered_tiers: list[str] | None = None) -> MarketReport:
    """Execute live data collection across 3rd-party sources and generate a CFO report."""
    ensure_data_dirs()
    previous_snapshot = _load_previous_snapshot()

    async with httpx.AsyncClient(
        headers={"User-Agent": "LocalModelReporter/1.0 (+CFO Intelligence Bot)"},
        follow_redirects=True,
    ) as client:
        epoch_res, lmarena_res, livebench_res, openrouter_res, hf_res, aa_res = await _gather_all(
            client
        )

        # Build canonical working dictionary starting from verified Epoch AI & LMArena open-weight models.
        records: dict[str, _WorkingModel] = {}

        for em in epoch_res.models:
            key = normalize_model_key(em.display_name)
            if not key:
                continue
            wm = _WorkingModel(
                key=key,
                display_name=em.display_name,
                organization=em.organization,
                country=_normalize_country(em.country),
                release_date=em.release_date,
                epoch_accessibility=em.accessibility,
                epoch_params=em.parameters,
                epoch_active_params=em.active_parameters,
                epoch_base_model=em.base_model,
                epoch_finetune_compute=em.finetune_compute,
                epoch_eci=em.eci,
                gpqa_diamond=em.gpqa_diamond,
                swe_bench_verified=em.swe_bench_verified,
                math_level_5=em.math_level_5,
                citations=list(em.citations),
                external_links={"epoch_ai": "https://epoch.ai/benchmarks"},
            )
            if em.reference_url:
                wm.external_links["model_card"] = em.reference_url
            records[key] = wm

        for lm in lmarena_res.models:
            matched = _match_open_record(lm.model_name, records, allow_substring=True)
            if matched:
                matched.lmarena_elo = lm.rating
                matched.citations.append(lm.citation)
                if not matched.license_name:
                    matched.license_name = lm.license_name
                if not matched.release_date and lm.publish_date:
                    matched.release_date = lm.publish_date
                matched.external_links["lmarena"] = lm.citation.url
            else:
                key = normalize_model_key(lm.model_name)
                if not key:
                    continue
                epoch_meta = epoch_res.all_models_lookup.get(key, {})
                wm = _WorkingModel(
                    key=key,
                    display_name=lm.model_name,
                    organization=lm.organization,
                    country=_normalize_country(epoch_meta.get("Country (of organization)")),
                    release_date=lm.publish_date or epoch_meta.get("Publication date") or None,
                    license_name=lm.license_name,
                    epoch_accessibility=epoch_meta.get("Model accessibility") or None,
                    epoch_params=_opt_float(epoch_meta.get("Parameters")),
                    epoch_active_params=_opt_float(epoch_meta.get("Active parameters")),
                    epoch_base_model=epoch_meta.get("Base model") or None,
                    epoch_finetune_compute=_opt_float(epoch_meta.get("Finetune compute (FLOP)")),
                    lmarena_elo=lm.rating,
                    citations=[lm.citation],
                    external_links={"lmarena": lm.citation.url},
                )
                records[key] = wm

        # Match OpenRouter open-weight catalog entries & retain top hosted models
        or_sorted = sorted(
            openrouter_res.models,
            key=lambda x: x.created_date or "",
            reverse=True,
        )
        for orm in or_sorted:
            matched = None
            if orm.hugging_face_id:
                matched = _match_open_record(orm.hugging_face_id, records, allow_substring=False)
            if not matched:
                clean_or_name = orm.name.split(":", 1)[-1].strip() if ":" in orm.name else orm.name
                matched = _match_open_record(clean_or_name, records, allow_substring=True)

            if matched:
                matched.openrouter_id = orm.openrouter_id
                if orm.hugging_face_id and not matched.huggingface_id:
                    matched.huggingface_id = orm.hugging_face_id
                    matched.external_links.setdefault(
                        "huggingface", f"https://huggingface.co/{orm.hugging_face_id}"
                    )
                matched.context_length = orm.context_length or matched.context_length
                matched.prompt_per_1m_usd = orm.prompt_per_1m_usd
                matched.completion_per_1m_usd = orm.completion_per_1m_usd
                matched.summary = matched.summary or _short_summary(orm.description)
                matched.external_links["openrouter"] = orm.url
                if not matched.release_date and orm.created_date:
                    matched.release_date = orm.created_date
            elif orm.hugging_face_id and len(records) < 92:
                # Include notable recent OpenRouter open-weight releases
                clean_name = orm.name.split(":", 1)[-1].strip() if ":" in orm.name else orm.name
                org = orm.openrouter_id.split("/")[0] if "/" in orm.openrouter_id else "Unknown"
                key = normalize_model_key(orm.hugging_face_id or clean_name)
                if not key or key in records:
                    continue
                epoch_meta = epoch_res.all_models_lookup.get(normalize_model_key(clean_name), {})
                wm = _WorkingModel(
                    key=key,
                    display_name=clean_name,
                    organization=org,
                    country=_normalize_country(epoch_meta.get("Country (of organization)")),
                    release_date=orm.created_date,
                    huggingface_id=orm.hugging_face_id,
                    openrouter_id=orm.openrouter_id,
                    epoch_accessibility=epoch_meta.get("Model accessibility") or None,
                    epoch_params=_opt_float(epoch_meta.get("Parameters")),
                    epoch_active_params=_opt_float(epoch_meta.get("Active parameters")),
                    epoch_base_model=epoch_meta.get("Base model") or None,
                    context_length=orm.context_length,
                    prompt_per_1m_usd=orm.prompt_per_1m_usd,
                    completion_per_1m_usd=orm.completion_per_1m_usd,
                    summary=_short_summary(orm.description),
                    external_links={
                        "openrouter": orm.url,
                        "huggingface": f"https://huggingface.co/{orm.hugging_face_id}",
                    },
                )
                records[key] = wm

        # Enrich matched huggingface_id records via HF API details
        needed_hf_ids = [
            hid
            for hid in [
                NEMOTRON_HF_REPO,
                *(r.huggingface_id for r in records.values() if r.huggingface_id),
            ]
            if hid and hid not in hf_res.models
        ]
        enriched_hf = await fetch_hf_details(client, needed_hf_ids, hf_res.models)
        all_hf = {**hf_res.models, **enriched_hf}
        if NEMOTRON_HF_REPO in enriched_hf and "bot_runtime_nemotron" not in enriched_hf[NEMOTRON_HF_REPO].stream_sources:
            enriched_hf[NEMOTRON_HF_REPO].stream_sources.append("bot_runtime_nemotron")

        for rec in records.values():
            if rec.huggingface_id and rec.huggingface_id in all_hf:
                _apply_hf_metadata(rec, all_hf[rec.huggingface_id])
            else:
                # Try normalized match against HF native models (without absorbing variants)
                for hfm in all_hf.values():
                    if _has_blocking_lineage_modifier(hfm.model_id) != _has_blocking_lineage_modifier(
                        rec.display_name
                    ):
                        continue
                    if normalize_model_key(hfm.model_id) == rec.key:
                        _apply_hf_metadata(rec, hfm)
                        break

        # Build family lookup for parameter fallback across dated variants (e.g. DeepSeek-V4.1-Flash-20260910)
        family_params_lookup: dict[str, tuple[float | None, float | None]] = {}
        for meta in epoch_res.all_models_lookup.values():
            p = _opt_float(meta.get("Parameters"))
            ap = _opt_float(meta.get("Active parameters"))
            if p:
                fkey = normalize_family_key(meta.get("Model"))
                if fkey and fkey not in family_params_lookup:
                    family_params_lookup[fkey] = (p, ap)

        # Add distinct Hugging Face Radar discoveries across Abliterated, Derivative, Fine-Tuned, and Trending
        # Allocate explicit per-stream quotas so every lineage category is well represented.
        stream_quotas: tuple[tuple[str, int], ...] = (
            ("bot_runtime_nemotron", 2),
            ("abliterated_downloads", 8),
            ("heretic_downloads", 4),
            ("derivative_distill", 8),
            ("derivative_mergekit", 4),
            ("finetune_hermes", 5),
            ("finetune_dolphin", 5),
            ("trending", 12),
        )
        for stream_name, quota in stream_quotas:
            stream_items = sorted(
                (hfm for hfm in all_hf.values() if stream_name in hfm.stream_sources),
                key=lambda x: (x.trending_score or 0.0, x.downloads),
                reverse=True,
            )
            added = 0
            for hfm in stream_items:
                if added >= quota:
                    break
                if any(r.huggingface_id == hfm.model_id for r in records.values()):
                    continue
                key = normalize_model_key(hfm.model_id)
                if not key:
                    continue
                if key in records:
                    key = f"{normalize_model_key(hfm.author)}_{key}"
                    if key in records:
                        continue

                short_name = hfm.model_id.split("/", 1)[-1]
                records[key] = _WorkingModel(
                    key=key,
                    display_name=short_name,
                    organization=hfm.author,
                    huggingface_id=hfm.model_id,
                    release_date=hfm.created_at or hfm.last_modified,
                    hf_total_params=hfm.total_params,
                    hf_base_model=hfm.base_model,
                    hf_base_relation=hfm.base_model_relation,
                    hf_tags=list(hfm.tags),
                    license_name=hfm.license_name,
                    context_length=hfm.context_length,
                    downloads_30d=hfm.downloads,
                    likes=hfm.likes,
                    trending_score=hfm.trending_score,
                    external_links={"huggingface": f"https://huggingface.co/{hfm.model_id}"},
                )
                added += 1

        # Match LiveBench & Optional Artificial Analysis strictly against identified open-weight records
        for lbm in livebench_res.models:
            matched = _match_open_record(lbm.model_name, records, allow_substring=True)
            if matched:
                matched.livebench_avg = lbm.global_average
                matched.citations.append(lbm.citation)
                matched.external_links["livebench"] = lbm.citation.url

        for aam in aa_res.models:
            matched = _match_open_record(aam.name, records, allow_substring=True)
            if matched and aam.citation:
                matched.aa_index = aam.intelligence_index
                matched.citations.append(aam.citation)
                matched.external_links["artificial_analysis"] = aam.citation.url

        # First pass: compute direct composite scores and map base-model citations for unverified forks
        top_closed_eci = epoch_res.top_closed_eci
        top_closed_elo = lmarena_res.top_closed_elo

        direct_citations_by_key: dict[str, list[BenchmarkCitation]] = {}
        for rec in records.values():
            if rec.citations:
                direct_citations_by_key[normalize_model_key(rec.display_name)] = rec.citations
                if rec.huggingface_id:
                    direct_citations_by_key[normalize_model_key(rec.huggingface_id)] = rec.citations

        # Build final ModelRecord list
        final_models: list[ModelRecord] = []
        used_ids: set[str] = set()

        for rec in records.values():
            lic_name, lic_tier, comm_ok = classify_license(
                rec.license_name, rec.epoch_accessibility
            )
            base_model = rec.hf_base_model or rec.epoch_base_model
            lineage = classify_lineage(
                model_id=rec.huggingface_id or rec.openrouter_id or rec.display_name,
                display_name=rec.display_name,
                organization=rec.organization,
                tags=rec.hf_tags,
                base_model=base_model,
                base_model_relation=rec.hf_base_relation,
                epoch_finetune_compute=rec.epoch_finetune_compute,
                license_tier=lic_tier,
                description=rec.summary,
            )

            epoch_p = rec.epoch_params
            epoch_ap = rec.epoch_active_params
            if not epoch_p:
                fam = family_params_lookup.get(normalize_family_key(rec.display_name))
                if fam:
                    epoch_p, epoch_ap = fam

            total_b, active_b, is_moe, param_src = resolve_parameter_counts(
                epoch_p,
                epoch_ap,
                rec.hf_total_params,
                rec.display_name,
                rec.huggingface_id,
                rec.openrouter_id,
            )
            hw_profile = estimate_hardware_profile(
                total_params_b=total_b,
                active_params_b=active_b,
                is_moe=is_moe,
                param_source=param_src,
                context_length=rec.context_length,
                is_native_iq2_24gb=detect_native_iq2_24gb(
                    rec.display_name, rec.huggingface_id, rec.openrouter_id
                ),
            )
            tco = build_tco_comparison(
                hardware=hw_profile,
                prompt_per_1m_usd=rec.prompt_per_1m_usd,
                completion_per_1m_usd=rec.completion_per_1m_usd,
                closed_frontier_blended_per_1m_usd=openrouter_res.closed_frontier_blended_per_1m_usd,
            )

            composite = _compute_composite_score(rec, top_closed_eci, top_closed_elo)
            citations = list(rec.citations)
            if citations and composite is not None:
                bench_status = "verified_3rd_party"
            else:
                bench_status = "unbenchmarked"
                if lineage.base_model:
                    base_key = normalize_model_key(lineage.base_model)
                    parent_cits = direct_citations_by_key.get(base_key)
                    if parent_cits:
                        bench_status = "base_inherited_unverified"
                        citations = [
                            c.model_copy(
                                update={
                                    "is_inherited_from_base": True,
                                    "source_name": f"{c.source_name} (Base Ref: {lineage.base_model})",
                                }
                            )
                            for c in parent_cits[:2]
                        ]

            slug = _slugify(rec.huggingface_id or rec.openrouter_id or rec.display_name)
            while slug in used_ids:
                slug = f"{slug}-v"
            used_ids.add(slug)

            final_models.append(
                ModelRecord(
                    id=slug,
                    display_name=rec.display_name,
                    organization=rec.organization,
                    country=rec.country,
                    release_date=rec.release_date,
                    huggingface_id=rec.huggingface_id,
                    openrouter_id=rec.openrouter_id,
                    license_name=lic_name,
                    license_tier=lic_tier,
                    commercial_use_allowed=comm_ok,
                    lineage=lineage,
                    benchmark_status=bench_status,
                    composite_intelligence_score=composite,
                    frontier_parity_pct=composite,
                    epoch_eci=rec.epoch_eci,
                    lmarena_elo=rec.lmarena_elo,
                    livebench_avg=rec.livebench_avg,
                    gpqa_diamond=rec.gpqa_diamond,
                    swe_bench_verified=rec.swe_bench_verified,
                    math_level_5=rec.math_level_5,
                    benchmarks=citations,
                    hardware=hw_profile,
                    tco=tco,
                    downloads_30d=rec.downloads_30d,
                    likes=rec.likes,
                    trending_score=rec.trending_score,
                    external_links=rec.external_links,
                    summary=rec.summary,
                )
            )

        # Sort models: verified 3rd-party ranked first by composite score, then downloads/trending.
        final_models.sort(
            key=lambda m: (
                1 if m.benchmark_status == "verified_3rd_party" else 0,
                m.composite_intelligence_score or -1.0,
                m.downloads_30d or 0,
                m.trending_score or 0.0,
            ),
            reverse=True,
        )

        # Compute Frontier Reference & Executive Summary
        top_open_norm_eci = round(
            max(0.0, min(100.0, (epoch_res.top_open_eci - 80.0) / max(20.0, top_closed_eci - 80.0) * 100.0)),
            1,
        )
        top_open_norm_elo = round(
            max(0.0, min(100.0, (lmarena_res.top_open_elo - 1100.0) / max(100.0, top_closed_elo - 1100.0) * 100.0)),
            1,
        )
        overall_parity = round((0.55 * top_open_norm_eci + 0.45 * top_open_norm_elo), 1)

        frontier_ref = FrontierReference(
            epoch_top_closed_model=epoch_res.top_closed_model,
            epoch_top_closed_eci=top_closed_eci,
            epoch_top_open_model=epoch_res.top_open_model,
            epoch_top_open_eci=epoch_res.top_open_eci,
            lmarena_top_closed_model=lmarena_res.top_closed_model,
            lmarena_top_closed_elo=top_closed_elo,
            lmarena_top_open_model=lmarena_res.top_open_model,
            lmarena_top_open_elo=lmarena_res.top_open_elo,
            closed_frontier_blended_per_1m_usd=openrouter_res.closed_frontier_blended_per_1m_usd,
            frontier_parity_pct=overall_parity,
        )

        lineage_counts = dict(Counter(m.lineage.lineage_type for m in final_models))
        for lt in ("native", "fine-tuned", "derivative", "abliterated"):
            lineage_counts.setdefault(lt, 0)
        license_counts = dict(Counter(m.license_tier for m in final_models))
        country_counts = dict(Counter((m.country or "Unspecified") for m in final_models))

        verified_models = [m for m in final_models if m.benchmark_status == "verified_3rd_party"]
        enterprise_native = [
            m
            for m in verified_models
            if m.lineage.lineage_type == "native"
            and m.commercial_use_allowed is True
            and m.hardware.min_monthly_cloud_opex_usd is not None
        ]
        best_native = next(
            (m for m in enterprise_native if m.license_tier == "permissive"),
            enterprise_native[0] if enterprise_native else (verified_models[0] if verified_models else None),
        )
        value_candidates = [
            m
            for m in verified_models
            if m.lineage.governance_risk in ("low", "moderate")
            and m.commercial_use_allowed is True
            and (m.composite_intelligence_score or 0) >= 65.0
            and m.hardware.min_monthly_cloud_opex_usd is not None
        ]
        best_value = max(
            value_candidates,
            key=lambda m: (m.composite_intelligence_score or 0.0)
            / max(100.0, float(m.hardware.min_monthly_cloud_opex_usd or 5000) ** 0.5),
            default=best_native,
        )
        low_cost_candidates = [
            m
            for m in verified_models
            if m.lineage.governance_risk in ("low", "moderate")
            and m.hardware.min_monthly_cloud_opex_usd is not None
            and m.hardware.min_monthly_cloud_opex_usd <= 2500
            and (m.composite_intelligence_score or 0) >= 50.0
        ]
        lowest_cost_capable = (
            max(low_cost_candidates, key=lambda m: m.composite_intelligence_score or 0.0)
            if low_cost_candidates
            else None
        )

        abliterated_models = [m for m in final_models if m.lineage.lineage_type == "abliterated"]
        alerts = _generate_alerts(final_models, frontier_ref, abliterated_models)

        now = datetime.now(timezone.utc)
        report_id = now.strftime("%Y%m%d-%H%M%S")
        delta = _compute_delta(previous_snapshot, final_models, overall_parity)
        schedule_cfg = mark_tiers_executed(triggered_tiers) if triggered_tiers else load_schedule_config()

        takeaways = [
            (
                f"Frontier Parity at {overall_parity:.1f}%: Top open-weight release ({epoch_res.top_open_model}, "
                f"ECI {epoch_res.top_open_eci:.1f}) trails closed frontier ({epoch_res.top_closed_model}, "
                f"ECI {epoch_res.top_closed_eci:.1f}) by {round(top_closed_eci - epoch_res.top_open_eci, 1)} index points."
            ),
            (
                f"Recommended Enterprise Native Pick: {best_native.display_name} ({best_native.organization}) "
                f"scores {best_native.composite_intelligence_score}/100 under {best_native.license_name}; "
                f"production FP8 sizing: {best_native.hardware.options[1].recommended_hardware if len(best_native.hardware.options) > 1 else 'N/A'} "
                f"(est. ${best_native.hardware.min_monthly_cloud_opex_usd:,}/mo cloud OpEx)."
                if best_native and best_native.hardware.min_monthly_cloud_opex_usd
                else "Verify hardware sizing on top native contenders before committing cluster CapEx."
            ),
            (
                f"Build-vs-Buy Break-Even: At ${openrouter_res.closed_frontier_blended_per_1m_usd:.2f}/1M closed-frontier "
                f"API spend, self-hosting a single-node/single-GPU open model pays back above ~400M–800M tokens/month; "
                f"low-volume workloads remain cheaper via managed OpenRouter APIs."
            ),
            (
                f"Governance Alert: {len(abliterated_models)} abliterated (refusal-removed; often typed 'alliterated') "
                f"models detected on Hugging Face Hub. Recommend automated registry blocking in CI/CD and external guardrail proxies."
            ),
        ]

        fallback_headline = (
            f"Open-weight AI reaches {overall_parity:.1f}% closed-frontier parity across {len(verified_models)} "
            f"3rd-party benchmarked models; {len(abliterated_models)} abliterated variants flagged for CISO governance."
        )
        llm_info, final_headline, final_takeaways = await synthesize_cfo_briefing(
            client,
            frontier_ref=frontier_ref,
            models=final_models,
            alerts=alerts,
            delta=delta,
            best_native=best_native,
            best_value=best_value,
            fallback_headline=fallback_headline,
            fallback_takeaways=takeaways,
        )

        exec_summary = ExecutiveSummary(
            headline=final_headline,
            total_models_tracked=len(final_models),
            benchmarked_models_count=len(verified_models),
            lineage_counts=lineage_counts,
            license_tier_counts=license_counts,
            country_counts=country_counts,
            frontier_parity_pct=overall_parity,
            best_enterprise_native_pick=_pick_summary_dict(best_native),
            best_value_pick=_pick_summary_dict(best_value),
            lowest_cost_capable_pick=_pick_summary_dict(lowest_cost_capable),
            abliterated_alert_count=len(abliterated_models),
            key_takeaways=final_takeaways,
            glossary_notes={
                "native": "First-party foundation/instruct/reasoning weights released directly by the primary research lab.",
                "fine-tuned": "Post-trained models adapted via SFT, DPO, RLHF, or LoRA for domain or instruction alignment.",
                "derivative": "Structural derivatives including knowledge distillations, weight merges (MergeKit), or quantized repackagings (GGUF/AWQ/GPTQ/MLX/QAT).",
                "abliterated": (
                    "Refusal-ablated ('uncensored') weights whose safety refusal vector has been orthogonally stripped — "
                    "frequently dictated or mistyped as 'alliterated'. Carries Critical brand-safety and regulatory risk."
                ),
            },
        )

        x_cfg = load_x_radar_config()
        x_res = await collect_x_signals(client, x_cfg, hf_models=list(all_hf.values()))
        verified_x = (
            await verify_signals_batch(client, x_res.raw_signals, final_models)
            if x_cfg.enabled and x_res.raw_signals
            else []
        )

        # Surface top verified market-moving or likely-hype social signal in CFO alerts
        top_x_mm = next((s for s in verified_x if s.verdict == "market_moving"), None)
        if top_x_mm:
            alerts.append(
                MarketAlert(
                    severity="info",
                    category="frontier_release",
                    title=f"X/Social Radar Verified Market-Mover: {top_x_mm.extracted_model_name}",
                    detail=top_x_mm.subagent_rationale,
                    model_id=top_x_mm.matched_catalog_model_id,
                )
            )
        top_x_hype = next((s for s in verified_x if s.verdict == "likely_hype"), None)
        if top_x_hype:
            alerts.append(
                MarketAlert(
                    severity="warning",
                    category="governance_abliterated",
                    title=f"X/Social Subagent Flagged Hype/Wrapper: {top_x_hype.extracted_model_name}",
                    detail=top_x_hype.subagent_rationale,
                    model_id=top_x_hype.matched_catalog_model_id,
                )
            )

        sources = [
            epoch_res.source_info,
            lmarena_res.source_info,
            livebench_res.source_info,
            openrouter_res.source_info,
            hf_res.source_info,
            aa_res.source_info,
            x_res.source_info,
        ]

        report = MarketReport(
            report_id=report_id,
            generated_at=now.isoformat(),
            report_period=now.strftime("%B %Y Market Snapshot"),
            executive_summary=exec_summary,
            frontier_reference=frontier_ref,
            sources=sources,
            alerts=alerts,
            delta=delta,
            schedule=schedule_cfg,
            bot_llm=llm_info,
            x_radar_config=x_res.config,
            x_signals=verified_x,
            models=final_models,
        )

        _persist_report(report)
        return report


async def _gather_all(client: httpx.AsyncClient):
    import asyncio

    return await asyncio.gather(
        collect_epoch_ai(client),
        collect_lmarena(client),
        collect_livebench(client),
        collect_openrouter(client),
        collect_huggingface(client),
        collect_artificial_analysis(client),
    )


def _generate_alerts(
    models: list[ModelRecord],
    frontier_ref: FrontierReference,
    abliterated: list[ModelRecord],
) -> list[MarketAlert]:
    alerts: list[MarketAlert] = []
    if frontier_ref.frontier_parity_pct >= 85.0:
        alerts.append(
            MarketAlert(
                severity="info",
                category="frontier_release",
                title=f"Open-Weight Frontier at {frontier_ref.frontier_parity_pct:.1f}% Parity",
                detail=(
                    f"{frontier_ref.epoch_top_open_model} (Epoch ECI {frontier_ref.epoch_top_open_eci:.1f}) and "
                    f"{frontier_ref.lmarena_top_open_model} (LMArena Elo {frontier_ref.lmarena_top_open_elo:.0f}) "
                    f"closely rival closed-API leaders while allowing full data residency."
                ),
            )
        )

    for ab in sorted(abliterated, key=lambda x: x.downloads_30d or 0, reverse=True)[:3]:
        alerts.append(
            MarketAlert(
                severity="critical",
                category="governance_abliterated",
                title=f"Abliterated Variant Watch: {ab.display_name}",
                detail=(
                    f"{ab.downloads_30d or 0:,} downloads on Hugging Face; refusal safety directions removed. "
                    "Enforce allow-list controls to prevent unauthorized developer pulls."
                ),
                model_id=ab.id,
            )
        )

    non_comm = [m for m in models if m.license_tier == "non_commercial" and (m.composite_intelligence_score or 0) >= 80]
    if non_comm:
        top_nc = non_comm[0]
        alerts.append(
            MarketAlert(
                severity="warning",
                category="license_risk",
                title=f"Commercial License Restriction on {top_nc.display_name}",
                detail=(
                    f"Despite a {top_nc.composite_intelligence_score}/100 intelligence score, {top_nc.display_name} "
                    f"carries '{top_nc.license_name}' — exclude from commercial production procurement."
                ),
                model_id=top_nc.id,
            )
        )
    return alerts


def _compute_delta(
    prev: MarketReport | None,
    current_models: list[ModelRecord],
    current_parity: float,
) -> ReportDelta:
    if prev is None:
        return ReportDelta(
            previous_snapshot_id=None,
            new_models_count=len(current_models),
            new_model_names=[m.display_name for m in current_models[:8]],
            new_abliterated_count=sum(1 for m in current_models if m.lineage.lineage_type == "abliterated"),
            frontier_parity_change_pct=None,
        )
    prev_ids = {m.id for m in prev.models}
    new_models = [m for m in current_models if m.id not in prev_ids]
    parity_diff = round(current_parity - prev.executive_summary.frontier_parity_pct, 2)
    return ReportDelta(
        previous_snapshot_id=prev.report_id,
        new_models_count=len(new_models),
        new_model_names=[m.display_name for m in new_models[:10]],
        new_abliterated_count=sum(1 for m in new_models if m.lineage.lineage_type == "abliterated"),
        frontier_parity_change_pct=parity_diff,
    )


def _persist_report(report: MarketReport) -> None:
    payload = report.model_dump_json(indent=2)
    LATEST_REPORT_FILE.write_text(payload, encoding="utf-8")
    snapshot_path = SNAPSHOTS_DIR / f"report-{report.report_id}.json"
    snapshot_path.write_text(payload, encoding="utf-8")
    export_report_artifacts(report)
    if FRONTEND_PUBLIC_DIR.exists():
        (FRONTEND_PUBLIC_DIR / "latest-report.json").write_text(payload, encoding="utf-8")


def save_report_state(report: MarketReport) -> MarketReport:
    """Persist an updated report (e.g. after on-demand X.com signal verification)."""
    ensure_data_dirs()
    _persist_report(report)
    return report


def _normalize_country(raw_country: str | None) -> str | None:
    if not raw_country:
        return None
    parts = [p.strip() for p in raw_country.split(",") if p.strip()]
    if not parts:
        return None
    unique: list[str] = []
    for p in parts:
        short = "United States" if p == "United States of America" else p
        if short not in unique:
            unique.append(short)
    if len(unique) == 1:
        return unique[0]
    return f"{unique[0]} / {unique[1]}"


def _opt_float(val: str | None) -> float | None:
    if not val:
        return None
    try:
        return float(val)
    except ValueError:
        return None


def _short_summary(desc: str | None) -> str | None:
    if not desc:
        return None
    clean = " ".join(desc.split())
    return clean[:240] + ("..." if len(clean) > 240 else "")
