"""Lineage classification (native, abliterated, fine-tuned, derivative) and governance scoring."""

from __future__ import annotations

import re

from app.schemas import GovernanceRisk, LicenseTier, LineageInfo, LineageType

_ABLITERATED_RE = re.compile(
    r"(?:abliterat[a-z]*|alliterat[a-z]*|heretic|uncensored|lorablat[a-z]*|"
    r"obliterat[a-z]*|refusal[-_ ]?removed|orthogonal[a-z]*|de[-_]?aligned)",
    re.IGNORECASE,
)

_DISTILL_MERGE_RE = re.compile(
    r"(?:distill|mergekit|frankenmerge|[-_ ]ties[-_ ]|[-_ ]slerp[-_ ]|[-_ ]dare[-_ ]|"
    r"[-_ ]merge(?:d)?\b)",
    re.IGNORECASE,
)

_QUANT_SUFFIX_RE = re.compile(
    r"(?:[-_.](?:gguf|awq|gptq|exl2|exl3|mlx|bnb|qat|int4|int8|q4_k_m|q4_k|q8_0))\b",
    re.IGNORECASE,
)

_FINETUNE_RE = re.compile(
    r"(?:\bsft\b|\bdpo\b|\brlhf\b|\bgrpo\b|\borpo\b|\blora\b|\bqlora\b|"
    r"fine[-_ ]?tun(?:e|ed|ing)|hermes|dolphin|tulu|ultramedical|openorca|airoboros|"
    r"nous[-_ ]?capybara|wizardlm|vicuna|nemotron|intellect[-_ ]?\d)",
    re.IGNORECASE,
)

_SPECIALIZED_POSTTRAIN_RE = re.compile(
    r"(?:coder|code|math|med|medical|finance|legal|sql)",
    re.IGNORECASE,
)

_KNOWN_REPACKAGERS: frozenset[str] = frozenset(
    {
        "bartowski",
        "unsloth",
        "mradermacher",
        "mlx-community",
        "lmstudio-community",
        "thebloke",
        "0bserverx",
        "quanttrio",
        "maziyarpanahi",
        "cpatonn",
        "davidau",
        "hugging-quants",
        "neuralmagic",
        "huihui-ai",
        "failspy",
        "mlabonne",
    }
)

_ORG_FAMILY_MAP: tuple[tuple[str, str], ...] = (
    ("qwen", "alibaba"),
    ("alibaba", "alibaba"),
    ("llama", "meta"),
    ("meta", "meta"),
    ("muse spark", "meta"),
    ("deepseek", "deepseek"),
    ("glm", "zai"),
    ("zhipu", "zai"),
    ("z.ai", "zai"),
    ("kimi", "moonshot"),
    ("moonshot", "moonshot"),
    ("mistral", "mistral"),
    ("mixtral", "mistral"),
    ("devstral", "mistral"),
    ("gemma", "google"),
    ("google", "google"),
    ("phi-", "microsoft"),
    ("microsoft", "microsoft"),
    ("mimo", "xiaomi"),
    ("xiaomi", "xiaomi"),
    ("nemotron", "nvidia"),
    ("nvidia", "nvidia"),
    ("olmo", "ai2"),
    ("allen", "ai2"),
    ("gpt-oss", "openai"),
    ("openai", "openai"),
    ("command", "cohere"),
    ("cohere", "cohere"),
    ("exaone", "lg"),
    ("minimax", "minimax"),
    ("step-", "stepfun"),
    ("inkling", "thinkingmachines"),
    ("thinking machines", "thinkingmachines"),
    ("thinkingmachines", "thinkingmachines"),
    ("ling-", "ant"),
    ("ling_", "ant"),
    ("ring-", "ant"),
    ("ring_", "ant"),
    ("ant-group", "ant"),
    ("ant group", "ant"),
    ("ernie", "baidu"),
    ("hunyuan", "tencent"),
    ("tencent", "tencent"),
    ("seed", "bytedance"),
    ("bytedance", "bytedance"),
    ("trinity", "arcee"),
    ("arcee", "arcee"),
    ("nanbeige", "nanbeige"),
    ("amazon", "amazon"),
    ("ergo", "amazon"),
)


def _canonical_org(text: str | None) -> str:
    if not text:
        return ""
    low = text.strip().lower()
    for token, family in _ORG_FAMILY_MAP:
        if token in low:
            return family
    return re.sub(r"[^a-z0-9]", "", low.split("/")[0])


