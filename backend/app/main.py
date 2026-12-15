"""FastAPI application serving CFO open-weight model reports, bot controls, and SPA assets."""

from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from app.aggregator import (
    list_snapshots,
    load_latest_report,
    load_report_by_id,
    run_market_scan,
    save_report_state,
)
from app.collectors.utils import FRONTEND_DIST_DIR
from app.collectors.x_radar import (
    collect_x_signals,
    load_x_radar_config,
    resolve_x_post_input,
    update_x_radar_config,
)
from app.exporters import render_csv_ledger, render_markdown_brief
from app.hype_verifier import verify_signals_batch, verify_single_signal
from app.llm_analyst import ask_cfo_analyst, probe_local_llm
from app.scheduler import (
    BackgroundMarketScheduler,
    load_schedule_config,
    update_schedule_config,
)
from app.schemas import (
    BotAskRequest,
    BotAskResponse,
    BotLlmInfo,
    BotStatusResponse,
    MarketReport,
    ScheduleConfig,
    ScheduleUpdateRequest,
    SnapshotSummary,
    VerifiedXSignal,
    VerifyPostRequest,
    XRadarConfig,
    XRadarConfigUpdate,
)

load_dotenv()

_scan_lock = asyncio.Lock()
_bot_state: dict[str, str | bool | None] = {
    "is_running_scan": False,
    "last_scan_started_at": None,
    "last_scan_finished_at": None,
    "last_report_id": None,
    "last_error": None,
}


async def _execute_scan(triggered_tiers: list[str] | None = None) -> MarketReport:
    async with _scan_lock:
        _bot_state["is_running_scan"] = True
        _bot_state["last_scan_started_at"] = datetime.now(timezone.utc).isoformat()
        _bot_state["last_error"] = None
        try:
            report = await run_market_scan(triggered_tiers=triggered_tiers)
            _bot_state["last_report_id"] = report.report_id
            _bot_state["last_scan_finished_at"] = datetime.now(timezone.utc).isoformat()
            return report
        except Exception as exc:
            _bot_state["last_error"] = str(exc)
            raise
        finally:
            _bot_state["is_running_scan"] = False


async def _on_scheduled_trigger(due_tiers: list[str]) -> None:
    await _execute_scan(triggered_tiers=due_tiers)


_scheduler = BackgroundMarketScheduler(on_trigger=_on_scheduled_trigger, poll_seconds=60)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    existing = load_latest_report()
    if existing is not None:
        _bot_state["last_report_id"] = existing.report_id
        _bot_state["last_scan_finished_at"] = existing.generated_at

    if os.getenv("DISABLE_BACKGROUND_SCHEDULER") != "1":
        _scheduler.start()
    try:
        yield
    finally:
        await _scheduler.stop()


