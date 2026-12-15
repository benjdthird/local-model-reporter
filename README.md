<img src="assets/icon.svg" width="64" height="64" alt="">

# Local Model Reporter — Open-Weight AI Market Intelligence Bot & CFO Portal

Automated open-weight AI market surveillance bot, 3rd-party benchmark aggregator, hardware CapEx/OpEx sizing engine, and Fortune 500 CFO Executive Intelligence Portal. Built with a Python FastAPI backend (`backend/`) and a React + TypeScript + Recharts dashboard (`frontend/`) crafted in collaboration with Claude Opus 5.5.

---

## Architecture Overview

```
+-------------------------------------------------------------------+
| 3rd-Party Benchmarks & Market Feeds (Live Async Collectors)       |
|  - Epoch AI Benchmarking Hub & AI Models DB (ECI, GPQA, SWE, MATH)|
|  - LMArena / LMSYS Chatbot Arena (Blind Bradley-Terry Elo + 95%CI)|
|  - LiveBench (Contamination-Free Monthly Evaluations)             |
|  - OpenRouter API Catalog (Open-Weight Token Pricing & Context)   |
|  - Hugging Face Hub Radar (Trending, Abliterated, Fine-Tuned, GGUF|
|  - Artificial Analysis API v2 (Optional via ARTIFICIAL_ANALYSIS_API_KEY)
+---------------------------------+---------------------------------+
                                  |
                                  v
+-------------------------------------------------------------------+
| Aggregation, Lineage & Financial Engine (backend/app/)            |
|  - Cross-source entity resolution & strict non-fabrication policy |
|  - Lineage classifier: native | fine-tuned | derivative | abliterated
|  - Precision GPU sizing (FP16/BF16, FP8, INT4) + MoE throughput   |
|  - Build-vs-Buy TCO break-even & annual savings calculator        |
|  - Persistent 3-tier (+ monthly) market monitoring scheduler      |
+---------------------------------+---------------------------------+
                                  |
          +-----------------------+-----------------------+
          v                                               v
+---------------------------+           +---------------------------+
| Disk Artifacts (data/)    |           | FastAPI + React SPA       |
|  - latest-report.json     |           |  - GET  /api/report/latest|
|  - latest-cfo-brief.md    |           |  - POST /api/bot/refresh  |
|  - latest-models.csv      |           |  - PUT  /api/schedule     |
|  - snapshots/report-*.json|           |  - Built UI served at /   |
+---------------------------+           +---------------------------+
```

---

## Quickstart

### 0. One-Command Portable Setup (Fresh Machine)

On Windows PowerShell:
```powershell
.\scripts\setup.ps1
.\scripts\run.ps1
```

On Linux / macOS:
```bash
chmod +x scripts/*.sh
./scripts/setup.sh
./scripts/run.sh
```

Or run via Docker Compose (connects automatically to a host Nemotron 24GB server on port `8080`):
```bash
docker compose up --build
```

### 1. Run a Live Market Scan (CLI)

From the project root on Windows PowerShell:

```powershell
$env:PYTHONPATH="$PWD\backend"
backend\.venv\Scripts\python.exe -m app.cli run-once
```

This queries all live 3rd-party sources and writes:
- `data/latest-report.json` (and timestamped `data/snapshots/report-*.json`)
- `data/latest-cfo-brief.md` (Executive CFO briefing)
- `data/latest-models.csv` (FP&A spreadsheet ledger)

Other CLI commands:
```powershell
backend\.venv\Scripts\python.exe -m app.cli status      # Show latest report & schedule tiers
backend\.venv\Scripts\python.exe -m app.cli llm-status  # Probe local Nemotron 3.5 Bolt 24GB server
backend\.venv\Scripts\python.exe -m app.cli ask "Which model fits 24GB VRAM?"
backend\.venv\Scripts\python.exe -m app.cli x-scan      # Run X.com radar + Hype Verification Subagent
backend\.venv\Scripts\python.exe -m app.cli verify-x "DeepSeek V4.1 Flash open weights MIT"
backend\.venv\Scripts\python.exe -m app.cli export      # Re-export Markdown & CSV from latest JSON
backend\.venv\Scripts\python.exe -m app.cli watch       # Run continuous 3-tier monitoring daemon
```

### 2. Launch the Bot's Local LLM (`NVIDIA Nemotron 3.5 Bolt 74B-A9B · 24GB IQ2`)

The reporter bot is configured to run CFO briefing synthesis and interactive Q&A locally on **`nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-GGUF`** (Hybrid Mamba-2 + Transformer LatentMoE, `74B` total / `9B` active, native 2-bit QAT/IQ2 compression, `OpenMDW-1.1` commercial license).