def classify_license(
    license_name: str | None,
    epoch_accessibility: str | None = None,
) -> tuple[str, LicenseTier, bool | None]:
    """Normalize license labels and determine commercial-use eligibility."""
    raw = (license_name or "").strip()
    acc = (epoch_accessibility or "").strip().lower()
    low = raw.lower()

    if "non-commercial" in acc or "noncommercial" in low or "cc-by-nc" in low:
        label = raw or "Non-Commercial Open Weights"
        return label, "non_commercial", False

    if any(
        tok in low
        for tok in ("mit", "apache", "bsd", "isc", "mpl", "cc-by-4.0", "unlicense")
    ) and "modified" not in low:
        return raw or "Permissive Open License", "permissive", True

    if any(
        tok in low
        for tok in (
            "llama",
            "gemma",
            "qwen",
            "kimi",
            "openmdw",
            "modified mit",
            "rail",
            "custom",
            "restricted",
            "mistral",
            "nvidia",
        )
    ) or "restricted use" in acc:
        return raw or "Custom Open License", "custom_open", True

    if "unrestricted" in acc:
        return raw or "Permissive Open Weights", "permissive", True

    if not raw or low in ("unknown", "none", "other"):
        return "Unspecified / Review Card", "unknown", None

    return raw, "custom_open", True


