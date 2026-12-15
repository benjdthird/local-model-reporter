"""Local LLM CFO analyst runtime backed by NVIDIA Nemotron 3.5 Bolt 74B-A9B (24GB IQ2)."""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass

import httpx

from app.schemas import (
    BotAskResponse,
    BotLlmInfo,
    FrontierReference,
    MarketAlert,
    MarketReport,
    ModelRecord,
    ReportDelta,
)

NEMOTRON_MODEL_NAME = "NVIDIA Nemotron 3.5 Bolt 74B-A9B (24GB IQ2)"
NEMOTRON_HF_REPO = "nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-GGUF"
NEMOTRON_GGUF_FILE = "NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB.gguf"
NEMOTRON_DRAFTER_REPO = "nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-LiLiCorr-GGUF"
NEMOTRON_ARCHITECTURE = (
    "Hybrid Mamba-2 + Transformer LatentMoE (74B total / 9B active, native 2-bit QAT/IQ2)"
)
NEMOTRON_LICENSE = "OpenMDW-1.1"

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_CODE_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


@dataclass(frozen=True)
class BotLlmConfig:
    """Runtime settings read from environment variables."""

    base_url: str
    model_id: str
    api_key: str
    enabled: bool
    thinking: bool
    temperature: float
    timeout_seconds: float


def get_bot_llm_config() -> BotLlmConfig:
    """Load local Nemotron 3.5 Bolt 24GB OpenAI-compatible runtime settings from env."""
    base_url = (os.getenv("BOT_LLM_BASE_URL") or "http://127.0.0.1:8080/v1").strip().rstrip("/")
    model_id = (os.getenv("BOT_LLM_MODEL") or "NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB").strip()
    api_key = (os.getenv("BOT_LLM_API_KEY") or "not-needed").strip()
    enabled = (os.getenv("BOT_LLM_ENABLED") or "true").strip().lower() not in {"0", "false", "no", "off"}
    thinking = (os.getenv("BOT_LLM_THINKING") or "false").strip().lower() in {"1", "true", "yes", "on"}
    try:
        temperature = float(os.getenv("BOT_LLM_TEMPERATURE") or "0.6")
    except ValueError:
        temperature = 0.6
    try:
        timeout_seconds = float(os.getenv("BOT_LLM_TIMEOUT_SECONDS") or "120")
    except ValueError:
        timeout_seconds = 120.0
    return BotLlmConfig(
        base_url=base_url,
        model_id=model_id,
        api_key=api_key,
        enabled=enabled,
        thinking=thinking,
        temperature=temperature,
        timeout_seconds=timeout_seconds,
    )


def _strip_think_blocks(text: str) -> str:
    cleaned = _THINK_RE.sub("", text or "").strip()
    if "<think>" in cleaned.lower():
        cleaned = cleaned.split("</think>")[-1].strip()
    return cleaned


def _extract_json_object(text: str) -> dict | None:
    cleaned = _strip_think_blocks(text)
    fence = _CODE_FENCE_RE.search(cleaned)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except Exception:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                obj = json.loads(cleaned[start : end + 1])
                return obj if isinstance(obj, dict) else None
            except Exception:
                return None
    return None


def _base_info(
    cfg: BotLlmConfig,
    *,
    status: str,
    latency_ms: int | None = None,
    cfo_memo_narrative: str | None = None,
    recommended_actions: list[str] | None = None,
    fallback_reason: str | None = None,
    configured_model_id: str | None = None,
) -> BotLlmInfo:
    return BotLlmInfo(
        model_name=NEMOTRON_MODEL_NAME,
        hf_repo=NEMOTRON_HF_REPO,
        gguf_file=NEMOTRON_GGUF_FILE,
        drafter_repo=NEMOTRON_DRAFTER_REPO,
        vram_target_gb=24,
        architecture=NEMOTRON_ARCHITECTURE,
        license_name=NEMOTRON_LICENSE,
        endpoint_url=cfg.base_url,
        configured_model_id=configured_model_id or cfg.model_id,
        status=status,  # type: ignore[arg-type]
        latency_ms=latency_ms,
        cfo_memo_narrative=cfo_memo_narrative,
        recommended_actions=recommended_actions or [],
        fallback_reason=fallback_reason,
    )


