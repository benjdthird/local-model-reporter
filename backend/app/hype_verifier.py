"""Verification Subagent that separates genuine market-moving model drops from social hype."""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timezone

import httpx

from app.collectors.huggingface import HF_API_MODELS, HuggingFaceModelRaw, parse_hf_payload
from app.collectors.utils import normalize_family_key, normalize_model_key
from app.collectors.x_radar import RawXSignal
from app.hardware import parse_params_from_text
from app.lineage import classify_license, classify_lineage
from app.llm_analyst import get_bot_llm_config, probe_local_llm, _extract_json_object
from app.schemas import ModelRecord, VerificationCheck, VerdictType, VerifiedXSignal

_HF_URL_RE = re.compile(r"huggingface\.co/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", re.IGNORECASE)
_HYPE_PHRASES_RE = re.compile(
    r"(?:\b(?:agi|god[- ]?mode|10x|100x|destroy(?:s|ed)?|obliterat\w*|beats?\s+gpt|beats?\s+claude|"
    r"beats?\s+gemini|coming\s+soon|waitlist|dm\s+for\s+access|secret\s+weights|teaser|insane|mind[- ]?blowing|"
    r"revolutionary|game[- ]?changer|leaked)\b)",
    re.IGNORECASE,
)
_KNOWN_MODEL_TOKENS_RE = re.compile(
    r"\b((?:DeepSeek|Qwen|Nemotron|Llama|Mistral|Gemma|GLM|Kimi|MiMo|Ergo|Inkling|Hermes|Dolphin|Phi|Nanbeige)"
    r"(?:[-_ .][A-Za-z0-9.]+){0,4})\b",
    re.IGNORECASE,
)

_TIER1_LABS: frozenset[str] = frozenset(
    {
        "deepseek",
        "deepseek-ai",
        "qwen",
        "alibaba",
        "nvidia",
        "meta",
        "meta-llama",
        "mistral",
        "mistralai",
        "google",
        "google deepmind",
        "amazon",
        "amazon-fmr",
        "xiaomi",
        "xiaomimimo",
        "moonshot",
        "moonshotai",
        "zai",
        "zai-org",
        "zhipu",
        "allenai",
        "ai2",
        "thinkingmachines",
        "microsoft",
        "cohere",
        "nanbeige",
        "stepfun",
        "minimax",
    }
)


def _extract_model_candidate(sig: RawXSignal) -> tuple[str | None, str]:
    hf_match = _HF_URL_RE.search(sig.post_text)
    hf_id = sig.hf_id_hint or (hf_match.group(1).rstrip(".,)") if hf_match else None)
    if sig.model_hint:
        return hf_id, sig.model_hint
    if hf_id:
        return hf_id, hf_id.split("/", 1)[-1]

    m = _KNOWN_MODEL_TOKENS_RE.search(sig.post_text)
    if m:
        return None, m.group(1).strip(" .,:;-")

    # Fallback: clean title snippet
    words = [w for w in sig.post_text.split() if not w.startswith("http")]
    return None, " ".join(words[:5])[:60] or "Unidentified Model Claim"


def _match_catalog_model(
    hf_id: str | None,
    candidate_name: str,
    post_text: str,
    catalog_models: list[ModelRecord],
) -> ModelRecord | None:
    if hf_id:
        low_hf = hf_id.lower()
        for m in catalog_models:
            if (m.huggingface_id or "").lower() == low_hf:
                return m

    cand_key = normalize_model_key(candidate_name)
    cand_fam = normalize_family_key(candidate_name)
    best: ModelRecord | None = None
    best_score = -1.0

    for m in catalog_models:
        m_key = normalize_model_key(m.display_name)
        m_fam = normalize_family_key(m.display_name)
        if cand_key and (cand_key == m_key or cand_fam == m_fam):
            score = m.composite_intelligence_score or 0.0
            if score > best_score:
                best = m
                best_score = score
    if best:
        return best

    # Fallback: scan known catalog display names (>= 5 chars) or org+model token pairs inside post_text
    low_post = post_text.lower()
    for m in catalog_models:
        if len(m.display_name) >= 5 and m.display_name.lower() in low_post:
            return m
        name_parts = [p for p in re.findall(r"[a-z0-9.]{3,}", m.display_name.lower())]
        if len(name_parts) >= 2 and all(re.search(rf"\b{re.escape(p)}\b", low_post) for p in name_parts):
            return m
    return None