app = FastAPI(
    title="Local Model Reporter — CFO Open-Weight Intelligence API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "local-model-reporter"}


@app.get("/api/report/latest", response_model=MarketReport)
async def get_latest_report() -> MarketReport:
    report = load_latest_report()
    if report is None:
        report = await _execute_scan(triggered_tiers=["daily_radar", "twice_weekly_benchmarks"])
    return report


@app.get("/api/report/history", response_model=list[SnapshotSummary])
async def get_report_history() -> list[SnapshotSummary]:
    return list_snapshots()


@app.get("/api/report/snapshots/{report_id}", response_model=MarketReport)
async def get_report_snapshot(report_id: str) -> MarketReport:
    report = load_report_by_id(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"Snapshot '{report_id}' not found.")
    return report


@app.get("/api/bot/status", response_model=BotStatusResponse)
async def get_bot_status() -> BotStatusResponse:
    bot_llm = await probe_local_llm()
    return BotStatusResponse(
        is_running_scan=bool(_bot_state["is_running_scan"]),
        last_scan_started_at=_bot_state["last_scan_started_at"] if isinstance(_bot_state["last_scan_started_at"], str) else None,
        last_scan_finished_at=_bot_state["last_scan_finished_at"] if isinstance(_bot_state["last_scan_finished_at"], str) else None,
        last_report_id=_bot_state["last_report_id"] if isinstance(_bot_state["last_report_id"], str) else None,
        last_error=_bot_state["last_error"] if isinstance(_bot_state["last_error"], str) else None,
        scheduler_active=_scheduler.active,
        schedule=load_schedule_config(),
        bot_llm=bot_llm,
    )


@app.get("/api/bot/llm", response_model=BotLlmInfo)
async def get_bot_llm() -> BotLlmInfo:
    return await probe_local_llm()


@app.post("/api/bot/ask", response_model=BotAskResponse)
async def post_bot_ask(payload: BotAskRequest) -> BotAskResponse:
    report = load_latest_report()
    if report is None:
        raise HTTPException(status_code=404, detail="No generated report found.")
    return await ask_cfo_analyst(report, payload.question)


@app.post("/api/bot/refresh", response_model=MarketReport)
async def trigger_bot_refresh(
    tier: str = Query(default="full", pattern="^(full|radar|benchmarks)$"),
) -> MarketReport:
    tier_map = {
        "full": ["daily_radar", "twice_weekly_benchmarks", "weekly_cfo_digest"],
        "radar": ["daily_radar"],
        "benchmarks": ["twice_weekly_benchmarks"],
    }
    return await _execute_scan(triggered_tiers=tier_map[tier])


@app.get("/api/schedule", response_model=ScheduleConfig)
async def get_schedule() -> ScheduleConfig:
    return load_schedule_config()


@app.put("/api/schedule", response_model=ScheduleConfig)
async def put_schedule(payload: ScheduleUpdateRequest) -> ScheduleConfig:
    return update_schedule_config(payload)


@app.get("/api/x-radar/config", response_model=XRadarConfig)
async def get_x_radar_config() -> XRadarConfig:
    return load_x_radar_config()


@app.put("/api/x-radar/config", response_model=XRadarConfig)
async def put_x_radar_config(payload: XRadarConfigUpdate) -> XRadarConfig:
    cfg = update_x_radar_config(payload)
    report = load_latest_report()
    if report is not None:
        save_report_state(report.model_copy(update={"x_radar_config": cfg}))
    return cfg


@app.post("/api/x-radar/scan", response_model=list[VerifiedXSignal])
async def scan_x_radar() -> list[VerifiedXSignal]:
    report = load_latest_report()
    if report is None:
        raise HTTPException(status_code=404, detail="No generated report found. Run a market scan first.")
    cfg = load_x_radar_config()
    async with httpx.AsyncClient(
        headers={"User-Agent": "LocalModelReporter/1.0 (+X Signal Radar)"},
        follow_redirects=True,
    ) as client:
        x_res = await collect_x_signals(client, cfg)
        verified = (
            await verify_signals_batch(client, x_res.raw_signals, report.models)
            if cfg.enabled and x_res.raw_signals
            else []
        )
    updated_sources = [s for s in report.sources if s.id != x_res.source_info.id] + [x_res.source_info]
    save_report_state(
        report.model_copy(
            update={
                "x_radar_config": x_res.config,
                "x_signals": verified,
                "sources": updated_sources,
            }
        )
    )
    return verified


@app.post("/api/x-radar/verify-post", response_model=VerifiedXSignal)
async def verify_x_post(payload: VerifyPostRequest) -> VerifiedXSignal:
    report = load_latest_report()
    if report is None:
        raise HTTPException(status_code=404, detail="No generated report found.")
    async with httpx.AsyncClient(
        headers={"User-Agent": "LocalModelReporter/1.0 (+Hype Verification Subagent)"},
        follow_redirects=True,
    ) as client:
        try:
            raw_sig = await resolve_x_post_input(
                client,
                post_url=payload.post_url,
                post_text=payload.post_text,
                author_handle=payload.author_handle,
                model_hint=payload.model_hint,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        verified = await verify_single_signal(client, raw_sig, report.models)

    merged = [verified] + [s for s in report.x_signals if s.signal_id != verified.signal_id]
    save_report_state(report.model_copy(update={"x_signals": merged[:24]}))
    return verified


@app.get("/api/report/export/markdown")
async def export_markdown() -> Response:
    report = load_latest_report()
    if report is None:
        raise HTTPException(status_code=404, detail="No generated report found.")
    md = render_markdown_brief(report)
    return PlainTextResponse(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="cfo-open-weight-brief-{report.report_id}.md"'
        },
    )


@app.get("/api/report/export/csv")
async def export_csv() -> Response:
    report = load_latest_report()
    if report is None:
        raise HTTPException(status_code=404, detail="No generated report found.")
    csv_data = render_csv_ledger(report)
    return PlainTextResponse(
        content=csv_data,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="open-weight-models-{report.report_id}.csv"'
        },
    )


# Serve built React SPA when frontend/dist exists (must be registered after /api routes).
if (FRONTEND_DIST_DIR / "index.html").exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        candidate = FRONTEND_DIST_DIR / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))
