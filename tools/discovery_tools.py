"""
Discovery tools — exposed as MCP tools.
Covers: list, stats, bottlenecks, variants, activity detail, comparison.
"""
from __future__ import annotations
import json
from core.registry import registry


def list_processes() -> str:
    """List all loaded processes with key metrics."""
    processes = registry.list_processes()
    if not processes:
        return "No processes loaded. Use load_process to add an event log."
    lines = ["**Loaded Processes:**\n"]
    for p in processes:
        lines.append(
            f"- **{p['name']}** — {p['cases']} cases · "
            f"avg cycle {p['avg_cycle_days']}d · "
            f"bottleneck: {p['bottleneck']}"
        )
    return "\n".join(lines)


def get_process_stats(process_name: str) -> str:
    """Return full KPI summary for a process."""
    s = registry.get_stats(process_name)
    return json.dumps({
        "process": s.process_name,
        "cases": s.case_count,
        "activities": s.activity_count,
        "total_events": s.total_events,
        "cycle_time": {
            "avg_hours": round(s.avg_cycle_time_hours, 1),
            "avg_days": round(s.avg_cycle_time_hours / 24, 1),
            "median_days": round(s.median_cycle_time_hours / 24, 1),
            "min_days": round(s.min_cycle_time_hours / 24, 1),
            "max_days": round(s.max_cycle_time_hours / 24, 1),
        },
        "throughput_per_week": round(s.throughput_per_week, 1),
        "rework_rate_pct": round(s.rework_rate_pct, 1),
        "variant_count": s.variant_count,
        "primary_bottleneck": s.bottleneck_activity,
    }, indent=2)


def get_bottlenecks(process_name: str, top_n: int = 5) -> str:
    """Return the top N bottleneck activities ranked by average wait time."""
    s = registry.get_stats(process_name)
    sorted_acts = sorted(
        s.activity_stats.items(),
        key=lambda x: x[1].avg_duration_hours,
        reverse=True,
    )[:top_n]

    lines = [f"**Top {top_n} Bottlenecks — {process_name}**\n"]
    for rank, (act, stat) in enumerate(sorted_acts, 1):
        flag = " 🔴" if stat.is_bottleneck else ""
        rework = f" | rework in {stat.rework_count} cases" if stat.rework_count else ""
        lines.append(
            f"{rank}. **{act}**{flag}\n"
            f"   - Avg wait: {stat.avg_duration_hours:.1f}h "
            f"({stat.pct_of_cycle_time:.1f}% of total cycle time)\n"
            f"   - Max observed: {stat.max_duration_hours:.1f}h\n"
            f"   - Events: {stat.count}{rework}"
        )
    return "\n".join(lines)


def get_process_variants(process_name: str, top_n: int = 5) -> str:
    """Return the top N most common process variants (activity sequences)."""
    s = registry.get_stats(process_name)
    lines = [f"**Top {top_n} Process Variants — {process_name}**\n"]
    total = s.case_count
    for i, (variant, count) in enumerate(list(s.top_variants.items())[:top_n], 1):
        pct = count / total * 100
        short = variant if len(variant) <= 120 else variant[:117] + "…"
        lines.append(f"{i}. **{count} cases ({pct:.1f}%)** — `{short}`")
    return "\n".join(lines)


def get_activity_detail(process_name: str, activity_name: str) -> str:
    """Return detailed stats for a single activity."""
    s = registry.get_stats(process_name)
    acts = s.activity_stats

    # Fuzzy match
    match = activity_name
    if match not in acts:
        for act in acts:
            if activity_name.lower() in act.lower() or act.lower() in activity_name.lower():
                match = act
                break

    if match not in acts:
        available = ", ".join(acts.keys())
        return f"Activity '{activity_name}' not found. Available: {available}"

    stat = acts[match]
    return json.dumps({
        "activity": match,
        "process": process_name,
        "event_count": stat.count,
        "avg_duration_hours": round(stat.avg_duration_hours, 2),
        "median_duration_hours": round(stat.median_duration_hours, 2),
        "max_duration_hours": round(stat.max_duration_hours, 2),
        "std_hours": round(stat.std_hours, 2),
        "pct_of_total_cycle_time": round(stat.pct_of_cycle_time, 2),
        "is_bottleneck": stat.is_bottleneck,
        "rework_cases": stat.rework_count,
        "resources": stat.resources[:10],
    }, indent=2)


def compare_processes(process_a: str, process_b: str) -> str:
    """Side-by-side KPI comparison of two loaded processes."""
    sa = registry.get_stats(process_a)
    sb = registry.get_stats(process_b)

    def delta(a, b):
        if a == 0:
            return "n/a"
        return f"{((b - a) / a * 100):+.1f}%"

    lines = [f"**Process Comparison: {process_a} vs {process_b}**\n"]
    metrics = [
        ("Cases", sa.case_count, sb.case_count, False),
        ("Avg Cycle (days)", round(sa.avg_cycle_time_hours/24, 1), round(sb.avg_cycle_time_hours/24, 1), True),
        ("Throughput/week", round(sa.throughput_per_week, 1), round(sb.throughput_per_week, 1), False),
        ("Rework Rate %", round(sa.rework_rate_pct, 1), round(sb.rework_rate_pct, 1), True),
        ("Variants", sa.variant_count, sb.variant_count, True),
    ]
    lines.append(f"| Metric | {process_a[:20]} | {process_b[:20]} | Delta |")
    lines.append("|--------|---------|---------|-------|")
    for label, va, vb, lower_is_better in metrics:
        d = delta(va, vb)
        lines.append(f"| {label} | {va} | {vb} | {d} |")

    lines.append(f"\n**Primary Bottleneck**")
    lines.append(f"- {process_a}: **{sa.bottleneck_activity}** ({sa.activity_stats.get(sa.bottleneck_activity).avg_duration_hours:.1f}h avg)")
    lines.append(f"- {process_b}: **{sb.bottleneck_activity}** ({sb.activity_stats.get(sb.bottleneck_activity).avg_duration_hours:.1f}h avg)")

    return "\n".join(lines)


def load_process(name: str, csv_path: str) -> str:
    """Load a new event log from a CSV file path into the registry."""
    return registry.load_csv(name, csv_path)
