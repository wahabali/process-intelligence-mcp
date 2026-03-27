"""
Conformance checking tools — the key differentiator vs. Claude + database.

Conformance checking answers: "How closely does the actual process follow
the intended/designed process?" Uses pm4py token-based replay and alignments.

Two modes:
1. Self-conformance: discover model from the data, check all cases against it
2. Reference conformance: check against a provided BPMN/Petri net model
"""
from __future__ import annotations
import json
from core.registry import registry


def check_conformance(process_name: str) -> str:
    """
    Run conformance checking on a process.

    Discovers the normative process model using the Inductive Miner,
    then replays all cases against it using token-based replay.

    Returns fitness score, precision, and a breakdown of non-conforming cases.
    """
    try:
        import pm4py
        from pm4py.algo.conformance.tokenreplay import algorithm as token_replay
    except ImportError:
        return "pm4py is required for conformance checking. Run: pip install pm4py"

    df = registry.get_df(process_name)
    stats = registry.get_stats(process_name)

    try:
        log = pm4py.format_dataframe(
            df.copy(),
            case_id="case_id",
            activity_key="activity",
            timestamp_key="timestamp",
        )

        # Discover normative model via Inductive Miner
        net, im, fm = pm4py.discover_petri_net_inductive(log)

        # Token-based replay
        replayed_traces = token_replay.apply(log, net, im, fm)

        # Aggregate fitness
        fitness_result = pm4py.fitness_token_based_replay(log, net, im, fm)
        avg_fitness = fitness_result.get("average_trace_fitness", 0)
        perc_fit = fitness_result.get("perc_fit_traces", 0)

        # Precision
        try:
            precision = pm4py.precision_token_based_replay(log, net, im, fm)
        except Exception:
            precision = None

        # Non-conforming cases: traces that are not fit
        non_conforming = []
        for trace in replayed_traces:
            if not trace.get("trace_is_fit", True):
                missing = trace.get("missing_tokens", 0)
                remaining = trace.get("remaining_tokens", 0)
                non_conforming.append({
                    "case_id": str(trace.get("trace_is_fit", "")),
                    "missing_tokens": missing,
                    "remaining_tokens": remaining,
                })

        # Summarise deviating activities
        df_sorted = df.copy().sort_values(["case_id", "timestamp"])
        df_sorted["next_activity"] = df_sorted.groupby("case_id")["activity"].shift(-1)

        result = {
            "process": process_name,
            "model": "Inductive Miner (normative model discovered from data)",
            "cases_analysed": stats.case_count,
            "fitness": {
                "average_trace_fitness": round(avg_fitness, 4),
                "percent_fitting_traces": round(perc_fit, 2),
                "interpretation": _interpret_fitness(avg_fitness),
            },
            "precision": round(precision, 4) if precision is not None else "unavailable",
            "non_conforming_cases": len(non_conforming),
            "conforming_cases": stats.case_count - len(non_conforming),
            "rework_cases": int(stats.case_count * stats.rework_rate_pct / 100),
            "top_deviating_activities": _find_deviating_activities(df, stats),
            "recommendation": _conformance_recommendation(avg_fitness, stats.rework_rate_pct),
        }
        return json.dumps(result, indent=2)

    except Exception as e:
        return f"Conformance check failed: {e}"


def get_fitness_score(process_name: str) -> str:
    """
    Quick fitness score only — faster than full conformance check.
    Returns a single number: how well cases follow the discovered model (0–1).
    """
    try:
        import pm4py
    except ImportError:
        return "pm4py is required. Run: pip install pm4py"

    df = registry.get_df(process_name)
    try:
        log = pm4py.format_dataframe(
            df.copy(),
            case_id="case_id",
            activity_key="activity",
            timestamp_key="timestamp",
        )
        net, im, fm = pm4py.discover_petri_net_inductive(log)
        fitness = pm4py.fitness_token_based_replay(log, net, im, fm)
        score = fitness.get("average_trace_fitness", 0)
        pct = fitness.get("perc_fit_traces", 0)
        return (
            f"**Fitness Score — {process_name}**\n\n"
            f"- Average trace fitness: **{score:.3f}** ({score*100:.1f}%)\n"
            f"- Fully conforming traces: **{pct:.1f}%**\n"
            f"- Interpretation: {_interpret_fitness(score)}"
        )
    except Exception as e:
        return f"Error: {e}"


