"""
process-intelligence-mcp — MCP server entry point.

Exposes 9 process intelligence tools to any MCP-compatible client
(Claude Desktop, Cursor, custom agents).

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
"""
from __future__ import annotations

import asyncio
import os
import sys
import argparse
from dotenv import load_dotenv

load_dotenv()

import mcp.types as types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from core.registry import registry
from tools.discovery_tools import (
    list_processes,
    get_process_stats,
    get_bottlenecks,
    get_process_variants,
    get_activity_detail,
    compare_processes,
    load_process,
)
from tools.conformance_tools import (
    check_conformance,
    find_deviations,
    get_fitness_score,
)
from tools.simulation_tools import simulate_process_change

# ── Server definition ─────────────────────────────────────────────────────────

server = Server("process-intelligence-mcp")

# ── Tool definitions ──────────────────────────────────────────────────────────

TOOLS = [
    types.Tool(
        name="list_processes",
        description="List all loaded process event logs with key metrics (cases, avg cycle time, primary bottleneck).",
        inputSchema={
            "type": "object",
            "properties": {},
            "required": [],
        },
    ),
    types.Tool(
        name="get_process_stats",
        description="Return full KPI summary for a process: cycle time, throughput, rework rate, variant count.",
        inputSchema={
            "type": "object",
            "properties": {
                "process_name": {"type": "string", "description": "Name of the process (use list_processes to see available names)"},
            },
            "required": ["process_name"],
        },
    ),
    types.Tool(
        name="get_bottlenecks",
        description="Return the top N bottleneck activities ranked by average wait time and percentage of total cycle time.",
        inputSchema={
            "type": "object",
            "properties": {
                "process_name": {"type": "string"},
                "top_n": {"type": "integer", "default": 5, "description": "Number of bottlenecks to return"},
            },
            "required": ["process_name"],
        },
    ),
    types.Tool(
        name="get_process_variants",
        description="Return the top N most frequent process variants — the actual activity sequences observed in the event log.",
        inputSchema={
            "type": "object",
            "properties": {
                "process_name": {"type": "string"},
                "top_n": {"type": "integer", "default": 5},
            },
            "required": ["process_name"],
        },
    ),
    types.Tool(
        name="get_activity_detail",
        description="Return detailed statistics for a single activity: avg/median/max duration, rework count, assigned resources.",
        inputSchema={
            "type": "object",
            "properties": {
                "process_name": {"type": "string"},
                "activity_name": {"type": "string", "description": "Full or partial activity name"},
            },
            "required": ["process_name", "activity_name"],
        },
    ),
    types.Tool(
        name="compare_processes",
        description="Side-by-side KPI comparison of two loaded processes (e.g. compare this year vs last year, or two departments).",
        inputSchema={
            "type": "object",
            "properties": {
                "process_a": {"type": "string"},
                "process_b": {"type": "string"},
            },
            "required": ["process_a", "process_b"],
        },
    ),
    types.Tool(
        name="load_process",
        description="Load a new event log from a CSV file into the server. Required columns: case_id, activity, timestamp. Optional: resource, cost.",
        inputSchema={
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Display name for this process"},
                "csv_path": {"type": "string", "description": "Absolute path to the CSV file"},
            },
            "required": ["name", "csv_path"],
        },
    ),
    types.Tool(
        name="check_conformance",
        description=(
            "Run pm4py token-based conformance checking. "
            "Discovers the normative process model via Inductive Miner, then replays all cases to compute: "
            "fitness score (how well cases follow the model), precision, non-conforming case count, "
            "and rework/deviation breakdown. "
            "This is the key differentiator from basic SQL analytics — it requires formal process mining algorithms."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "process_name": {"type": "string"},
            },
            "required": ["process_name"],
        },
    ),
    types.Tool(
        name="find_deviations",
        description="Find process deviations: rework loops (activities repeated within a case), skipped steps, and activities with high position variance.",
        inputSchema={
            "type": "object",
            "properties": {
                "process_name": {"type": "string"},
            },
            "required": ["process_name"],
        },
    ),
    types.Tool(
        name="simulate_process_change",
        description=(
            "Run an AI-powered what-if simulation using a LangGraph agent. "
            "Describe a process change in natural language and get a projected impact: "
            "cycle time change, throughput change, new bottleneck, annual savings in EUR, and FTE impact. "
            "Uses Claude Haiku to parse the query and Claude Sonnet to model the impact with real process data. "
            "Requires ANTHROPIC_API_KEY."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "process_name": {"type": "string"},
                "what_if_query": {
                    "type": "string",
                    "description": "Natural language change description, e.g. 'What if we automated the Invoice Approval step?' or 'What if we added 2 more resources to 3-Way Match?'",
                },
            },
            "required": ["process_name", "what_if_query"],
        },
    ),
]

# ── Handlers ──────────────────────────────────────────────────────────────────

@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    return TOOLS


@server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict
) -> list[types.TextContent]:
    try:
        result = _dispatch(name, arguments)
    except Exception as e:
        result = f"Error in tool '{name}': {e}"

    return [types.TextContent(type="text", text=str(result))]


def _dispatch(name: str, args: dict) -> str:
    if name == "list_processes":
        return list_processes()
    elif name == "get_process_stats":
        return get_process_stats(args["process_name"])
    elif name == "get_bottlenecks":
        return get_bottlenecks(args["process_name"], args.get("top_n", 5))
    elif name == "get_process_variants":
        return get_process_variants(args["process_name"], args.get("top_n", 5))
    elif name == "get_activity_detail":
        return get_activity_detail(args["process_name"], args["activity_name"])
    elif name == "compare_processes":
        return compare_processes(args["process_a"], args["process_b"])
    elif name == "load_process":
        return load_process(args["name"], args["csv_path"])
    elif name == "check_conformance":
        return check_conformance(args["process_name"])
    elif name == "find_deviations":
        return find_deviations(args["process_name"])
    elif name == "simulate_process_change":
        return simulate_process_change(args["process_name"], args["what_if_query"])
    else:
        return f"Unknown tool: {name}"


# ── Startup ───────────────────────────────────────────────────────────────────

def _load_data(data_dir: str | None):
    if data_dir:
        print(f"Loading event logs from: {data_dir}", file=sys.stderr)
        registry.load_csv_directory(data_dir)
        loaded = registry.names()
        if not loaded:
            print("No valid CSV files found — falling back to sample data.", file=sys.stderr)
            registry.load_samples()
    else:
        print("Loading sample SAP event logs (P2P, O2C, H2R)…", file=sys.stderr)
        registry.load_samples()

    for name in registry.names():
        s = registry.get_stats(name)
        print(
            f"  ✓ {name}: {s.case_count} cases, "
            f"avg cycle {s.avg_cycle_time_hours/24:.1f}d, "
            f"bottleneck: {s.bottleneck_activity}",
            file=sys.stderr,
        )


async def main(data_dir: str | None = None):
    _load_data(data_dir)
    print("process-intelligence-mcp ready. Listening on stdio…", file=sys.stderr)
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="process-intelligence-mcp server")
    parser.add_argument(
        "--data",
        metavar="DIR",
        help="Directory of CSV event logs to load (default: built-in SAP samples)",
    )
    args = parser.parse_args()
    asyncio.run(main(data_dir=args.data))
