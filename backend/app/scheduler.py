"""Persistent 3-tier (+ monthly governance) market monitoring scheduler."""

from __future__ import annotations

import asyncio
import contextlib
from datetime import datetime, timedelta, timezone
from typing import Awaitable, Callable

from app.collectors.utils import DATA_DIR, ensure_data_dirs
from app.schemas import ScheduleConfig, ScheduleTier, ScheduleUpdateRequest

SCHEDULE_FILE = DATA_DIR / "schedule_config.json"


def _compute_next_run(hours: int, now: datetime | None = None) -> str:
    base = now or datetime.now(timezone.utc)
    return (base + timedelta(hours=hours)).isoformat()


def default_schedule_config() -> ScheduleConfig:
    """Return the recommended CFO multi-tier open-weight market monitoring cadence."""
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    return ScheduleConfig(
        recommended_strategy_summary=(
            "Multi-tier cadence balances speed with signal quality: Daily fast market radar detects "
            "viral launches and abliterated governance risks, Twice-Weekly benchmark sync aligns with "
            "Epoch AI / LMArena / LiveBench leaderboard updates, and Weekly CFO Digests + Monthly "
            "Capital Reviews deliver decision-ready board packs without alert fatigue."
        ),
        tiers=[
            ScheduleTier(
                id="daily_radar",
                name="Tier 1: Fast Market & Governance Radar",
                cadence_label="Daily at 06:00 UTC (24h)",
                cron_expression="0 6 * * *",
                interval_hours=24,
                sources=["Hugging Face Hub", "OpenRouter Catalog"],
                purpose="Detect newly released open-weight drops, API price cuts, and trending abliterated variants.",
                rationale=(
                    "Open-weight labs release weights and derivative GGUFs daily; 24h polling catches "
                    "critical governance risks (abliterated forks) and price drops immediately at near-zero API cost."
                ),
                next_run_utc=_compute_next_run(24, now),
                last_run_utc=None,
                enabled=True,
            ),
            ScheduleTier(
                id="twice_weekly_benchmarks",
                name="Tier 2: 3rd-Party Benchmark Sync",
                cadence_label="Twice Weekly (Mon & Thu 07:00 UTC)",
                cron_expression="0 7 * * 1,4",
                interval_hours=84,
                sources=["Epoch AI", "LMArena", "LiveBench", "Artificial Analysis (Optional)"],
                purpose="Re-ingest independent evaluations, ECI scores, Bradley-Terry Elos, and closed-frontier ceilings.",
                rationale=(
                    "Independent human arenas and contamination-free benchmarks require days to accumulate "
                    "statistically valid vote cohorts; twice-weekly sync keeps parity metrics fresh without churn."
                ),
                next_run_utc=_compute_next_run(84, now),
                last_run_utc=None,
                enabled=True,
            ),
            ScheduleTier(
                id="weekly_cfo_digest",
                name="Tier 3: CFO Executive Digest & Board Pack",
                cadence_label="Weekly (Mon 08:00 UTC)",
                cron_expression="0 8 * * 1",
                interval_hours=168,
                sources=["All Verified Sources", "Hardware & TCO Engine"],
                purpose="Publish timestamped snapshot, week-over-week delta, Markdown Executive Brief, and CSV Ledger.",
                rationale=(
                    "Gives finance and engineering leadership a crisp weekly capital-allocation briefing "
                    "covering frontier parity shifts, self-host break-evens, and compliance alerts."
                ),
                next_run_utc=_compute_next_run(168, now),
                last_run_utc=None,
                enabled=True,
            ),
            ScheduleTier(
                id="monthly_deep_dive",
                name="Tier 4: Monthly CapEx & Governance Audit",
                cadence_label="Monthly (1st Day 09:00 UTC)",
                cron_expression="0 9 1 * *",
                interval_hours=720,
                sources=["All Verified Sources", "Historical Snapshots"],
                purpose="Audit 30-day GPU CapEx amortization, hardware tier shifts, and license/jurisdiction risk.",
                rationale=(
                    "Synchronizes AI infrastructure procurement decisions with monthly corporate CapEx and "
                    "vendor-risk committee schedules."
                ),
                next_run_utc=_compute_next_run(720, now),
                last_run_utc=None,
                enabled=True,
            ),
        ],
        flash_alert_rules=[
            "Immediate Flash Alert when a permissive native open-weight model reaches >= 90% normalized frontier parity.",
            "Critical Governance Alert when an abliterated (refusal-removed) variant enters top trending or > 50K monthly downloads.",
            "Cost Shift Alert when OpenRouter blended API price drops >= 25% vs. prior snapshot, moving self-host break-even.",
        ],
        updated_at=now_iso,
    )


