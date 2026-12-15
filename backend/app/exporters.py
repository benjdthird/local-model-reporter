"""Boardroom-ready Markdown Executive Brief and flat CSV Ledger exporters."""

from __future__ import annotations

import csv
import io

from app.collectors.utils import DATA_DIR, ensure_data_dirs
from app.schemas import MarketReport, ModelRecord

LATEST_MD_FILE = DATA_DIR / "latest-cfo-brief.md"
LATEST_CSV_FILE = DATA_DIR / "latest-models.csv"


def _fmt_usd(val: int | float | None) -> str:
    if val is None:
        return "N/A"
    return f"${val:,.0f}"


def _fmt_num(val: float | None, suffix: str = "") -> str:
    if val is None:
        return "N/A"
    return f"{val:.1f}{suffix}"


def _primary_hw(model: ModelRecord):
    if not model.hardware.options:
        return None
    for opt in model.hardware.options:
        if opt.precision == model.hardware.recommended_production_precision:
            return opt
    return model.hardware.options[0]


def render_markdown_brief(report: MarketReport) -> str:
    """Render a CFO-ready Markdown executive intelligence briefing."""
    es = report.executive_summary
    fr = report.frontier_reference

    bot_llm_label = (
        f"{report.bot_llm.model_name} (`{report.bot_llm.status}` @ `{report.bot_llm.endpoint_url}`)"
        if report.bot_llm
        else "NVIDIA Nemotron 3.5 Bolt 74B-A9B (24GB IQ2)"
    )

    lines: list[str] = [
        "# Open-Weight AI Market Intelligence Report (CFO Executive Brief)",
        "",
        f"**Report ID:** `{report.report_id}` | **Generated:** {report.generated_at} | **Scope:** {report.report_period}",
        f"**Audience:** {es.generated_for}",
        f"**Bot Analyst Engine:** {bot_llm_label}",
        "",
        f"> **Headline:** {es.headline}",
        "",
        "## 1. Executive Scorecard & Frontier Parity",
        "",
        "| Metric | Current Value | CFO Benchmark Reference |",
        "| --- | --- | --- |",
        f"| **Open-Weight Frontier Parity** | **{es.frontier_parity_pct:.1f}%** | vs. {fr.epoch_top_closed_model} (Epoch ECI {fr.epoch_top_closed_eci:.1f}) & {fr.lmarena_top_closed_model} (LMArena Elo {fr.lmarena_top_closed_elo:.0f}) |",
        f"| **Top Open-Weight Model (Epoch ECI)** | {fr.epoch_top_open_model} | ECI **{fr.epoch_top_open_eci:.2f}** |",
        f"| **Top Open-Weight Model (LMArena)** | {fr.lmarena_top_open_model} | Elo **{fr.lmarena_top_open_elo:.1f}** |",
        f"| **Models Tracked / 3rd-Party Benchmarked** | {es.total_models_tracked} / {es.benchmarked_models_count} | Native: {es.lineage_counts.get('native', 0)}, Fine-Tuned: {es.lineage_counts.get('fine-tuned', 0)}, Derivative: {es.lineage_counts.get('derivative', 0)}, Abliterated: {es.lineage_counts.get('abliterated', 0)} |",
        f"| **Closed Frontier Blended API Reference** | ${fr.closed_frontier_blended_per_1m_usd:.2f} / 1M tokens | 75% input / 25% output blend |",
        f"| **Critical Governance Alerts (Abliterated)** | {es.abliterated_alert_count} | Refusal-ablated models flagged for CISO isolation |",
        "",
        "### Key Strategic Takeaways",
    ]
    for item in es.key_takeaways:
        lines.append(f"- {item}")

    if report.bot_llm and report.bot_llm.cfo_memo_narrative:
        lines.extend(
            [
                "",
                f"### CFO Analyst Memo ({report.bot_llm.model_name} — `{report.bot_llm.status}`)",
                "",
                report.bot_llm.cfo_memo_narrative,
            ]
        )
        if report.bot_llm.recommended_actions:
            lines.append("")
            for act in report.bot_llm.recommended_actions:
                lines.append(f"- **Action:** {act}")

    lines.extend(["", "### Top Executive Picks"])
    for label, pick in (
        ("Best Enterprise-Safe Native Pick", es.best_enterprise_native_pick),
        ("Best Value / Price-Performance Pick", es.best_value_pick),
        ("Lowest-Cost Capable Workstation/Single-GPU Pick", es.lowest_cost_capable_pick),
    ):
        if pick:
            lines.append(
                f"- **{label}:** **{pick.get('display_name')}** ({pick.get('organization')}) — "
                f"Composite Score `{pick.get('composite_intelligence_score')}`, "
                f"Hardware: `{pick.get('recommended_hardware')}`, "
                f"Est. Cloud OpEx: `{_fmt_usd(pick.get('monthly_opex_usd'))}/mo`, "
                f"License: `{pick.get('license_name')}`"
            )

    if report.alerts:
        lines.extend(["", "## 2. Governance & Market Alerts", ""])
        for alert in report.alerts[:10]:
            lines.append(f"- **[{alert.severity.upper()}] {alert.title}:** {alert.detail}")

    # Top Verified Enterprise & Native Leaders
    benchmarked = [m for m in report.models if m.benchmark_status == "verified_3rd_party"]
    lines.extend(
        [
            "",
            "## 3. Top Verified Open-Weight Models (3rd-Party Benchmarked)",
            "",
            "| Model | Org | Lineage | License | Composite | Epoch ECI | LMArena Elo | LiveBench | Params (Active) | Prod Hardware (FP8/INT4) | CapEx | Cloud/mo |",
            "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- | ---: | ---: |",
        ]
    )
    for m in benchmarked[:20]:
        hw = _primary_hw(m)
        p_str = (
            f"{m.hardware.total_params_b:g}B ({m.hardware.active_params_b:g}B act)"
            if m.hardware.total_params_b and m.hardware.is_moe
            else (f"{m.hardware.total_params_b:g}B" if m.hardware.total_params_b else "Unknown")
        )
        lines.append(
            f"| {m.display_name} | {m.organization} | `{m.lineage.lineage_type}` | {m.license_name} | "
            f"{_fmt_num(m.composite_intelligence_score)} | {_fmt_num(m.epoch_eci)} | "
            f"{_fmt_num(m.lmarena_elo)} | {_fmt_num(m.livebench_avg)} | {p_str} | "
            f"{hw.recommended_hardware if hw else 'N/A'} | "
            f"{_fmt_usd(hw.est_capex_usd if hw else None)} | "
            f"{_fmt_usd(hw.est_monthly_cloud_opex_usd if hw else None)} |"
        )

    # Lineage Breakdown: Abliterated, Fine-Tuned, Derivative Spotlights
    abliterated = [m for m in report.models if m.lineage.lineage_type == "abliterated"]
    lines.extend(
        [
            "",
            "## 4. Lineage & Governance Watchlist (Abliterated, Fine-Tuned, Derivative)",
            "",
            "> **Terminology Note:** *Abliterated* (frequently dictated or mistyped as *\"alliterated\"*) refers to "
            "open-weight models whose safety refusal direction has been orthogonally removed from model weights. "
            "These models carry **Critical Governance Risk** and are isolated below for CFO/CISO oversight.",
            "",
            "| Model | Lineage | Base Model | Governance Risk | Downloads (30d) | Min VRAM | Reason |",
            "| --- | --- | --- | --- | ---: | ---: | --- |",
        ]
    )
    watchlist = (
        abliterated[:8]
        + [m for m in report.models if m.lineage.lineage_type == "fine-tuned"][:6]
        + [m for m in report.models if m.lineage.lineage_type == "derivative"][:6]
    )
    for m in watchlist:
        dl = f"{m.downloads_30d:,}" if m.downloads_30d is not None else "N/A"
        vram = f"{m.hardware.min_vram_gb:.1f} GB" if m.hardware.min_vram_gb else "N/A"
        reason = m.lineage.classification_reasons[0] if m.lineage.classification_reasons else ""
        lines.append(
            f"| {m.display_name} | `{m.lineage.lineage_type}` | {m.lineage.base_model or 'N/A'} | "
            f"**{m.lineage.governance_risk.upper()}** | {dl} | {vram} | {reason} |"
        )

    lines.extend(
        [
            "",
            "## 5. Third-Party Intelligence & Benchmark Provenance",
            "",
            "| Source | Organization | Status | Records | Refresh Cadence | Independence & Methodology |",
            "| --- | --- | --- | ---: | --- | --- |",
        ]
    )
    for src in report.sources:
        lines.append(
            f"| [{src.name}]({src.url}) | {src.organization} | `{src.status}` | "
            f"{src.records_ingested} | {src.refresh_tier} | {src.methodology} |"
        )

    lines.extend(
        [
            "",
            "## 6. Recommended Market Monitoring Cadence",
            "",
            report.schedule.recommended_strategy_summary,
            "",
            "| Tier | Cadence | Cron | Sources Monitored | CFO Rationale |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for tier in report.schedule.tiers:
        lines.append(
            f"| {tier.name} | {tier.cadence_label} | `{tier.cron_expression}` | "
            f"{', '.join(tier.sources)} | {tier.rationale} |"
        )

    if report.x_signals:
        lines.extend(
            [
                "",
                "## 7. X.com & Social Radar — Subagent Hype vs. Market-Moving Audit",
                "",
                "| Model Claim | Source | Verdict | Market Impact | Hype Risk | CFO Action |",
                "| --- | --- | --- | ---: | ---: | --- |",
            ]
        )
        for sig in report.x_signals[:12]:
            lines.append(
                f"| {sig.extracted_model_name} | {sig.source_label} | `{sig.verdict}` | "
                f"{sig.market_impact_score}/100 | {sig.hype_risk_score}/100 | {sig.cfo_action} |"
            )

    lines.append("")
    return "\n".join(lines)


def render_csv_ledger(report: MarketReport) -> str:
    """Render a flat CSV table suitable for CFO spreadsheet and FP&A import."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "display_name",
            "organization",
            "country",
            "release_date",
            "lineage_type",
            "secondary_tags",
            "base_model",
            "governance_risk",
            "license_name",
            "license_tier",
            "commercial_use_allowed",
            "benchmark_status",
            "composite_intelligence_score",
            "frontier_parity_pct",
            "epoch_eci",
            "lmarena_elo",
            "livebench_avg",
            "gpqa_diamond",
            "swe_bench_verified",
            "math_level_5",
            "total_params_b",
            "active_params_b",
            "is_moe",
            "recommended_precision",
            "recommended_hardware",
            "min_vram_gb",
            "est_capex_usd",
            "est_monthly_cloud_opex_usd",
            "openrouter_prompt_per_1m_usd",
            "openrouter_completion_per_1m_usd",
            "breakeven_monthly_tokens_m",
            "annual_savings_at_500m_tokens_mo_usd",
            "downloads_30d",
            "huggingface_id",
            "openrouter_id",
        ]
    )
    for m in report.models:
        hw = _primary_hw(m)
        writer.writerow(
            [
                m.id,
                m.display_name,
                m.organization,
                m.country or "",
                m.release_date or "",
                m.lineage.lineage_type,
                ";".join(m.lineage.secondary_tags),
                m.lineage.base_model or "",
                m.lineage.governance_risk,
                m.license_name,
                m.license_tier,
                "" if m.commercial_use_allowed is None else str(m.commercial_use_allowed),
                m.benchmark_status,
                m.composite_intelligence_score if m.composite_intelligence_score is not None else "",
                m.frontier_parity_pct if m.frontier_parity_pct is not None else "",
                m.epoch_eci if m.epoch_eci is not None else "",
                m.lmarena_elo if m.lmarena_elo is not None else "",
                m.livebench_avg if m.livebench_avg is not None else "",
                m.gpqa_diamond if m.gpqa_diamond is not None else "",
                m.swe_bench_verified if m.swe_bench_verified is not None else "",
                m.math_level_5 if m.math_level_5 is not None else "",
                m.hardware.total_params_b if m.hardware.total_params_b is not None else "",
                m.hardware.active_params_b if m.hardware.active_params_b is not None else "",
                m.hardware.is_moe,
                m.hardware.recommended_production_precision,
                hw.recommended_hardware if hw else "",
                m.hardware.min_vram_gb if m.hardware.min_vram_gb is not None else "",
                hw.est_capex_usd if hw else "",
                hw.est_monthly_cloud_opex_usd if hw else "",
                m.tco.openrouter_prompt_per_1m_usd if m.tco.openrouter_prompt_per_1m_usd is not None else "",
                m.tco.openrouter_completion_per_1m_usd if m.tco.openrouter_completion_per_1m_usd is not None else "",
                m.tco.breakeven_monthly_tokens_m if m.tco.breakeven_monthly_tokens_m is not None else "",
                m.tco.annual_savings_at_500m_tokens_mo_usd if m.tco.annual_savings_at_500m_tokens_mo_usd is not None else "",
                m.downloads_30d if m.downloads_30d is not None else "",
                m.huggingface_id or "",
                m.openrouter_id or "",
            ]
        )
    return buf.getvalue()


def export_report_artifacts(report: MarketReport) -> tuple[str, str]:
    """Write Markdown brief and CSV ledger to disk and return their file paths."""
    ensure_data_dirs()
    md_text = render_markdown_brief(report)
    csv_text = render_csv_ledger(report)
    LATEST_MD_FILE.write_text(md_text, encoding="utf-8")
    LATEST_CSV_FILE.write_text(csv_text, encoding="utf-8")
    return str(LATEST_MD_FILE), str(LATEST_CSV_FILE)