#### Option A — Strict 24GB Single-GPU Mode (`llama.cpp` / `llama-server`)
```powershell
# Download weights and start on http://127.0.0.1:8080/v1 (24K q8_0 KV cache)
.\scripts\start-nemotron-bolt-24gb.ps1 -Download
```
On Linux / macOS:
```bash
./scripts/start-nemotron-bolt-24gb.sh --download
```
For 32GB+ GPUs (adds NVIDIA's **LiLiCorr** DFlash speculative drafter + `mmproj` vision projector + `98K` context):
```powershell
.\scripts\start-nemotron-bolt-24gb.ps1 -Download -WithDrafter
```

#### Option B — Ollama or vLLM
```bash
ollama run nemotron-3.5-bolt:74b-a9b
```
Copy `.env.example` to `.env` if you customize `BOT_LLM_BASE_URL` (e.g. `http://127.0.0.1:11434/v1` for Ollama) or `BOT_LLM_MODEL`. Check connectivity or query the analyst directly from the CLI:
```powershell
backend\.venv\Scripts\python.exe -m app.cli llm-status
backend\.venv\Scripts\python.exe -m app.cli ask "Which permissive native model gives best parity under $10K/mo?"
```
If the local 24GB GPU server is offline, the bot degrades cleanly to deterministic grounded synthesis (`offline_fallback`) without interrupting scans or exports.

### 3. Launch the Full-Stack CFO Portal (Production Single-Server)

Because `frontend/dist/` is already built and mounted by FastAPI, one command starts both the API and the web UI:

```powershell
.\scripts\run.ps1
# Or manually:
$env:PYTHONPATH="$PWD\backend"
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** in your browser.

### 4. Frontend Development Mode (Hot Reload)

Run FastAPI on port `8000` (above), then in a second terminal inside `frontend/`:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open **http://localhost:5173** (Vite proxies `/api/*` to `http://127.0.0.1:8000`). If the backend is offline, the UI falls back cleanly to Static Snapshot Mode using `frontend/public/latest-report.json`.

*(Windows note: if PowerShell blocks `npm.ps1`/`npx.ps1`, invoke `npm.cmd` and `npx.cmd` directly.)*

---

## Third-Party Intelligence & Benchmark Sources

Every intelligence score in the dashboard links to an independent 3rd-party evaluation source:

| Source | Organization | Type | What It Measures | Auth Required |
| --- | --- | --- | --- | --- |
| **Epoch Capabilities Index & Benchmarking Hub** | Epoch AI (501(c)(3)) | 3rd-party benchmark | Composite ECI, GPQA Diamond, SWE-bench Verified, MATH Level 5, SimpleQA, HLE, parameter & MoE specs | None |
| **LMArena (LMSYS Chatbot Arena)** | LMArena / UC Berkeley | 3rd-party benchmark | Blind human-preference Bradley-Terry Elo, 95% confidence intervals, vote counts | None |
| **LiveBench** | LiveBench / NYU & Abacus.AI | 3rd-party benchmark | Contamination-free monthly evaluations across Coding, Math, Reasoning, Data Analysis, Language | None |
| **OpenRouter Models Catalog** | OpenRouter | Market pricing catalog | Live open-weight API token pricing (`$/1M` prompt/completion), context windows, closed-frontier price baseline | None |
| **Hugging Face Hub API** | Hugging Face | Model hub radar | Trending drops, refusal-ablated (`abliterated` / `heretic`) variants, fine-tunes, GGUF/distills, downloads, tensor counts | None |
| **Artificial Analysis API v2** | Artificial Analysis | Optional 3rd-party benchmark | Composite Intelligence Index & median tok/s throughput | Optional (`ARTIFICIAL_ANALYSIS_API_KEY` in `.env`) |
| **X.com & Social Signal Radar** | X.com / Public Feeds | Opt-in social launch radar | Monitors lab handles, RSS bridges, and public launches; pairs with the **Hype vs. Market-Moving Subagent** | Optional (`X_BEARER_TOKEN` / `X_RSS_FEED_URLS`; zero-key fallback included) |

### X.com Signal Radar & Hype Verification Subagent

In the **X.com Radar & Hype Verifier** UI tab (or via `X_RADAR_ENABLED=true|false` and `PUT /api/x-radar/config`), you can toggle social launch monitoring and submit any X.com URL (`https://x.com/.../status/...`) or rumored model claim. A dedicated **Verification Subagent** (`backend/app/hype_verifier.py`) audits every signal across 5 evidence checks (Public Weights on Hugging Face, 3rd-Party Epoch/LMArena/LiveBench scores, Lineage/Governance Risk, Enterprise License/Hardware, and Lab Credibility) to score **Market Impact (0–100)** vs. **Hype Risk (0–100)** and classify releases as `market_moving`, `credible_watchlist`, `unverified_early`, or `likely_hype`.

**Strict Integrity Policy:** Unbenchmarked releases and community modifications never receive fabricated scores. If a modified model links back to a benchmarked base checkpoint, citations are clearly marked `base_inherited_unverified` (`is_inherited_from_base: true`) and excluded from verified scatter rankings until independently re-evaluated.

---

## Model Lineage & Governance Taxonomy

Every tracked model is classified by precedence (`abliterated` > `derivative` > `fine-tuned` > `native`) with transparent classification evidence:

1. **`native`** — Official first-party foundation, instruct, or reasoning weights published directly by the originating lab (`Low` governance risk under permissive MIT/Apache licenses; `Moderate` under custom licenses).
2. **`fine-tuned`** — Post-trained models adapted via SFT, DPO, RLHF, GRPO, LoRA, or cross-organization domain training (`Moderate` governance risk; confirm training-data provenance and safety re-evaluation).
3. **`derivative`** — Structural derivations including knowledge distillations (e.g., R1-Distill), weight merges (MergeKit), or quantized repackagings (`GGUF`, `AWQ`, `GPTQ`, `EXL2`, `MLX`, `QAT`) (`Moderate` for official lab distillations; `Elevated` supply-chain risk for community repackages).
4. **`abliterated`** *(frequently dictated or mistyped as **"alliterated"**)* — Open-weight models whose safety refusal vector has been orthogonally removed ("uncensored" / "heretic" builds). Flagged with **Critical Governance Risk** for CFO/CISO review; excluded from enterprise deployment without external guardrail proxies.

---

## Enterprise Hardware Sizing & Build-vs-Buy TCO

For each model with known parameter counts (`total_params_b`, and `active_params_b` for Mixture-of-Experts architectures), the sizing engine computes VRAM across three serving precisions:

- **FP16 / BF16** (`2.0 bytes/param`) + Enterprise 32K/8-stream KV cache + `15%` runtime overhead
- **FP8** (`1.0 byte/param`) + KV cache + `15%` runtime overhead *(default production baseline for datacenter GPUs)*
- **INT4 (Q4_K_M)** (`0.55 bytes/param`) + KV cache + `15%` runtime overhead *(default for single-workstation local/edge sizing)*

Each footprint maps to reference 2026 GPU topologies (`1x RTX 5090 32GB`, `1x H100 80GB`, `1x H200 141GB`, `1x B200 180GB`, `2x/4x H200`, `1x HGX H200/B200 8-GPU`, `2x HGX B200`, `NVIDIA GB200 NVL72`) with estimated hardware CapEx, 720-hour monthly cloud OpEx, power draw (kW), memory-bandwidth-derived decode throughput (`tok/s`), and monthly token break-even vs. OpenRouter and closed-frontier APIs.

---

## Recommended Market Monitoring Cadence

Rather than noisy hourly polling or stale quarterly reviews, the bot enforces a **multi-tier cadence** stored in `data/schedule_config.json` (and editable via `PUT /api/schedule` or the **Sources & Cadence** UI tab):

| Tier | Recommended Frequency | Cron (UTC) | Scope | CFO Rationale |
| --- | --- | --- | --- | --- |
| **Tier 1: Fast Market & Governance Radar** | **Daily** | `0 6 * * *` | Hugging Face Hub + OpenRouter | Catches new native drops, viral abliterated governance risks, and API price cuts within 24 hours at near-zero overhead. |
| **Tier 2: 3rd-Party Benchmark Sync** | **Twice Weekly (Mon & Thu)** | `0 7 * * 1,4` | Epoch AI, LMArena, LiveBench, Artificial Analysis | Aligns with independent leaderboard vote accumulation and eval cycles without churning daily noise. |
| **Tier 3: CFO Executive Digest & Board Pack** | **Weekly (Mon 08:00 UTC)** | `0 8 * * 1` | Full pipeline + MD/CSV + Snapshot Diff | Produces weekly frontier-parity delta and capital-allocation briefing ahead of leadership reviews. |
| **Tier 4: Monthly CapEx & Governance Audit** | **Monthly (1st Day 09:00 UTC)** | `0 9 1 * *` | Historical snapshots + License/Country audit | Reviews 30-day GPU CapEx amortization, hardware-tier shifts, and jurisdictional exposure for finance committees. |

### External Automation Examples

**Windows Task Scheduler (Daily 06:00 local — run from your project root):**
```powershell
$Root = (Get-Location).Path
schtasks /Create /SC DAILY /TN "LocalModelReporter-DailyRadar" /ST 06:00 /TR "cmd /c set PYTHONPATH=$Root\backend && $Root\backend\.venv\Scripts\python.exe -m app.cli run-once"
```

**Linux / macOS Cron:**
```cron
0 6 * * * PYTHONPATH=/path/to/local-model-reporter/backend /path/to/venv/bin/python -m app.cli run-once >> /var/log/model-reporter.log 2>&1
```

---

## Verification Commands

```powershell
# Backend unit & API tests
$env:PYTHONPATH="$PWD\backend"
backend\.venv\Scripts\python.exe -m pytest backend\tests -v

# Frontend TypeScript check & production build
cd frontend
npx.cmd tsc --noEmit
npm.cmd run build
```

Created in [T3 Code](https://t3.codes).