def find_deviations(process_name: str) -> str:
    """
    Identify which activities are most often involved in process deviations.
    Deviations = rework loops, skipped steps, unusual orderings.
    """
    stats = registry.get_stats(process_name)
    df = registry.get_df(process_name)

    deviations = _find_deviating_activities(df, stats)

    lines = [f"**Process Deviations — {process_name}**\n"]
    lines.append(f"Overall rework rate: **{stats.rework_rate_pct:.1f}%** of cases\n")

    if deviations:
        lines.append("**Activities most often repeated (rework loops):**")
        for d in deviations:
            lines.append(
                f"- **{d['activity']}** — repeated in {d['cases_with_rework']} cases "
                f"({d['rework_pct']:.1f}%), avg {d['avg_extra_occurrences']:.1f} extra times"
            )
    else:
        lines.append("No significant rework loops detected.")

    # Unusual orderings: activities that sometimes appear in unexpected positions
    df_sorted = df.copy().sort_values(["case_id", "timestamp"])
    df_sorted["pos"] = df_sorted.groupby("case_id").cumcount()
    expected_pos = df_sorted.groupby("activity")["pos"].median()
    actual_pos = df_sorted.groupby("activity")["pos"].mean()
    pos_variance = df_sorted.groupby("activity")["pos"].std().fillna(0)

    high_variance = pos_variance[pos_variance > 2].sort_values(ascending=False).head(3)
    if not high_variance.empty:
        lines.append("\n**Activities with high position variance (appear at different points):**")
        for act, var in high_variance.items():
            lines.append(f"- **{act}** — std dev of position: {var:.1f} steps")

    return "\n".join(lines)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _find_deviating_activities(df, stats) -> list[dict]:
    """Find activities that appear more than once in individual cases."""
    act_counts = df.groupby(["case_id", "activity"]).size().reset_index(name="cnt")
    rework = act_counts[act_counts["cnt"] > 1]

    result = []
    for act, grp in rework.groupby("activity"):
        n_cases = len(grp)
        avg_extra = (grp["cnt"] - 1).mean()
        result.append({
            "activity": act,
            "cases_with_rework": n_cases,
            "rework_pct": round(n_cases / stats.case_count * 100, 1),
            "avg_extra_occurrences": round(avg_extra, 2),
        })

    return sorted(result, key=lambda x: x["cases_with_rework"], reverse=True)


def _interpret_fitness(score: float) -> str:
    if score >= 0.95:
        return "Excellent — process is highly standardised, very few deviations"
    elif score >= 0.85:
        return "Good — minor deviations, process is mostly followed as designed"
    elif score >= 0.70:
        return "Moderate — significant deviations present, process redesign recommended"
    elif score >= 0.50:
        return "Poor — process is frequently not followed, high variability"
    else:
        return "Critical — actual process bears little resemblance to intended design"


def _conformance_recommendation(fitness: float, rework_rate: float) -> str:
    if fitness >= 0.90 and rework_rate < 10:
        return "Process is well-controlled. Focus on cycle time reduction rather than standardisation."
    elif rework_rate > 20:
        return f"Rework rate of {rework_rate:.1f}% is high. Prioritise root cause analysis on rework loops — each loop adds cost and delay."
    elif fitness < 0.80:
        return "Low fitness indicates the designed process is not being followed. Recommend a process audit to understand why deviations occur before automating."
    else:
        return "Moderate fitness. Address the top deviating activities first for the highest conformance improvement ROI."