async def _lookup_hf_repo(
    client: httpx.AsyncClient,
    hf_id: str | None,
    candidate_name: str,
) -> HuggingFaceModelRaw | None:
    try:
        if hf_id:
            resp = await client.get(f"{HF_API_MODELS}/{hf_id}", timeout=8.0)
            if resp.status_code == 200:
                return parse_hf_payload(resp.json(), stream_name="x_verify")
        if candidate_name and len(candidate_name) >= 4:
            resp = await client.get(
                HF_API_MODELS,
                params={
                    "search": candidate_name,
                    "sort": "downloads",
                    "direction": "-1",
                    "limit": "3",
                    "full": "true",
                },
                timeout=8.0,
            )
            if resp.status_code == 200:
                items = resp.json()
                cand_key = normalize_family_key(candidate_name)
                for item in items:
                    parsed = parse_hf_payload(item, stream_name="x_verify")
                    if not parsed:
                        continue
                    # Require meaningful overlap so hype names don't falsely match unrelated repos
                    repo_key = normalize_family_key(parsed.model_id)
                    if cand_key and len(cand_key) >= 4 and (cand_key in repo_key or repo_key in cand_key):
                        return parsed
    except Exception:
        return None
    return None


def _is_tier1_lab(*names: str | None) -> bool:
    for n in names:
        if not n:
            continue
        low = n.lower().strip().lstrip("@")
        if low in _TIER1_LABS or any(lab in low for lab in _TIER1_LABS):
            return True
    return False


async def _refine_with_nemotron(
    client: httpx.AsyncClient,
    verdict: VerdictType,
    impact: int,
    hype_risk: int,
    checks: list[VerificationCheck],
    red_flags: list[str],
    signal: RawXSignal,
    model_name: str,
) -> tuple[str, str, str] | None:
    """Ask local Nemotron 24GB subagent to write a concise skeptic rationale when live."""
    probe = await probe_local_llm(client)
    if probe.status != "live_local_llm":
        return None

    cfg = get_bot_llm_config()
    evidence_payload = {
        "model_claim": model_name,
        "author": signal.author_handle,
        "post_text": signal.post_text[:320],
        "computed_verdict": verdict,
        "market_impact_score": impact,
        "hype_risk_score": hype_risk,
        "checks": [
            {"label": c.label, "passed": c.passed, "evidence": c.evidence}
            for c in checks
        ],
        "red_flags": red_flags,
    }
    try:
        resp = await client.post(
            f"{cfg.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {cfg.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": probe.configured_model_id,
                "temperature": 0.3,
                "max_tokens": 280,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are a skeptical AI Investment & Governance Verification Subagent for a Fortune 500 CFO. "
                            "Given verified evidence JSON, return STRICT JSON with keys "
                            '"subagent_rationale" (1-2 sentences citing only observed evidence) and '
                            '"cfo_action" (1 short imperative sentence).'
                        ),
                    },
                    {"role": "user", "content": json.dumps(evidence_payload, separators=(",", ":"))},
                ],
                "chat_template_kwargs": {"enable_thinking": False},
            },
            timeout=25.0,
        )
        resp.raise_for_status()
        parsed = _extract_json_object(resp.json()["choices"][0]["message"]["content"])
        if parsed and parsed.get("subagent_rationale") and parsed.get("cfo_action"):
            return (
                str(parsed["subagent_rationale"]).strip(),
                str(parsed["cfo_action"]).strip(),
                "Nemotron 3.5 Bolt 74B-A9B Verification Subagent",
            )
    except Exception:
        return None
    return None