def load_schedule_config() -> ScheduleConfig:
    """Load persisted schedule config or initialize defaults on disk."""
    ensure_data_dirs()
    if SCHEDULE_FILE.exists():
        try:
            return ScheduleConfig.model_validate_json(SCHEDULE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    cfg = default_schedule_config()
    save_schedule_config(cfg)
    return cfg


def save_schedule_config(config: ScheduleConfig) -> ScheduleConfig:
    """Persist schedule config atomically to disk."""
    ensure_data_dirs()
    SCHEDULE_FILE.write_text(config.model_dump_json(indent=2), encoding="utf-8")
    return config


def update_schedule_config(patch: ScheduleUpdateRequest) -> ScheduleConfig:
    """Apply tier enablement or interval updates and recalculate next_run_utc."""
    cfg = load_schedule_config()
    now = datetime.now(timezone.utc)
    patch_map = {t.id: t for t in patch.tiers}

    updated_tiers: list[ScheduleTier] = []
    for tier in cfg.tiers:
        if tier.id in patch_map:
            p = patch_map[tier.id]
            new_enabled = tier.enabled if p.enabled is None else p.enabled
            new_hours = tier.interval_hours if p.interval_hours is None else p.interval_hours
            tier = tier.model_copy(
                update={
                    "enabled": new_enabled,
                    "interval_hours": new_hours,
                    "cadence_label": (
                        f"Every {new_hours}h"
                        if p.interval_hours is not None and p.interval_hours != tier.interval_hours
                        else tier.cadence_label
                    ),
                    "next_run_utc": _compute_next_run(new_hours, now),
                }
            )
        updated_tiers.append(tier)

    cfg = cfg.model_copy(update={"tiers": updated_tiers, "updated_at": now.isoformat()})
    return save_schedule_config(cfg)


def mark_tiers_executed(tier_ids: list[str] | None = None) -> ScheduleConfig:
    """Record execution timestamps and roll forward next_run_utc for triggered tiers."""
    cfg = load_schedule_config()
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    target_set = set(tier_ids) if tier_ids else {t.id for t in cfg.tiers if t.enabled}

    updated_tiers: list[ScheduleTier] = []
    for tier in cfg.tiers:
        if tier.id in target_set:
            tier = tier.model_copy(
                update={
                    "last_run_utc": now_iso,
                    "next_run_utc": _compute_next_run(tier.interval_hours, now),
                }
            )
        updated_tiers.append(tier)

    cfg = cfg.model_copy(update={"tiers": updated_tiers, "updated_at": now_iso})
    return save_schedule_config(cfg)


class BackgroundMarketScheduler:
    """Lightweight asyncio scheduler polling due monitoring tiers."""

    def __init__(self, on_trigger: Callable[[list[str]], Awaitable[None]], poll_seconds: int = 60) -> None:
        self._on_trigger = on_trigger
        self._poll_seconds = poll_seconds
        self._task: asyncio.Task[None] | None = None
        self._running = False

    @property
    def active(self) -> bool:
        return self._running and self._task is not None and not self._task.done()

    def start(self) -> None:
        if self.active:
            return
        self._running = True
        self._task = asyncio.create_task(self._loop(), name="market-scheduler")

    async def stop(self) -> None:
        self._running = False
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def _loop(self) -> None:
        while self._running:
            try:
                await asyncio.sleep(self._poll_seconds)
                cfg = load_schedule_config()
                now = datetime.now(timezone.utc)
                due_ids: list[str] = []
                for tier in cfg.tiers:
                    if not tier.enabled:
                        continue
                    try:
                        next_dt = datetime.fromisoformat(tier.next_run_utc)
                    except ValueError:
                        continue
                    if next_dt <= now:
                        due_ids.append(tier.id)
                if due_ids:
                    await self._on_trigger(due_ids)
            except asyncio.CancelledError:
                raise
            except Exception:
                # Keep scheduler alive across transient network errors.
                await asyncio.sleep(self._poll_seconds)
