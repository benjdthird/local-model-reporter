# Open-Weight AI Market Intelligence Report (CFO Executive Brief)

**Report ID:** `20261215-062034` | **Generated:** 2026-12-15T06:20:34.658635+00:00 | **Scope:** December 2026 Market Snapshot
**Audience:** Chief Financial Officer & AI Capital Allocation Committee
**Bot Analyst Engine:** NVIDIA Nemotron 3.5 Bolt 74B-A9B (24GB IQ2) (`offline_fallback` @ `http://127.0.0.1:8080/v1`)

> **Headline:** Open-weight AI reaches 88.5% closed-frontier parity across 124 3rd-party benchmarked models; 14 abliterated variants flagged for CISO governance.

## 1. Executive Scorecard & Frontier Parity

| Metric | Current Value | CFO Benchmark Reference |
| --- | --- | --- |
| **Open-Weight Frontier Parity** | **88.5%** | vs. Claude Fable 5.2 (Epoch ECI 172.3) & Gemini 4 Carbon (High) (LMArena Elo 1539) |
| **Top Open-Weight Model (Epoch ECI)** | Kimi K3.1 Pro | ECI **160.93** |
| **Top Open-Weight Model (LMArena)** | MiMo-V2.6-Pro | Elo **1492.9** |
| **Models Tracked / 3rd-Party Benchmarked** | 172 / 124 | Native: 114, Fine-Tuned: 18, Derivative: 26, Abliterated: 14 |
| **Closed Frontier Blended API Reference** | $4.50 / 1M tokens | 75% input / 25% output blend |
| **Critical Governance Alerts (Abliterated)** | 14 | Refusal-ablated models flagged for CISO isolation |

### Key Strategic Takeaways
- Frontier Parity at 88.5%: Top open-weight release (Kimi K3.1 Pro, ECI 160.9) trails closed frontier (Claude Fable 5.2, ECI 172.3) by 11.4 index points.
- Recommended Enterprise Native Pick: MiMo-V2.6-Pro (xiaomi) scores 89.5/100 under MIT; production FP8 sizing: 1x HGX B200 Node (8x 180GB = 1,440GB) (est. $24,480/mo cloud OpEx).
- Build-vs-Buy Break-Even: At $4.50/1M closed-frontier API spend, self-hosting a single-node/single-GPU open model pays back above ~400M–800M tokens/month; low-volume workloads remain cheaper via managed OpenRouter APIs.
- Governance Alert: 14 abliterated (refusal-removed; often typed 'alliterated') models detected on Hugging Face Hub. Recommend automated registry blocking in CI/CD and external guardrail proxies.

### CFO Analyst Memo (NVIDIA Nemotron 3.5 Bolt 74B-A9B (24GB IQ2) — `offline_fallback`)

Across 172 tracked open-weight models (124 independently benchmarked), open-weight capabilities reach 88.5% of closed-frontier parity (Kimi K3.1 Pro trails Claude Fable 5.2 by 11.4 ECI points). For production capital allocation, pair MiMo-V2.6-Pro (enterprise-safe native flagship) with GLM-5.3-Flash for high-throughput workloads, while using OpenRouter APIs below self-host break-even and enforcing CISO registry blocks against 14 refusal-ablated variants.

- **Action:** Approve MiMo-V2.6-Pro as the primary commercial native open-weight candidate for sensitive/data-resident workloads.
- **Action:** Route workloads under ~400M tokens/month through OpenRouter APIs before committing GPU CapEx (closed-frontier baseline $4.50/1M tokens).
- **Action:** Enforce automated CI/CD license & safety gates covering 14 abliterated builds plus non-commercial top-scoring releases.

### Top Executive Picks
- **Best Enterprise-Safe Native Pick:** **MiMo-V2.6-Pro** (xiaomi) — Composite Score `89.5`, Hardware: `1x HGX B200 Node (8x 180GB = 1,440GB)`, Est. Cloud OpEx: `$24,480/mo`, License: `MIT`
- **Best Value / Price-Performance Pick:** **GLM-5.3-Flash** (Z.ai (Zhipu AI)) — Composite Score `82.8`, Hardware: `4x NVIDIA H200 141GB (564GB)`, Est. Cloud OpEx: `$9,216/mo`, License: `MIT`
- **Lowest-Cost Capable Workstation/Single-GPU Pick:** **Qwen 3.8 27B** (Alibaba) — Composite Score `78.5`, Hardware: `1x NVIDIA RTX 5090 (32GB)`, Est. Cloud OpEx: `$396/mo`, License: `Apache 2.0`

## 2. Governance & Market Alerts