def _resolve_served_model_id(cfg: BotLlmConfig, models_payload: dict) -> str:
    data = models_payload.get("data") if isinstance(models_payload, dict) else None
    if not isinstance(data, list) or not data:
        return cfg.model_id
    ids = [str(m.get("id") or "") for m in data if isinstance(m, dict) and m.get("id")]
    if cfg.model_id in ids:
        return cfg.model_id
    for mid in ids:
        if "nemotron" in mid.lower() or "bolt" in mid.lower():
            return mid
    return ids[0] if ids else cfg.model_id


async def probe_local_llm(client: httpx.AsyncClient | None = None) -> BotLlmInfo:
    """Check whether the local Nemotron 3.5 Bolt 74B-A9B (24GB) server is reachable."""
    cfg = get_bot_llm_config()
    if not cfg.enabled:
        return _base_info(
            cfg,
            status="disabled",
            fallback_reason="Local Nemotron 24GB analyst disabled via BOT_LLM_ENABLED=false.",
        )

    owns_client = client is None
    http = client or httpx.AsyncClient()
    t0 = time.perf_counter()
    try:
        resp = await http.get(
            f"{cfg.base_url}/models",
            headers={"Authorization": f"Bearer {cfg.api_key}"},
            timeout=2.5,
        )
        resp.raise_for_status()
        latency_ms = int((time.perf_counter() - t0) * 1000)
        served_id = _resolve_served_model_id(cfg, resp.json())
        return _base_info(
            cfg,
            status="live_local_llm",
            latency_ms=latency_ms,
            configured_model_id=served_id,
        )
    except Exception as exc:
        return _base_info(
            cfg,
            status="offline_fallback",
            fallback_reason=(
                f"Local Nemotron 24GB endpoint ({cfg.base_url}) unreachable ({type(exc).__name__}). "
                "Launch via scripts/start-nemotron-bolt-24gb.ps1 on a 24GB GPU."
            ),
        )
    finally:
        if owns_client:
            await http.aclose()


def build_deterministic_cfo_memo(
    frontier_ref: FrontierReference,
    models: list[ModelRecord],
    alerts: list[MarketAlert],
    best_native: ModelRecord | None,
    best_value: ModelRecord | None,
) -> tuple[str, list[str]]:
    """Build a strictly grounded deterministic CFO memo when Nemotron 24GB is offline."""
    verified_count = sum(1 for m in models if m.benchmark_status == "verified_3rd_party")
    abliterated_count = sum(1 for m in models if m.lineage.lineage_type == "abliterated")
    native_pick = best_native.display_name if best_native else frontier_ref.epoch_top_open_model
    value_pick = best_value.display_name if best_value else native_pick
    gap_eci = round(frontier_ref.epoch_top_closed_eci - frontier_ref.epoch_top_open_eci, 1)

    memo = (
        f"Across {len(models)} tracked open-weight models ({verified_count} independently benchmarked), "
        f"open-weight capabilities reach {frontier_ref.frontier_parity_pct:.1f}% of closed-frontier parity "
        f"({frontier_ref.epoch_top_open_model} trails {frontier_ref.epoch_top_closed_model} by {gap_eci:.1f} ECI points). "
        f"For production capital allocation, pair {native_pick} (enterprise-safe native flagship) with "
        f"{value_pick} for high-throughput workloads, while using OpenRouter APIs below self-host break-even "
        f"and enforcing CISO registry blocks against {abliterated_count} refusal-ablated variants."
    )

    actions = [
        f"Approve {native_pick} as the primary commercial native open-weight candidate for sensitive/data-resident workloads.",
        (
            f"Route workloads under ~400M tokens/month through OpenRouter APIs before committing GPU CapEx "
            f"(closed-frontier baseline ${frontier_ref.closed_frontier_blended_per_1m_usd:.2f}/1M tokens)."
        ),
        (
            f"Block {abliterated_count} abliterated/uncensored variants in developer model registries and require "
            "external guardrail proxies for any sandbox evaluation."
        ),
    ]
    if any(a.severity == "warning" and a.category == "license_risk" for a in alerts):
        actions[2] = (
            f"Enforce automated CI/CD license & safety gates covering {abliterated_count} abliterated "
            "builds plus non-commercial top-scoring releases."
        )
    return memo, actions


