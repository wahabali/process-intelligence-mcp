"""
Simulation tool — wraps the LangGraph what-if simulation agent as an MCP tool.
"""
from __future__ import annotations
import json
import os
from core.registry import registry
from core.simulation_agent import run_simulation


def simulate_process_change(process_name: str, what_if_query: str) -> str:
    """
    Simulate the impact of a process change using a LangGraph AI agent.

    The agent:
    1. Parses the natural language query into a structured change spec
    2. Extracts real current metrics for the affected activity
    3. Models downstream impact using queuing theory principles
    4. Returns projected cycle time, throughput, bottleneck shift, and cost savings

    Requires ANTHROPIC_API_KEY in environment.

    Examples:
    - "What if we automated the Invoice Approval step?"
    - "What if we added 2 more resources to 3-Way Match?"
    - "What if we reduced the Goods Receipt time by 30%?"
    """
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return "ANTHROPIC_API_KEY is required for simulation. Set it in your .env file."

    stats_dict = registry.get_stats_dict(process_name)

    try:
        result = run_simulation(
            user_query=what_if_query,
            process_stats=stats_dict,
        )
    except Exception as e:
        return f"Simulation failed: {e}"

    # Format as readable markdown
    ct_change = result.cycle_time_change_pct
    ct_arrow = "↓" if ct_change < 0 else "↑"
    tp_change = (
        (result.projected_throughput_per_week - result.current_throughput_per_week)
        / max(result.current_throughput_per_week, 0.01) * 100
    )

    lines = [
        f"## What-If Simulation: {process_name}",
        f"**Scenario:** *\"{result.user_query}\"*",
        f"**Affected activity:** {result.affected_activity} · "
        f"**Change type:** `{result.change_type}` · "
        f"**Confidence:** {result.confidence_level}",
        "",
        "### Before vs. After",
        f"| Metric | Current | Projected | Change |",
        f"|--------|---------|-----------|--------|",
        f"| Avg Cycle Time | {result.current_avg_cycle_time_hours/24:.1f}d | "
        f"{result.projected_avg_cycle_time_hours/24:.1f}d | "
        f"{ct_arrow} {abs(ct_change):.1f}% |",
        f"| Throughput/week | {result.current_throughput_per_week:.1f} | "
        f"{result.projected_throughput_per_week:.1f} | "
        f"{'↑' if tp_change > 0 else '↓'} {abs(tp_change):.1f}% |",
        f"| {result.affected_activity} duration | "
        f"{result.current_activity_avg_hours:.1f}h | "
        f"{result.projected_activity_avg_hours:.1f}h | — |",
        f"| Primary bottleneck | {result.current_bottleneck} | "
        f"{result.new_bottleneck} | shifted |",
        "",
        f"### Financial Impact",
        f"- **Est. annual savings:** €{result.estimated_annual_savings_eur:,.0f}",
        f"- **FTE impact:** {result.fte_change:+.1f} FTE",
        "",
    ]

    if result.key_insights:
        lines.append("### Key Insights")
        for insight in result.key_insights:
            lines.append(f"- 💡 {insight}")
        lines.append("")

    if result.risks:
        lines.append("### Risks")
        for risk in result.risks:
            lines.append(f"- ⚠️ {risk}")
        lines.append("")

    if result.recommendation:
        lines.append("### Recommendation")
        lines.append(result.recommendation)

    if result.methodology_note:
        lines.append(f"\n*{result.methodology_note}*")

    return "\n".join(lines)