async def verify_single_signal(
    client: httpx.AsyncClient,
    signal: RawXSignal,
    catalog_models: list[ModelRecord],
) -> VerifiedXSignal:
    """Run the 5-step evidence verification subagent on one social/X.com signal."""
    now_iso = datetime.now(timezone.utc).isoformat()
    hf_hint, candidate_name = _extract_model_candidate(signal)
    matched_cat = _match_catalog_model(hf_hint, candidate_name, signal.post_text, catalog_models)
    effective_hf_id = hf_hint or (matched_cat.huggingface_id if matched_cat else None)
    hf_repo = await _lookup_hf_repo(client, effective_hf_id, candidate_name)

    if hf_repo and not effective_hf_id:
        effective_hf_id = hf_repo.model_id

    display_model = matched_cat.display_name if matched_cat else candidate_name
    red_flags: list[str] = []
    checks: list[VerificationCheck] = []

    # 1. Weights Verified (25 pts)
    if hf_repo is not None:
        w_passed = True
        w_score = 25
        w_ev = f"Public repo {hf_repo.model_id} live ({hf_repo.downloads:,} downloads, {hf_repo.likes:,} likes)."
    elif matched_cat is not None and (matched_cat.huggingface_id or matched_cat.openrouter_id):
        w_passed = True
        w_score = 22
        w_ev = f"Verified in catalog via {matched_cat.huggingface_id or matched_cat.openrouter_id}."
    else:
        w_passed = False
        w_score = 0
        w_ev = "No downloadable weights found on Hugging Face or OpenRouter."
        red_flags.append("No downloadable open weights found (possible teaser, gated demo, or vaporware).")
    checks.append(
        VerificationCheck(
            key="weights_verified",
            label="Public Weights Verified",
            passed=w_passed,
            score=w_score,
            max_score=25,
            evidence=w_ev,
        )
    )

    # 2. Independent 3rd-Party Benchmarks (25 pts)
    if matched_cat and matched_cat.benchmark_status == "verified_3rd_party" and matched_cat.composite_intelligence_score is not None:
        b_passed = True
        b_score = 25 if matched_cat.composite_intelligence_score >= 72.0 else 18
        cites = ", ".join(f"{b.source_name}: {b.score}" for b in matched_cat.benchmarks[:2])
        b_ev = f"Composite {matched_cat.composite_intelligence_score}/100 ({cites})."
    elif matched_cat and matched_cat.benchmark_status == "base_inherited_unverified":
        b_passed = False
        b_score = 6
        b_ev = f"Only inherited base-model reference ({matched_cat.lineage.base_model}); variant unbenchmarked."
        red_flags.append("Claims rely on base-model heritage without independent re-benchmarking of this variant.")
    else:
        b_passed = False
        b_score = 0
        b_ev = "No Epoch AI, LMArena, or LiveBench evaluation recorded yet."
        red_flags.append("Zero independent 3rd-party benchmarks (Epoch AI / LMArena / LiveBench) verified.")
    checks.append(
        VerificationCheck(
            key="third_party_benchmarks",
            label="3rd-Party Benchmarks",
            passed=b_passed,
            score=b_score,
            max_score=25,
            evidence=b_ev,
        )
    )

    # 3. Lineage & Governance Integrity (20 pts)
    if matched_cat:
        lin_type = matched_cat.lineage.lineage_type
        gov_risk = matched_cat.lineage.governance_risk
    else:
        lin = classify_lineage(
            model_id=effective_hf_id or display_model,
            display_name=display_model,
            organization=hf_repo.author if hf_repo else signal.author_handle,
            tags=hf_repo.tags if hf_repo else [],
            base_model=hf_repo.base_model if hf_repo else None,
            base_model_relation=hf_repo.base_model_relation if hf_repo else None,
            description=signal.post_text,
        )
        lin_type = lin.lineage_type
        gov_risk = lin.governance_risk

    if lin_type == "native":
        l_passed, l_score = True, 20
        l_ev = f"First-party native model release ({gov_risk} governance risk)."
    elif lin_type == "fine-tuned":
        l_passed, l_score = True, 12
        l_ev = f"Fine-tuned adaptation ({gov_risk} governance risk); verify training data provenance."
    elif lin_type == "derivative":
        l_passed, l_score = False, 6
        l_ev = "Derivative / quantized / merged repackage rather than a new frontier foundation model."
        red_flags.append("Community repackage, merge, or quantization — incremental wrapper rather than new base model.")
    else:
        l_passed, l_score = False, 0
        l_ev = "Abliterated (refusal-removed) weights — Critical governance & brand-safety exposure."
        red_flags.append("CRITICAL: Refusal-ablated ('abliterated') weights flagged for CISO block.")
    checks.append(
        VerificationCheck(
            key="lineage_integrity",
            label="Lineage & Governance",
            passed=l_passed,
            score=l_score,
            max_score=20,
            evidence=l_ev,
        )
    )

    # 4. Enterprise & Hardware Viability (15 pts)
    if matched_cat:
        lic_name, lic_tier, comm_ok = (
            matched_cat.license_name,
            matched_cat.license_tier,
            matched_cat.commercial_use_allowed,
        )
        has_hw = matched_cat.hardware.min_vram_gb is not None
    else:
        raw_lic = hf_repo.license_name if hf_repo else None
        lic_name, lic_tier, comm_ok = classify_license(raw_lic)
        p_tot, _ = parse_params_from_text(display_model, signal.post_text)
        has_hw = p_tot is not None or bool(hf_repo and hf_repo.total_params)

    e_score = 0
    if lic_tier == "permissive":
        e_score += 9
    elif lic_tier == "custom_open" and comm_ok:
        e_score += 6
    elif lic_tier == "non_commercial":
        red_flags.append(f"Non-commercial license ({lic_name}) blocks enterprise production use.")
    if has_hw:
        e_score += 6
    e_passed = e_score >= 10
    e_ev = f"License: {lic_name} ({lic_tier}); hardware footprint {'sized' if has_hw else 'unconfirmed'}."
    checks.append(
        VerificationCheck(
            key="enterprise_viability",
            label="License & Hardware",
            passed=e_passed,
            score=e_score,
            max_score=15,
            evidence=e_ev,
        )
    )

    # 5. Lab Credibility & Organic Adoption (15 pts)
    org_name = matched_cat.organization if matched_cat else (hf_repo.author if hf_repo else signal.author_handle)
    is_t1 = _is_tier1_lab(org_name, signal.author_handle, effective_hf_id)
    dl = (matched_cat.downloads_30d if matched_cat else None) or (hf_repo.downloads if hf_repo else 0) or 0
    c_score = (10 if is_t1 else 3) + (5 if dl >= 25_000 else (2 if dl >= 1_000 else 0))
    c_passed = is_t1 or dl >= 25_000
    c_ev = (
        f"Originator '{org_name}' {'verified Tier-1 AI lab' if is_t1 else 'unverified/community account'}; "
        f"{dl:,} observed HF downloads."
    )
    if not is_t1 and dl < 1_000:
        red_flags.append("Unverified originator with minimal organic weight downloads.")
    checks.append(
        VerificationCheck(
            key="lab_credibility",
            label="Lab & Adoption Proof",
            passed=c_passed,
            score=c_score,
            max_score=15,
            evidence=c_ev,
        )
    )

    # Compute aggregate scores & hype-language risk
    hype_hits = _HYPE_PHRASES_RE.findall(signal.post_text)
    if hype_hits:
        red_flags.append(f"Sensationalized / teaser language detected ({', '.join(sorted(set(h.lower() for h in hype_hits))[:3])}).")

    market_impact = sum(c.score for c in checks)
    hype_risk = 12
    if not w_passed:
        hype_risk += 35
    if not b_passed:
        hype_risk += 24
    if lin_type == "abliterated":
        hype_risk += 32
    elif lin_type == "derivative":
        hype_risk += 16
    if hype_hits:
        hype_risk += min(24, 10 * len(set(h.lower() for h in hype_hits)))
    if not is_t1:
        hype_risk += 10
    hype_risk = max(5, min(100, hype_risk))

    if lin_type == "abliterated":
        verdict: VerdictType = "likely_hype"
    elif market_impact >= 68 and w_passed:
        verdict = "market_moving"
    elif market_impact >= 45 and w_passed:
        verdict = "credible_watchlist"
    elif market_impact >= 25 and hype_risk < 70:
        verdict = "unverified_early"
    else:
        verdict = "likely_hype"

    confidence = (
        "high"
        if (w_passed and b_passed) or (not w_passed and hype_risk >= 75) or lin_type == "abliterated"
        else ("medium" if w_passed or is_t1 else "low")
    )

    # Deterministic rationale + optional local Nemotron 24GB refinement
    if verdict == "market_moving":
        rationale = (
            f"Verified market-moving release: {display_model} has live downloadable weights and independent "
            f"3rd-party benchmark proof ({checks[1].evidence}) under {lic_name}."
        )
        cfo_action = "Evaluate in sandbox and add to quarterly enterprise procurement shortlist."
    elif verdict == "credible_watchlist":
        rationale = (
            f"Credible launch with verified public weights ({checks[0].evidence}), though awaiting full "
            f"Epoch AI / LMArena / LiveBench saturation ({checks[2].evidence})."
        )
        cfo_action = "Track on Tier-2 benchmark refresh before allocating dedicated GPU CapEx."
    elif verdict == "unverified_early":
        rationale = (
            f"Early signal for {display_model}: partial provenance present, but lacks independent 3rd-party "
            f"benchmarks or enterprise license clarity."
        )
        cfo_action = "Hold capital commitment; wait for Epoch AI / LMArena verification."
    else:
        flag_summary = red_flags[0] if red_flags else "Insufficient weight and benchmark verification."
        rationale = (
            f"Flagged as likely social hype / high-risk wrapper ({hype_risk}/100 hype risk): {flag_summary}"
        )
        cfo_action = (
            "Block from production & engineering pipelines; do not allocate budget based on social claims."
        )

    verified_by = "Deterministic Evidence Verification Subagent"
    refined = await _refine_with_nemotron(
        client, verdict, market_impact, hype_risk, checks, red_flags, signal, display_model
    )
    if refined:
        rationale, cfo_action, verified_by = refined

    return VerifiedXSignal(
        signal_id=signal.signal_id,
        channel=signal.channel,
        author_handle=signal.author_handle,
        source_label=signal.source_label,
        post_url=signal.post_url,
        posted_at=signal.posted_at,
        post_text=signal.post_text[:360],
        engagement=signal.engagement,
        extracted_model_name=display_model,
        matched_hf_id=effective_hf_id,
        matched_catalog_model_id=matched_cat.id if matched_cat else None,
        verdict=verdict,
        market_impact_score=market_impact,
        hype_risk_score=hype_risk,
        confidence=confidence,
        checks=checks,
        red_flags=red_flags,
        subagent_rationale=rationale,
        cfo_action=cfo_action,
        verified_by=verified_by,
        verified_at=now_iso,
    )


async def verify_signals_batch(
    client: httpx.AsyncClient,
    signals: list[RawXSignal],
    catalog_models: list[ModelRecord],
) -> list[VerifiedXSignal]:
    """Run bounded parallel subagent verification across collected social/X.com signals."""
    if not signals:
        return []
    sem = asyncio.Semaphore(5)

    async def _run(sig: RawXSignal) -> VerifiedXSignal:
        async with sem:
            return await verify_single_signal(client, sig, catalog_models)

    results = await asyncio.gather(*(_run(s) for s in signals))
    verdict_order = {
        "market_moving": 0,
        "credible_watchlist": 1,
        "unverified_early": 2,
        "likely_hype": 3,
    }
    return sorted(
        results,
        key=lambda r: (verdict_order.get(r.verdict, 4), -r.market_impact_score),
    )