def _build_scan_context_json(
    frontier_ref: FrontierReference,
    models: list[ModelRecord],
    alerts: list[MarketAlert],
    delta: ReportDelta,
) -> str:
    verified = [m for m in models if m.benchmark_status == "verified_3rd_party"][:12]
    abliterated = sorted(
        (m for m in models if m.lineage.lineage_type == "abliterated"),
        key=lambda x: x.downloads_30d or 0,
        reverse=True,
    )[:3]

    payload = {
        "frontier_reference": frontier_ref.model_dump(),
        "delta": delta.model_dump(),
        "lineage_counts": {
            lt: sum(1 for m in models if m.lineage.lineage_type == lt)
            for lt in ("native", "fine-tuned", "derivative", "abliterated")
        },
        "top_verified_models": [
            {
                "id": m.id,
                "name": m.display_name,
                "org": m.organization,
                "country": m.country,
                "lineage": m.lineage.lineage_type,
                "license": m.license_name,
                "license_tier": m.license_tier,
                "score": m.composite_intelligence_score,
                "epoch_eci": m.epoch_eci,
                "lmarena_elo": m.lmarena_elo,
                "livebench": m.livebench_avg,
                "params_b": m.hardware.total_params_b,
                "active_b": m.hardware.active_params_b,
                "prod_hw": m.hardware.options[1].recommended_hardware
                if len(m.hardware.options) > 1
                else (m.hardware.options[0].recommended_hardware if m.hardware.options else None),
                "cloud_opex_mo_usd": m.hardware.min_monthly_cloud_opex_usd,
                "capex_usd": m.hardware.min_capex_usd,
                "blended_api_per_1m_usd": m.tco.blended_api_per_1m_usd,
                "breakeven_m_tokens": m.tco.breakeven_monthly_tokens_m,
            }
            for m in verified
        ],
        "abliterated_watchlist": [
            {
                "name": m.display_name,
                "org": m.organization,
                "base_model": m.lineage.base_model,
                "downloads_30d": m.downloads_30d,
                "min_vram_gb": m.hardware.min_vram_gb,
            }
            for m in abliterated
        ],
        "alerts": [a.model_dump() for a in alerts[:5]],
    }
    return json.dumps(payload, separators=(",", ":"))