- **[INFO] Open-Weight Frontier at 88.5% Parity:** Kimi K3.1 Pro (Epoch ECI 160.9) and MiMo-V2.6-Pro (LMArena Elo 1493) closely rival closed-API leaders while allowing full data residency.
- **[CRITICAL] Abliterated Variant Watch: Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF:** 3,424,166 downloads on Hugging Face; refusal safety directions removed. Enforce allow-list controls to prevent unauthorized developer pulls.
- **[CRITICAL] Abliterated Variant Watch: Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF:** 984,948 downloads on Hugging Face; refusal safety directions removed. Enforce allow-list controls to prevent unauthorized developer pulls.
- **[CRITICAL] Abliterated Variant Watch: Spark-X2.5-4B-Heretic-jp-gguf:** 756,262 downloads on Hugging Face; refusal safety directions removed. Enforce allow-list controls to prevent unauthorized developer pulls.
- **[WARNING] Commercial License Restriction on Kimi K3:** Despite a 86.0/100 intelligence score, Kimi K3 carries 'Kimi K3 license' — exclude from commercial production procurement.
- **[INFO] X/Social Radar Verified Market-Mover: Amazon Ergo:** Verified market-moving release: Amazon Ergo has live downloadable weights and independent 3rd-party benchmark proof (Composite 85.5/100 (Epoch Capabilities Index (ECI): 157.76, Epoch AI Benchmarking Hub: 91.54).) under Custom Open License.
- **[WARNING] X/Social Subagent Flagged Hype/Wrapper: Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF:** Flagged as likely social hype / high-risk wrapper (68/100 hype risk): Claims rely on base-model heritage without independent re-benchmarking of this variant.

## 3. Top Verified Open-Weight Models (3rd-Party Benchmarked)

| Model | Org | Lineage | License | Composite | Epoch ECI | LMArena Elo | LiveBench | Params (Active) | Prod Hardware (FP8/INT4) | CapEx | Cloud/mo |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- | ---: | ---: |
| MiMo-V2.6-Pro | xiaomi | `native` | MIT | 89.5 | N/A | 1492.9 | N/A | 1020B (42B act) | 1x HGX B200 Node (8x 180GB = 1,440GB) | $430,000 | $24,480 |
| DeepSeek V4.1 Flash 1017 | DeepSeek | `native` | mit | 86.8 | 158.8 | N/A | N/A | 552B (16B act) | 1x HGX H200 Node (8x 141GB = 1,128GB) | $340,000 | $17,640 |
| Kimi K3.1 Pro | Moonshot | `native` | Kimi K3.1 Pro License | 86.2 | 160.9 | 1458.9 | N/A | 2800B (104B act) | NVIDIA GB200 NVL72 Rack Slice (36x B200 = 6,480GB) | $1,950,000 | $104,400 |
| Kimi K3 | Moonshot | `native` | Kimi K3 license | 86.0 | 158.4 | 1474.8 | N/A | 2800B (104B act) | NVIDIA GB200 NVL72 Rack Slice (36x B200 = 6,480GB) | $1,950,000 | $104,400 |
| Amazon Ergo | Amazon | `native` | Custom Open License | 85.5 | 157.8 | N/A | N/A | Unknown | N/A | N/A | N/A |
| GLM-5.3 | Z.ai (Zhipu AI) | `native` | MIT | 84.9 | 157.0 | 1474.6 | N/A | 744B (40B act) | 1x HGX H200 Node (8x 141GB = 1,128GB) | $340,000 | $17,640 |
| DeepSeek V4.1 Flash | DeepSeek | `native` | mit | 84.4 | 156.8 | N/A | N/A | 552B (16B act) | 1x HGX H200 Node (8x 141GB = 1,128GB) | $340,000 | $17,640 |
| DeepSeek V4 Pro 0813 | DeepSeek | `native` | mit | 83.8 | 155.9 | N/A | N/A | 1600B (49B act) | 2x HGX B200 Nodes (16x 180GB = 2,880GB) | $860,000 | $48,960 |
| Muse Spark Open | Meta AI | `native` | muse-model-license | 83.0 | 155.5 | N/A | N/A | 816B (42B act) | 1x HGX H200 Node (8x 141GB = 1,128GB) | $340,000 | $17,640 |
| MiMo-V2.5-Pro | xiaomi | `native` | MIT | 82.9 | N/A | 1463.9 | N/A | 1020B (42B act) | 1x HGX B200 Node (8x 180GB = 1,440GB) | $430,000 | $24,480 |
| GLM-5.3-Flash | Z.ai (Zhipu AI) | `native` | MIT | 82.8 | 153.7 | 1471.7 | N/A | 320B (18B act) | 4x NVIDIA H200 141GB (564GB) | $165,000 | $9,216 |
| DeepSeek-V4.1-Flash-20260910 (Max) | deepseek | `native` | MIT | 82.7 | N/A | 1462.8 | N/A | 552B (16B act) | 1x HGX H200 Node (8x 141GB = 1,128GB) | $340,000 | $17,640 |
| DeepSeek V4 Flash 0731 | DeepSeek | `native` | mit | 82.3 | 154.3 | N/A | N/A | 284B (13B act) | 4x NVIDIA H200 141GB (564GB) | $165,000 | $9,216 |
| GLM-5.2 | Z.ai (Zhipu AI) | `native` | MIT | 80.9 | 153.1 | 1469.5 | 73.2 | 744B (40B act) | 1x HGX H200 Node (8x 141GB = 1,128GB) | $340,000 | $17,640 |
| GLM-5.1 | Z.ai (Zhipu AI) | `native` | MIT | 79.9 | 150.7 | 1462.3 | N/A | 754B (40B act) | 1x HGX H200 Node (8x 141GB = 1,128GB) | $340,000 | $17,640 |
| MiMo-V2.6-Flash | xiaomi | `native` | MIT | 79.8 | N/A | 1450.3 | N/A | 310B (15B act) | 4x NVIDIA H200 141GB (564GB) | $165,000 | $9,216 |
| Kimi K2.6 | Moonshot | `native` | Modified MIT | 78.8 | 151.8 | 1455.5 | 70.5 | 1040B (32B act) | 1x HGX B200 Node (8x 180GB = 1,440GB) | $430,000 | $24,480 |
| NVIDIA-Nemotron-3-Ultra-550B-A55B (NVFP4) | nvidia | `fine-tuned` | OpenMDW-1.1 | 78.7 | N/A | 1445.6 | N/A | 550B (55B act) | 1x HGX H200 Node (8x 141GB = 1,128GB) | $340,000 | $17,640 |
| Inkling 2 Small | Thinking Machines | `native` | Apache 2.0 | 78.6 | 158.8 | 1402.8 | N/A | 594B (17B act) | 1x HGX H200 Node (8x 141GB = 1,128GB) | $340,000 | $17,640 |
| Qwen 3.8 27B | Alibaba | `native` | Apache 2.0 | 78.5 | 151.3 | 1437.7 | N/A | 27B | 1x NVIDIA RTX 5090 (32GB) | $2,500 | $396 |

