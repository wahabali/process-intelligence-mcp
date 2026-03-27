"""
process-intelligence-mcp — MCP server entry point.

Uses FastMCP for compatibility with mcp dev inspector and Claude Desktop.

Tools:
  list_processes             — list all loaded event logs
  get_process_stats          — full KPI summary
  get_bottlenecks            — top N bottleneck activities
  get_process_variants       — top N process variants
  get_activity_detail        — deep stats for one activity
  compare_processes          — side-by-side comparison of two processes
  load_process               — load a new CSV event log at runtime
  check_conformance          — pm4py token-based conformance checking
  find_deviations            — rework loops and deviation analysis
  simulate_process_change    — LangGraph what-if simulation agent

Usage:
  python server.py                    # loads sample SAP datasets
  python server.py --data ./my_logs   # loads all CSVs from a directory
  mcp dev server.py                   # browser-based inspector UI
"""
from __future__ import annotations

import os
import sys
import argparse
from dotenv import load_dotenv

load_dotenv()

from mcp.server.fastmcp import FastMCP

from core.registry import registry
from tools.discovery_tools import (
    list_processes as _list_processes,
    get_process_stats as _get_process_stats,
    get_bottlenecks as _get_bottlenecks,
    get_process_variants as _get_process_variants,
    get_activity_detail as _get_activity_detail,
    compare_processes as _compare_processes,
    load_process as _load_process,
)
from tools.conformance_tools import (
    check_conformance as _check_conformance,
    find_deviations as _find_deviations,
)
from tools.simulation_tools import simulate_process_change as _simulate_process_change

# ── FastMCP server ────────────────────────────────────────────────────────────

mcp = FastMCP("process-intelligence-mcp")


# ── Tool registrations ────────────────────────────────────────────────────────

@mcp.tool()
def list_processes() -> str:
    """List all loaded process event logs with key metrics (cases, avg cycle time, primary bottleneck)."""
    return _list_processes()


@mcp.tool()
def get_process_stats(process_name: str) -> str:
    """
    Return full KPI summary for a process.
    Includes: cycle time (avg/median/min/max), throughput per week, rework rate, variant count.
    Use list_processes first to see available process names.
    """
    return _get_process_stats(process_name)


@mcp.tool()
def get_bottlenecks(process_name: str, top_n: int = 5) -> str:
    """
    Return the top N bottleneck activities ranked by average wait time.
    Shows avg/max duration, percentage of total cycle time, and rework count per activity.
    """
    return _get_bottlenecks(process_name, top_n)


@mcp.tool()
def get_process_variants(process_name: str, top_n: int = 5) -> str:
    """
    Return the top N most frequent process variants.
    A variant is the unique sequence of activities observed in a case.
    High variant count = low process standardisation.
    """
    return _get_process_variants(process_name, top_n)


@mcp.tool()
def get_activity_detail(process_name: str, activity_name: str) -> str:
    """
    Return detailed statistics for a single activity.
    Includes: avg/median/max duration, std dev, rework count, assigned resources.
    Supports partial name matching.
    """
    return _get_activity_detail(process_name, activity_name)


@mcp.tool()
def compare_processes(process_a: str, process_b: str) -> str:
    """
    Side-by-side KPI comparison of two loaded processes.
    Useful for comparing: this year vs last year, two departments, pre vs post improvement.
    """
    return _compare_processes(process_a, process_b)


@mcp.tool()
def load_process(name: str, csv_path: str) -> str:
    """
    Load a new event log from a CSV file into the server at runtime.
    Required CSV columns: case_id, activity, timestamp.
    Optional: resource, cost.
    """
    return _load_process(name, csv_path)


@mcp.tool()
def check_conformance(process_name: str) -> str:
    """
    Run pm4py token-based conformance checking on a process.

    Discovers the normative process model using the Inductive Miner algorithm,
    then replays all cases against it to compute:
    - Fitness score (0–1): how well cases follow the discovered model
    - Precision: how much the model overgeneralises
    - Count of conforming vs non-conforming cases
    - Rework and deviation breakdown

    This is the key differentiator vs basic SQL analytics — it uses formal
    process mining algorithms that cannot be replicated with queries alone.
    """
    return _check_conformance(process_name)


@mcp.tool()
def find_deviations(process_name: str) -> str:
    """
    Find process deviations: rework loops (activities repeated within a case),
    and activities with high position variance (appear at different points in different cases).
    Helps identify where the process is most chaotic or non-standard.
    """
    return _find_deviations(process_name)


@mcp.tool()
def simulate_process_change(process_name: str, what_if_query: str) -> str:
    """
    Simulate the impact of a process change using a LangGraph AI agent.

    Describe any change in natural language. The 4-node agent will:
    1. Parse your query into a structured change spec (Haiku)
    2. Extract real current metrics for the affected activity
    3. Model downstream impact using queuing theory (Sonnet)
    4. Return: projected cycle time, throughput, new bottleneck, annual €savings, FTE impact

    Examples:
    - "What if we automated the Invoice Approval step?"
    - "What if we added 2 more resources to 3-Way Match?"
    - "What if we reduced Goods Receipt time by 30%?"

    Requires ANTHROPIC_API_KEY in environment.
    """
    return _simulate_process_change(process_name, what_if_query)


# ── Startup data loading ──────────────────────────────────────────────────────

def _load_data(data_dir: str | None = None):
    if data_dir:
        print(f"Loading event logs from: {data_dir}", file=sys.stderr)
        registry.load_csv_directory(data_dir)
        if not registry.names():
            print("No valid CSVs found — falling back to sample data.", file=sys.stderr)
            registry.load_samples()
    else:
        print("Loading sample SAP event logs (P2P, O2C, H2R)…", file=sys.stderr)
        registry.load_samples()

    for name in registry.names():
        s = registry.get_stats(name)
        print(
            f"  ✓ {name}: {s.case_count} cases · "
            f"avg {s.avg_cycle_time_hours/24:.1f}d · "
            f"bottleneck: {s.bottleneck_activity}",
            file=sys.stderr,
        )
    print("process-intelligence-mcp ready.\n", file=sys.stderr)


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="process-intelligence-mcp server")
    parser.add_argument(
        "--data", metavar="DIR",
        help="Directory of CSV event logs to load (default: built-in SAP samples)",
    )
    args = parser.parse_args()
    _load_data(args.data)
    mcp.run()