async def synthesize_cfo_briefing(
    client: httpx.AsyncClient,
    *,
    frontier_ref: FrontierReference,
    models: list[ModelRecord],
    alerts: list[MarketAlert],
    delta: ReportDelta,
    best_native: ModelRecord | None,
    best_value: ModelRecord | None,
    fallback_headline: str,
    fallback_takeaways: list[str],
) -> tuple[BotLlmInfo, str, list[str]]:
    """Synthesize CFO executive headline, memo, takeaways, and actions via local Nemotron 24GB."""
    cfg = get_bot_llm_config()
    det_memo, det_actions = build_deterministic_cfo_memo(
        frontier_ref, models, alerts, best_native, best_value
    )

    probe = await probe_local_llm(client)
    if probe.status != "live_local_llm":
        return (
            probe.model_copy(
                update={
                    "cfo_memo_narrative": det_memo,
                    "recommended_actions": det_actions,
                }
            ),
            fallback_headline,
            fallback_takeaways,
        )

    context_json = _build_scan_context_json(frontier_ref, models, alerts, delta)
    system_prompt = (
        "You are an institutional AI financial analyst running locally on NVIDIA Nemotron 3.5 Bolt 74B-A9B "
        "for a Fortune 500 CFO. Use ONLY the verified numbers and facts in the JSON snapshot provided. "
        "Never invent scores, model names, prices, or hardware figures. Return STRICT JSON only with keys: "
        '"executive_headline" (string, <=28 words), '
        '"cfo_memo_narrative" (string, 2-3 concise sentences covering frontier parity, CapEx vs API trade-off, and governance), '
        '"key_takeaways" (array of 4 short bullet strings with exact numbers), '
        '"recommended_actions" (array of 3 imperative CFO action strings).'
    )

    body = {
        "model": probe.configured_model_id,
        "temperature": cfg.temperature,
        "top_p": 0.95,
        "max_tokens": 900,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Snapshot JSON:\n{context_json}"},
        ],
        "chat_template_kwargs": {"enable_thinking": cfg.thinking},
    }

    t0 = time.perf_counter()
    try:
        resp = await client.post(
            f"{cfg.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {cfg.api_key}",
                "Content-Type": "application/json",
            },
            json=body,
            timeout=cfg.timeout_seconds,
        )
        resp.raise_for_status()
        latency_ms = int((time.perf_counter() - t0) * 1000)
        raw_content = resp.json()["choices"][0]["message"]["content"]
        parsed = _extract_json_object(raw_content)
        if not parsed:
            raise ValueError("Nemotron response did not contain a valid JSON object.")

        headline = str(parsed.get("executive_headline") or "").strip() or fallback_headline
        memo = str(parsed.get("cfo_memo_narrative") or "").strip() or det_memo
        raw_takeaways = parsed.get("key_takeaways")
        takeaways = (
            [str(x).strip() for x in raw_takeaways if str(x).strip()][:5]
            if isinstance(raw_takeaways, list) and raw_takeaways
            else fallback_takeaways
        )
        raw_actions = parsed.get("recommended_actions")
        actions = (
            [str(x).strip() for x in raw_actions if str(x).strip()][:4]
            if isinstance(raw_actions, list) and raw_actions
            else det_actions
        )

        return (
            probe.model_copy(
                update={
                    "status": "live_local_llm",
                    "latency_ms": latency_ms,
                    "cfo_memo_narrative": memo,
                    "recommended_actions": actions,
                    "fallback_reason": None,
                }
            ),
            headline,
            takeaways,
        )
    except Exception as exc:
        return (
            probe.model_copy(
                update={
                    "status": "error",
                    "cfo_memo_narrative": det_memo,
                    "recommended_actions": det_actions,
                    "fallback_reason": f"Local Nemotron synthesis failed ({exc}); served deterministic CFO memo.",
                }
            ),
            fallback_headline,
            fallback_takeaways,
        )


def _select_relevant_models(report: MarketReport, question: str) -> list[ModelRecord]:
    tokens = {t for t in re.findall(r"[a-z0-9]{3,}", question.lower())}
    scored_hits: list[tuple[int, ModelRecord]] = []
    for m in report.models:
        haystack = " ".join(
            [
                m.display_name,
                m.organization,
                m.license_name,
                m.lineage.lineage_type,
                m.lineage.base_model or "",
                m.country or "",
            ]
        ).lower()
        hits = sum(1 for tok in tokens if tok in haystack)
        if hits > 0:
            scored_hits.append((hits, m))

    scored_hits.sort(
        key=lambda x: (x[0], x[1].composite_intelligence_score or -1.0),
        reverse=True,
    )
    selected: list[ModelRecord] = [m for _, m in scored_hits[:8]]
    seen = {m.id for m in selected}
    for m in report.models[:10]:
        if m.id not in seen:
            selected.append(m)
            seen.add(m.id)
    for m in report.models:
        if m.lineage.lineage_type == "abliterated" and m.id not in seen:
            selected.append(m)
            seen.add(m.id)
            if len(selected) >= 20:
                break
    return selected[:20]