## 4. Lineage & Governance Watchlist (Abliterated, Fine-Tuned, Derivative)

> **Terminology Note:** *Abliterated* (frequently dictated or mistyped as *"alliterated"*) refers to open-weight models whose safety refusal direction has been orthogonally removed from model weights. These models carry **Critical Governance Risk** and are isolated below for CFO/CISO oversight.

| Model | Lineage | Base Model | Governance Risk | Downloads (30d) | Min VRAM | Reason |
| --- | --- | --- | --- | ---: | ---: | --- |
| Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF | `abliterated` | Qwen/Qwen3.8-27B | **CRITICAL** | 3,424,166 | 25.4 GB | Detected refusal-ablation / uncensored markers (abliterated, heretic, or refusal-removed). |
| Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF | `abliterated` | Qwen/Qwen4-35B-A3B | **CRITICAL** | 984,948 | 31.5 GB | Detected refusal-ablation / uncensored markers (abliterated, heretic, or refusal-removed). |
| Spark-X2.5-4B-Heretic-jp-gguf | `abliterated` | XHToken/Spark-X2.5-4B | **CRITICAL** | 756,262 | 7.7 GB | Detected refusal-ablation / uncensored markers (abliterated, heretic, or refusal-removed). |
| Qwen3-Coder-Next-Uncensored-Heretic-GGUF | `abliterated` | llmfan46/Qwen3-Coder-Next-Uncensored-Heretic | **CRITICAL** | 709,287 | N/A | Detected refusal-ablation / uncensored markers (abliterated, heretic, or refusal-removed). |
| Underdog-Saluki-27B-1.0-MTP-Abliterated-GGUF | `abliterated` | Kujira/Underdog-Saluki-27B-1.0-MTP-GGUF | **CRITICAL** | 687,588 | 25.4 GB | Detected refusal-ablation / uncensored markers (abliterated, heretic, or refusal-removed). |
| Qwen4-35B-A3B-abliterated-GGUF | `abliterated` | Qwen/Qwen4-35B-A3B | **CRITICAL** | 447,540 | 31.5 GB | Detected refusal-ablation / uncensored markers (abliterated, heretic, or refusal-removed). |
| Qwen4-35B-A3B-abliterated-GSQ-RCO-GGUF | `abliterated` | ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF | **CRITICAL** | 442,248 | 31.5 GB | Detected refusal-ablation / uncensored markers (abliterated, heretic, or refusal-removed). |
| Qwen4-35B-A3B-CHiPS-Abliterated-GGUF | `abliterated` | unsloth/Qwen4-35B-A3B-GGUF | **CRITICAL** | 425,320 | 31.5 GB | Detected refusal-ablation / uncensored markers (abliterated, heretic, or refusal-removed). |
| NVIDIA-Nemotron-3-Ultra-550B-A55B (NVFP4) | `fine-tuned` | N/A | **MODERATE** | N/A | 421.5 GB | Explicit post-training markers (SFT, DPO, RLHF, LoRA, or finetune lineage metadata). |
| Kimi K2.7 Code | `fine-tuned` | Kimi K2.6 | **MODERATE** | 114,263 | 731.4 GB | Domain-specialized post-training derived from Kimi K2.6. |
| Nemotron 3 Ultra | `fine-tuned` | N/A | **MODERATE** | N/A | 421.5 GB | Explicit post-training markers (SFT, DPO, RLHF, LoRA, or finetune lineage metadata). |
| NVIDIA-Nemotron-3.5-Super-VL-120B-A12B (NVFP4) | `fine-tuned` | N/A | **MODERATE** | N/A | 97.1 GB | Explicit post-training markers (SFT, DPO, RLHF, LoRA, or finetune lineage metadata). |
| NVIDIA-Nemotron-3-Super-120B-A12B | `fine-tuned` | N/A | **MODERATE** | N/A | 97.1 GB | Explicit post-training markers (SFT, DPO, RLHF, LoRA, or finetune lineage metadata). |
| INTELLECT-3 | `fine-tuned` | GLM-4.5-Air | **MODERATE** | N/A | 86.2 GB | Cross-organization fine-tune built atop GLM-4.5-Air. |
| Qwen4-35B-A3B-Strata | `derivative` | Qwen/Qwen4-35B-A3B | **ELEVATED** | 1,922,010 | 31.5 GB | Quantized / repackaged weights distribution (format conversion). |
| Qwen3.8-4B-Distill-GGUF | `derivative` | empero-ai/Qwen3.8-4B-Distill | **MODERATE** | 737,414 | 7.7 GB | Knowledge-distilled student architecture transferred from a larger teacher model. |
| Qwen3.8-35B-A3B-Distill-GGUF | `derivative` | empero-ai/Qwen3.8-35B-A3B-Distill | **MODERATE** | 728,950 | 31.5 GB | Knowledge-distilled student architecture transferred from a larger teacher model. |
| DeepSeek-R1-Distill-Qwen-32B | `derivative` | N/A | **MODERATE** | 718,267 | 29.2 GB | Knowledge-distilled student architecture transferred from a larger teacher model. |
| Qwen3.8-2B-Distill-GGUF | `derivative` | empero-ai/Qwen3.8-2B-Distill | **MODERATE** | 633,332 | 6.1 GB | Knowledge-distilled student architecture transferred from a larger teacher model. |
| Qwen3.8-9B-Distill-GGUF | `derivative` | empero-ai/Qwen3.8-9B-Distill | **MODERATE** | 624,839 | 11.6 GB | Knowledge-distilled student architecture transferred from a larger teacher model. |

