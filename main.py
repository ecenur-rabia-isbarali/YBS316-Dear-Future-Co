"""Dear Future Co. - command-line entry point.

Examples
    python main.py                                   # main scenario
    python main.py --scenario scenarios/school_time_capsule.json
    python main.py --standup                         # same command, 7 different answers
    python main.py --offline                         # run without any API key
"""
from __future__ import annotations

import argparse
import warnings

warnings.filterwarnings("ignore", message=".*OpenSSL.*")  # harmless macOS LibreSSL notice
import json
import sys
from pathlib import Path

from dear_future.agents import (ArchivistAgent, CEOAgent, CFOAgent, ConciergeAgent,
                                LegalCounselAgent, StorytellerAgent, VaultEngineerAgent)
from dear_future.company import Company, MessageBus, RunLogger
from dear_future.config import LOGS_DIR, PROMPTS_DIR, build_client

AUTHOR = "Ecenur Rabia ISBARALI - 20210305058 - YBS316 Section 2"

STAFF = [  # (class, person name, job title)
    (CEOAgent, "Selin Arda", "Chief Executive Officer"),
    (ConciergeAgent, "Mira", "Customer Success Manager (Letter Concierge)"),
    (ArchivistAgent, "Orhan", "Warehouse & Delivery Manager (Head Archivist)"),
    (VaultEngineerAgent, "Deniz", "Database Administrator (Digital Vault)"),
    (LegalCounselAgent, "Lale", "Compliance & Legal Counsel"),
    (CFOAgent, "Kerem", "Chief Financial Officer"),
    (StorytellerAgent, "Nova", "Content Strategist (Brand Storyteller)"),
]


def build_company(offline: bool) -> Company:
    company = Company("Dear Future Co.", MessageBus())
    for cls, name, title in STAFF:
        company.hire(cls(name, title, build_client(cls.key, force_offline=offline), PROMPTS_DIR))
    return company


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Dear Future Co. agentic company")
    ap.add_argument("--scenario", default="scenarios/grandmother_18_letters.json")
    ap.add_argument("--offline", action="store_true", help="force rule-based mode, no API calls")
    ap.add_argument("--standup", action="store_true", help="only run the morning stand-up")
    args = ap.parse_args(argv)

    company = build_company(args.offline)
    run_name = "standup" if args.standup else Path(args.scenario).stem
    logger = RunLogger(LOGS_DIR, run_name)
    company.bus.subscribe(logger.on_message)

    logger.line("=" * 78)
    logger.line(f"  DEAR FUTURE CO. - we deliver today's words to tomorrow's people")
    logger.line(f"  {AUTHOR}")
    logger.line("=" * 78)
    logger.line("STAFF (agent -> model):")
    for a in company.staff:
        logger.line(f"  - {a}")
    live = sum(1 for a in company.staff if not a.model.startswith("offline"))
    logger.line(f"Live models: {live}/{len(company.staff)}"
                + ("" if live else "  (OFFLINE MODE - add keys to .env for real LLM answers)"))

    result = None
    if args.standup:
        replies = company.standup()
        fallbacks = sum(1 for r in replies if not r.live)
        logger.line(f"\nLive answers: {len(replies) - fallbacks}/{len(replies)}")
    else:
        order = json.loads(Path(args.scenario).read_text(encoding="utf-8"))
        logger.line(f"\nSCENARIO: {order['title']}")
        result = company.handle_order(order)
        logger.line("\n" + "=" * 78)
        replies = result.replies + [result.final]
        live_count = sum(1 for r in replies if r.live)
        logger.line(f"CASE {result.order_id} CLOSED - {len(replies)} agent replies "
                    f"({live_count} live LLM answers), {len(company.bus.history)} bus messages")
    for path in logger.save(company.bus, result):
        logger.line(f"saved: {path.relative_to(Path(__file__).parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
