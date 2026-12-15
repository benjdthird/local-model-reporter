"""CLI entrypoint for running market scans, starting the watch daemon, and exporting briefs."""

from __future__ import annotations

import argparse
import asyncio
import json

import httpx
from dotenv import load_dotenv

from app.aggregator import load_latest_report, run_market_scan, save_report_state
from app.collectors.x_radar import collect_x_signals, load_x_radar_config, resolve_x_post_input
from app.exporters import export_report_artifacts
from app.hype_verifier import verify_signals_batch, verify_single_signal
from app.llm_analyst import ask_cfo_analyst, probe_local_llm
from app.scheduler import BackgroundMarketScheduler, load_schedule_config


async def _run_once(tiers: list[str] | None = None) -> None:
    report = await run_market_scan(triggered_tiers=tiers or ["daily_radar", "twice_weekly_benchmarks", "weekly_cfo_digest"])
    md_path, csv_path = export_report_artifacts(report)
    print(
        json.dumps(
            {
                "report_id": report.report_id,
                "generated_at": report.generated_at,
                "total_models": report.executive_summary.total_models_tracked,
                "benchmarked_models": report.executive_summary.benchmarked_models_count,
                "frontier_parity_pct": report.executive_summary.frontier_parity_pct,
                "lineage_counts": report.executive_summary.lineage_counts,
                "sources": {s.id: f"{s.status} ({s.records_ingested})" for s in report.sources},
                "markdown_brief": md_path,
                "csv_ledger": csv_path,
            },
            indent=2,
        )
    )


async def _watch() -> None:
    print("Starting Local Model Reporter watch daemon...")
    await _run_once()
    scheduler = BackgroundMarketScheduler(
        on_trigger=lambda due: _run_once(due),
        poll_seconds=60,
    )
    scheduler.start()
    try:
        while True:
            await asyncio.sleep(3600)
    except (KeyboardInterrupt, asyncio.CancelledError):
        await scheduler.stop()


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Local Model Reporter CFO Market Intelligence CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("run-once", help="Run a live scan across all 3rd-party sources and write JSON/MD/CSV.")
    sub.add_parser("watch", help="Run the 3-tier monitoring schedule daemon continuously.")
    sub.add_parser("export", help="Re-export Markdown and CSV from the latest JSON report.")
    sub.add_parser("status", help="Show latest report metrics and configured schedule tiers.")
    sub.add_parser("llm-status", help="Probe local NVIDIA Nemotron 3.5 Bolt 74B-A9B (24GB) runtime.")
    ask_parser = sub.add_parser("ask", help="Ask the local Nemotron 24GB CFO analyst a question.")
    ask_parser.add_argument("question", nargs="+", help="Question for the CFO analyst.")
    sub.add_parser("x-scan", help="Run X.com & social launch radar with hype verification subagent.")
    vx_parser = sub.add_parser("verify-x", help="Audit a specific X.com post URL or rumor text via subagent.")
    vx_parser.add_argument("claim", nargs="+", help="X.com URL or claim text to audit.")

    args = parser.parse_args()
    if args.command == "run-once":
        asyncio.run(_run_once())
    elif args.command == "watch":
        asyncio.run(_watch())
    elif args.command == "export":
        rep = load_latest_report()
        if rep is None:
            raise SystemExit("No report found. Run `python -m app.cli run-once` first.")
        md_path, csv_path = export_report_artifacts(rep)
        print(f"Exported:\n  Markdown: {md_path}\n  CSV:      {csv_path}")
    elif args.command == "status":
        rep = load_latest_report()
        sched = load_schedule_config()
        print(
            json.dumps(
                {
                    "latest_report_id": rep.report_id if rep else None,
                    "generated_at": rep.generated_at if rep else None,
                    "total_models": rep.executive_summary.total_models_tracked if rep else 0,
                    "bot_llm_status": rep.bot_llm.status if rep and rep.bot_llm else "unknown",
                    "schedule_tiers": [
                        {
                            "id": t.id,
                            "enabled": t.enabled,
                            "cadence": t.cadence_label,
                            "next_run_utc": t.next_run_utc,
                        }
                        for t in sched.tiers
                    ],
                },
                indent=2,
            )
        )
    elif args.command == "llm-status":
        info = asyncio.run(probe_local_llm())
        print(info.model_dump_json(indent=2))
    elif args.command == "ask":
        rep = load_latest_report()
        if rep is None:
            raise SystemExit("No report found. Run `python -m app.cli run-once` first.")
        q = " ".join(args.question)
        ans = asyncio.run(ask_cfo_analyst(rep, q))
        print(ans.model_dump_json(indent=2))
    elif args.command == "x-scan":
        rep = load_latest_report()
        if rep is None:
            raise SystemExit("No report found. Run `python -m app.cli run-once` first.")

        async def _run_x_scan():
            cfg = load_x_radar_config()
            async with httpx.AsyncClient(headers={"User-Agent": "LocalModelReporter/1.0"}, follow_redirects=True) as client:
                x_res = await collect_x_signals(client, cfg)
                verified = await verify_signals_batch(client, x_res.raw_signals, rep.models) if cfg.enabled else []
                save_report_state(rep.model_copy(update={"x_radar_config": x_res.config, "x_signals": verified}))
                print(json.dumps([v.model_dump() for v in verified], indent=2))

        asyncio.run(_run_x_scan())
    elif args.command == "verify-x":
        rep = load_latest_report()
        if rep is None:
            raise SystemExit("No report found. Run `python -m app.cli run-once` first.")
        claim = " ".join(args.claim)

        async def _verify_one():
            async with httpx.AsyncClient(headers={"User-Agent": "LocalModelReporter/1.0"}, follow_redirects=True) as client:
                is_url = claim.startswith(("https://x.com/", "https://twitter.com/", "http://x.com/", "http://twitter.com/"))
                sig = await resolve_x_post_input(
                    client,
                    post_url=claim if is_url else None,
                    post_text=None if is_url else claim,
                )
                res = await verify_single_signal(client, sig, rep.models)
                print(res.model_dump_json(indent=2))

        asyncio.run(_verify_one())


if __name__ == "__main__":
    main()