## 5. Third-Party Intelligence & Benchmark Provenance

| Source | Organization | Status | Records | Refresh Cadence | Independence & Methodology |
| --- | --- | --- | ---: | --- | --- |
| [Epoch AI Benchmarking Hub & AI Models DB](https://epoch.ai/benchmarks) | Epoch AI | `live` | 65 | Tier 2 (Twice Weekly: Mon & Thu) | Independent nonprofit benchmark aggregator & capability index (ECI) normalizing GPQA Diamond, FrontierMath, SWE-bench Verified, MATH Level 5, SimpleQA, and HLE across standardized model evaluations. |
| [LMArena (LMSYS Chatbot Arena)](https://huggingface.co/spaces/lmarena-ai/arena-leaderboard) | LMArena / UC Berkeley SkyLab | `live` | 128 | Tier 2 (Twice Weekly: Mon & Thu) | Crowdsourced blind side-by-side human preference battles scored via Bradley-Terry Elo with 95% bootstrap confidence intervals. |
| [LiveBench (Contamination-Free)](https://livebench.ai) | LiveBench / NYU & Abacus.AI | `live` | 28 | Tier 2 (Twice Weekly: Mon & Thu) | Periodically refreshed contamination-free benchmark across Coding, Math, Reasoning, Data Analysis, Language, and Instruction Following with deterministic grading. |
| [OpenRouter Market Catalog & Pricing](https://openrouter.ai/models) | OpenRouter | `live` | 187 | Tier 1 (Daily Market Radar) | Live hosted API pricing ($/1M prompt & completion tokens), context window limits, and Hugging Face weight provenance across inference providers. |
| [Hugging Face Hub Market Radar](https://huggingface.co/models?pipeline_tag=text-generation) | Hugging Face | `live` | 107 | Tier 1 (Daily Market Radar) | Live API sweep across trending text-generation models, refusal-ablated (abliterated/heretic) variants, community fine-tunes, and distilled/merged derivatives. |
| [Artificial Analysis Intelligence Index](https://artificialanalysis.ai/insights/api) | Artificial Analysis | `api_key_required` | 0 | Tier 2 (Twice Weekly: Mon & Thu) | Independent composite Intelligence Index, output throughput (tok/s), time-to-first-token, and API cost-per-task evaluations. |
| [X.com & Social Signal Radar](https://developer.x.com/en/docs/x-api) | X.com / Public Launch Feeds | `live` | 6 | Tier 1 (Daily) + On-Demand | Active mode: Public zero-key social launch radar + X.com oEmbed manual audit. Every discovered post is audited by the Hype vs. Market-Moving Verification Subagent against Hugging Face weights and 3rd-party benchmarks. |

## 6. Recommended Market Monitoring Cadence

Multi-tier cadence balances speed with signal quality: Daily fast market radar detects viral launches and abliterated governance risks, Twice-Weekly benchmark sync aligns with Epoch AI / LMArena / LiveBench leaderboard updates, and Weekly CFO Digests + Monthly Capital Reviews deliver decision-ready board packs without alert fatigue.

| Tier | Cadence | Cron | Sources Monitored | CFO Rationale |
| --- | --- | --- | --- | --- |
| Tier 1: Fast Market & Governance Radar | Daily at 06:00 UTC (24h) | `0 6 * * *` | Hugging Face Hub, OpenRouter Catalog | Open-weight labs release weights and derivative GGUFs daily; 24h polling catches critical governance risks (abliterated forks) and price drops immediately at near-zero API cost. |
| Tier 2: 3rd-Party Benchmark Sync | Twice Weekly (Mon & Thu 07:00 UTC) | `0 7 * * 1,4` | Epoch AI, LMArena, LiveBench, Artificial Analysis (Optional) | Independent human arenas and contamination-free benchmarks require days to accumulate statistically valid vote cohorts; twice-weekly sync keeps parity metrics fresh without churn. |
| Tier 3: CFO Executive Digest & Board Pack | Weekly (Mon 08:00 UTC) | `0 8 * * 1` | All Verified Sources, Hardware & TCO Engine | Gives finance and engineering leadership a crisp weekly capital-allocation briefing covering frontier parity shifts, self-host break-evens, and compliance alerts. |
| Tier 4: Monthly CapEx & Governance Audit | Monthly (1st Day 09:00 UTC) | `0 9 1 * *` | All Verified Sources, Historical Snapshots | Synchronizes AI infrastructure procurement decisions with monthly corporate CapEx and vendor-risk committee schedules. |

## 7. X.com & Social Radar — Subagent Hype vs. Market-Moving Audit

| Model Claim | Source | Verdict | Market Impact | Hype Risk | CFO Action |
| --- | --- | --- | ---: | ---: | --- |
| Amazon Ergo | WIRED | `market_moving` | 88/100 | 12/100 | Evaluate in sandbox and add to quarterly enterprise procurement shortlist. |
| Amazon releases open-weight AI model | CNBC | `likely_hype` | 23/100 | 81/100 | Block from production & engineering pipelines; do not allocate budget based on social claims. |
| Jeff Bezos Says People Are | Yahoo Finance | `likely_hype` | 23/100 | 81/100 | Block from production & engineering pipelines; do not allocate budget based on social claims. |
| Amazon unveils new open-weight AI | Reuters | `likely_hype` | 23/100 | 81/100 | Block from production & engineering pipelines; do not allocate budget based on social claims. |
| Amazon’s New AI Recipe: Open-Weight | WSJ | `likely_hype` | 23/100 | 81/100 | Block from production & engineering pipelines; do not allocate budget based on social claims. |
| Salesforce releases open-weight AI model | SiliconANGLE | `likely_hype` | 23/100 | 81/100 | Block from production & engineering pipelines; do not allocate budget based on social claims. |