async def ask_cfo_analyst(
    report: MarketReport,
    question: str,
    client: httpx.AsyncClient | None = None,
) -> BotAskResponse:
    """Answer a CFO question grounded in the report via local Nemotron 24GB or fallback."""
    cfg = get_bot_llm_config()
    relevant = _select_relevant_models(report, question)
    cited_ids = [m.id for m in relevant[:6]]

    owns_client = client is None
    http = client or httpx.AsyncClient()
    try:
        probe = await probe_local_llm(http)
        if probe.status != "live_local_llm":
            # Concise deterministic fallback citing top matching verified models
            top_matches = ", ".join(
                f"{m.display_name} ({m.lineage.lineage_type}, score {m.composite_intelligence_score or 'unverified'}, "
                f"cloud ${m.hardware.min_monthly_cloud_opex_usd:,}/mo)"
                if m.hardware.min_monthly_cloud_opex_usd
                else f"{m.display_name} ({m.lineage.lineage_type})"
                for m in relevant[:4]
            )
            fallback_ans = (
                f"[Deterministic Fallback — Local Nemotron 3.5 Bolt 74B-A9B (24GB) server at {cfg.base_url} is offline] "
                f"Based on report #{report.report_id} ({report.executive_summary.frontier_parity_pct:.1f}% closed-frontier parity): "
                f"relevant models for your query include {top_matches}. "
                f"Start scripts/start-nemotron-bolt-24gb.ps1 on a 24GB GPU for interactive Nemotron Q&A."
            )
            return BotAskResponse(
                question=question,
                answer=fallback_ans,
                model_name=NEMOTRON_MODEL_NAME,
                status=probe.status,
                cited_model_ids=cited_ids,
            )

        compact_models = [
            {
                "id": m.id,
                "name": m.display_name,
                "org": m.organization,
                "lineage": m.lineage.lineage_type,
                "risk": m.lineage.governance_risk,
                "license": m.license_name,
                "score": m.composite_intelligence_score,
                "epoch_eci": m.epoch_eci,
                "lmarena_elo": m.lmarena_elo,
                "params_b": m.hardware.total_params_b,
                "active_b": m.hardware.active_params_b,
                "min_vram_gb": m.hardware.min_vram_gb,
                "cloud_opex_mo": m.hardware.min_monthly_cloud_opex_usd,
                "capex_usd": m.hardware.min_capex_usd,
                "blended_api_1m": m.tco.blended_api_per_1m_usd,
                "breakeven_m": m.tco.breakeven_monthly_tokens_m,
            }
            for m in relevant
        ]

        system_prompt = (
            "You are the CFO AI Analyst running on NVIDIA Nemotron 3.5 Bolt 74B-A9B (24GB). "
            "Answer the CFO's question concisely (3-6 sentences or tight bullets) citing ONLY exact figures "
            "from the report context below. Highlight licensing, hardware CapEx/OpEx, or abliterated governance risks when relevant."
        )
        user_prompt = (
            f"Report #{report.report_id} | Frontier Parity: {report.executive_summary.frontier_parity_pct:.1f}% | "
            f"Closed API baseline: ${report.frontier_reference.closed_frontier_blended_per_1m_usd:.2f}/1M\n"
            f"Models:\n{json.dumps(compact_models, separators=(',', ':'))}\n\n"
            f"CFO Question: {question}"
        )

        t0 = time.perf_counter()
        resp = await http.post(
            f"{cfg.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {cfg.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": probe.configured_model_id,
                "temperature": cfg.temperature,
                "top_p": 0.95,
                "max_tokens": 700,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "chat_template_kwargs": {"enable_thinking": cfg.thinking},
            },
            timeout=cfg.timeout_seconds,
        )
        resp.raise_for_status()
        latency_ms = int((time.perf_counter() - t0) * 1000)
        answer = _strip_think_blocks(resp.json()["choices"][0]["message"]["content"])
        return BotAskResponse(
            question=question,
            answer=answer,
            model_name=NEMOTRON_MODEL_NAME,
            status="live_local_llm",
            latency_ms=latency_ms,
            cited_model_ids=cited_ids,
        )
    except Exception as exc:
        return BotAskResponse(
            question=question,
            answer=f"Error querying Nemotron 3.5 Bolt 74B-A9B at {cfg.base_url}: {exc}",
            model_name=NEMOTRON_MODEL_NAME,
            status="error",
            cited_model_ids=cited_ids,
        )
    finally:
        if owns_client:
            await http.aclose()
