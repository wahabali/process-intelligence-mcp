"""
Process Registry — in-memory store of loaded event logs and their computed stats.
Loaded at server startup; survives across tool calls within a session.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional
import pandas as pd

from core.discovery import analyze_event_log, ProcessStats, stats_to_dict
from data.samples import generate_p2p_log, generate_o2c_log, generate_h2r_log


class ProcessRegistry:
    """
    Holds multiple named event logs and their precomputed ProcessStats.
    Acts as the shared data layer for all MCP tools.
    """

    def __init__(self):
        self._logs: dict[str, pd.DataFrame] = {}
        self._stats: dict[str, ProcessStats] = {}

    # ── Loading ───────────────────────────────────────────────────────────────

    def load_csv(self, name: str, path: str) -> str:
        """Load an event log from a CSV file path."""
        df = pd.read_csv(path)
        self._validate(df, source=path)
        self._register(name, df)
        return f"Loaded '{name}' — {len(df):,} events, {df['case_id'].nunique()} cases"

    def load_dataframe(self, name: str, df: pd.DataFrame) -> str:
        """Load an event log from a pandas DataFrame directly."""
        self._validate(df, source=name)
        self._register(name, df)
        return f"Loaded '{name}' — {len(df):,} events, {df['case_id'].nunique()} cases"

    def load_samples(self):
        """Pre-load the three SAP-style sample datasets."""
        self._register("Purchase-to-Pay (P2P)", generate_p2p_log())
        self._register("Order-to-Cash (O2C)", generate_o2c_log())
        self._register("Hire-to-Retire (H2R)", generate_h2r_log())

    def load_csv_directory(self, directory: str):
        """Scan a directory and load all CSV files as separate processes."""
        for csv_path in Path(directory).glob("*.csv"):
            name = csv_path.stem.replace("_", " ").replace("-", " ").title()
            try:
                self.load_csv(name, str(csv_path))
            except Exception:
                pass  # skip files that don't match the event log schema

    # ── Retrieval ─────────────────────────────────────────────────────────────

    def list_processes(self) -> list[dict]:
        return [
            {
                "name": name,
                "cases": self._stats[name].case_count,
                "activities": self._stats[name].activity_count,
                "avg_cycle_days": round(self._stats[name].avg_cycle_time_hours / 24, 1),
                "bottleneck": self._stats[name].bottleneck_activity,
            }
            for name in self._logs
        ]

    def get_df(self, name: str) -> pd.DataFrame:
        self._require(name)
        return self._logs[name]

    def get_stats(self, name: str) -> ProcessStats:
        self._require(name)
        return self._stats[name]

    def get_stats_dict(self, name: str) -> dict:
        self._require(name)
        return stats_to_dict(self._stats[name])

    def names(self) -> list[str]:
        return list(self._logs.keys())

    # ── Internal ──────────────────────────────────────────────────────────────

    def _register(self, name: str, df: pd.DataFrame):
        self._logs[name] = df
        self._stats[name] = analyze_event_log(df, process_name=name)

    def _require(self, name: str):
        if name not in self._logs:
            available = ", ".join(f'"{n}"' for n in self._logs) or "none"
            raise ValueError(f"Process '{name}' not found. Available: {available}")

    @staticmethod
    def _validate(df: pd.DataFrame, source: str):
        required = {"case_id", "activity", "timestamp"}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(f"'{source}' is missing required columns: {missing}")


# Singleton — shared across all tool calls within one server session
registry = ProcessRegistry()
