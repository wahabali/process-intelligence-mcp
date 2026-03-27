"""
Direct test of all 10 MCP tools without needing a client.
Run: .venv/bin/python3 test_tools.py
"""
import os
from dotenv import load_dotenv
load_dotenv()

from core.registry import registry
from tools.discovery_tools import (
    list_processes, get_process_stats, get_bottlenecks,
    get_process_variants, get_activity_detail, compare_processes,
)
from tools.conformance_tools import check_conformance, find_deviations
from tools.simulation_tools import simulate_process_change

def section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print('='*60)

# ── Load data ─────────────────────────────────────────────────────
print("Loading sample data…")
registry.load_samples()

# ── Tool 1: list_processes ────────────────────────────────────────
section("Tool 1 — list_processes")
print(list_processes())

# ── Tool 2: get_process_stats ─────────────────────────────────────
section("Tool 2 — get_process_stats (P2P)")
print(get_process_stats("Purchase-to-Pay (P2P)"))

# ── Tool 3: get_bottlenecks ───────────────────────────────────────
section("Tool 3 — get_bottlenecks (P2P, top 3)")
print(get_bottlenecks("Purchase-to-Pay (P2P)", top_n=3))

# ── Tool 4: get_process_variants ──────────────────────────────────
section("Tool 4 — get_process_variants (H2R, top 3)")
print(get_process_variants("Hire-to-Retire (H2R)", top_n=3))

# ── Tool 5: get_activity_detail ───────────────────────────────────
section("Tool 5 — get_activity_detail (Approve Invoice)")
print(get_activity_detail("Purchase-to-Pay (P2P)", "Approve Invoice"))

# ── Tool 6: compare_processes ─────────────────────────────────────
section("Tool 6 — compare_processes (P2P vs O2C)")
print(compare_processes("Purchase-to-Pay (P2P)", "Order-to-Cash (O2C)"))

# ── Tool 7: find_deviations ───────────────────────────────────────
section("Tool 7 — find_deviations (P2P)")
print(find_deviations("Purchase-to-Pay (P2P)"))

# ── Tool 8: check_conformance ─────────────────────────────────────
section("Tool 8 — check_conformance (P2P) [requires pm4py]")
print(check_conformance("Purchase-to-Pay (P2P)"))

# ── Tool 9 & 10: simulation (only if API key set) ─────────────────
if os.environ.get("ANTHROPIC_API_KEY"):
    section("Tool 9 — simulate_process_change (P2P)")
    print(simulate_process_change(
        "Purchase-to-Pay (P2P)",
        "What if we automated the 3-Way Match step?"
    ))
else:
    section("Tool 9 — simulate_process_change")
    print("Skipped — set ANTHROPIC_API_KEY in .env to test simulation")