def classify_lineage(
    *,
    model_id: str,
    display_name: str,
    organization: str,
    tags: list[str] | None = None,
    base_model: str | None = None,
    base_model_relation: str | None = None,
    epoch_finetune_compute: float | None = None,
    license_tier: LicenseTier = "unknown",
    description: str | None = None,
) -> LineageInfo:
    """Classify a model into native, abliterated, fine-tuned, or derivative with CFO risk notes."""
    tag_list = [str(t).lower().strip() for t in (tags or []) if t]
    tag_set = set(tag_list)
    combined_meta = " ".join(
        p for p in [model_id, display_name, " ".join(tag_list), description or ""] if p
    )
    author_slug = (model_id.split("/")[0] if "/" in model_id else organization).lower().strip()
    relation = (base_model_relation or "").lower().strip()
    clean_base = base_model.strip() if base_model and base_model.strip() else None

    reasons: list[str] = []
    secondary_tags: list[str] = []

    is_quant_format = bool(
        _QUANT_SUFFIX_RE.search(model_id)
        or _QUANT_SUFFIX_RE.search(display_name)
        or author_slug in _KNOWN_REPACKAGERS
        or bool(tag_set & {"gguf", "awq", "gptq", "exl2", "exl3", "mlx", "imatrix"})
    )
    is_merge = bool(relation == "merge" or "merge" in tag_set or "mergekit" in tag_set)
    is_distill = "distill" in combined_meta.lower()
    is_abliterated = bool(
        _ABLITERATED_RE.search(model_id)
        or _ABLITERATED_RE.search(display_name)
        or any(_ABLITERATED_RE.search(t) for t in tag_list)
    )

    # Check cross-organization derivation when base_model is known.
    same_org = False
    if clean_base:
        model_org_fam = _canonical_org(organization) or _canonical_org(model_id)
        base_org_fam = _canonical_org(clean_base)
        same_org = bool(model_org_fam and base_org_fam and model_org_fam == base_org_fam)

    is_base_checkpoint = bool(
        clean_base
        and same_org
        and re.search(r"[-_/](?:base|pt|bf16|fp16|foundation)$", clean_base, re.IGNORECASE)
    )
    is_explicit_finetune = bool(
        (relation in ("finetune", "adapter") and not is_base_checkpoint)
        or (epoch_finetune_compute is not None and epoch_finetune_compute > 0 and not same_org)
        or _FINETUNE_RE.search(model_id)
        or _FINETUNE_RE.search(display_name)
        or bool(tag_set & {"sft", "dpo", "rlhf", "grpo", "orpo", "lora", "qlora", "finetune"})
    )

    if is_quant_format or (relation == "quantized" and not same_org):
        if "gguf" in tag_set or ".gguf" in model_id.lower() or "gguf" in model_id.lower():
            secondary_tags.append("quantized-gguf")
        else:
            secondary_tags.append("quantized")
    if is_merge:
        secondary_tags.append("merged")
    if is_distill:
        secondary_tags.append("distilled")

    # 1. Highest precedence: Abliterated (refusal-ablated / uncensored)
    if is_abliterated:
        reasons.append(
            "Detected refusal-ablation / uncensored markers (abliterated, heretic, or refusal-removed)."
        )
        if clean_base:
            reasons.append(f"Derived from base weights: {clean_base}.")
        if is_quant_format:
            secondary_tags.append("derivative")
        return LineageInfo(
            lineage_type="abliterated",
            secondary_tags=sorted(set(secondary_tags)),
            base_model=clean_base,
            classification_reasons=reasons,
            governance_risk="critical",
            cfo_governance_note=(
                "CRITICAL GOVERNANCE RISK: Refusal safety directions have been mathematically removed "
                "(abliterated — frequently mistyped/dictated as 'alliterated'). Do not deploy in "
                "customer-facing or regulated workflows without an independent external guardrail proxy "
                "and CISO sign-off."
            ),
        )

    # 2. Derivative: merges, distillations, community quantizations (GGUF/AWQ/GPTQ/MLX/QAT)
    is_community_repack = bool(
        author_slug in _KNOWN_REPACKAGERS
        or (relation == "quantized" and not same_org)
        or relation == "merge"
        or _DISTILL_MERGE_RE.search(model_id)
        or _DISTILL_MERGE_RE.search(display_name)
        or _QUANT_SUFFIX_RE.search(model_id)
        or _QUANT_SUFFIX_RE.search(display_name)
        or ("gguf" in tag_set and clean_base is not None)
    )
    if is_community_repack:
        if is_distill:
            reasons.append("Knowledge-distilled student architecture transferred from a larger teacher model.")
        if is_merge:
            reasons.append("Model weights merged from multiple checkpoints (e.g. MergeKit / TIES / SLERP).")
        if is_quant_format:
            reasons.append(
                f"Quantized / repackaged weights distribution ({author_slug if author_slug in _KNOWN_REPACKAGERS else 'format conversion'})."
            )
        if clean_base:
            reasons.append(f"Parent checkpoint: {clean_base}.")

        gov_risk: GovernanceRisk = (
            "moderate" if (is_distill or same_org) and author_slug not in _KNOWN_REPACKAGERS else "elevated"
        )
        note = (
            "ELEVATED SUPPLY-CHAIN RISK: Third-party derivative/quantization. Verify SHA-256 weight provenance, "
            "license inheritance from base model, and quantization accuracy degradation before production rollout."
            if gov_risk == "elevated"
            else "Official lab distillation or QAT derivative; lower compliance risk but requires task-specific accuracy QA."
        )
        return LineageInfo(
            lineage_type="derivative",
            secondary_tags=sorted(set(secondary_tags)),
            base_model=clean_base,
            classification_reasons=reasons,
            governance_risk=gov_risk,
            cfo_governance_note=note,
        )

    # 3. Fine-tuned: SFT/DPO/RLHF post-training, cross-org adaptation, or specialized domain branch
    is_cross_org_posttrain = bool(clean_base and not same_org)
    is_same_org_specialized = bool(
        clean_base and same_org and _SPECIALIZED_POSTTRAIN_RE.search(display_name)
    )
    if is_explicit_finetune or is_cross_org_posttrain or is_same_org_specialized:
        if is_cross_org_posttrain:
            reasons.append(f"Cross-organization fine-tune built atop {clean_base}.")
        if is_same_org_specialized:
            reasons.append(f"Domain-specialized post-training derived from {clean_base}.")
        if is_explicit_finetune:
            reasons.append("Explicit post-training markers (SFT, DPO, RLHF, LoRA, or finetune lineage metadata).")

        return LineageInfo(
            lineage_type="fine-tuned",
            secondary_tags=sorted(set(secondary_tags)),
            base_model=clean_base,
            classification_reasons=reasons,
            governance_risk="moderate" if license_tier != "non_commercial" else "elevated",
            cfo_governance_note=(
                "MODERATE GOVERNANCE RISK: Post-trained on third-party or domain datasets. Confirm base-model "
                "license compliance, data-provenance indemnification, and independent safety re-benchmarking."
            ),
        )

    # 4. Native: Primary foundation / flagship release from the originating lab
    lineage_type: LineageType = "native"
    reasons.append(f"Official first-party open-weight release from {organization}.")
    if clean_base and same_org:
        reasons.append(f"Iterative flagship lineage update within {organization} ({clean_base} family).")

    if license_tier == "permissive":
        gov_risk = "low"
        note = "LOW GOVERNANCE RISK: First-party foundation weights under permissive commercial open-source license."
    elif license_tier == "non_commercial":
        gov_risk = "elevated"
        note = "ELEVATED LICENSE RISK: First-party weights carry a non-commercial restriction; requires legal clearance."
    else:
        gov_risk = "moderate"
        note = "MODERATE LICENSE REVIEW: First-party weights with custom open license terms; review acceptable-use clauses."

    return LineageInfo(
        lineage_type=lineage_type,
        secondary_tags=sorted(set(secondary_tags)),
        base_model=clean_base,
        classification_reasons=reasons,
        governance_risk=gov_risk,
        cfo_governance_note=note,
    )
