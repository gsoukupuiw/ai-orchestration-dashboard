#!/usr/bin/env python3
# =============================================================================
# File: dashboard.py
# Purpose: Real-time monitoring dashboard for the AI orchestration platform.
# Responsibilities: Ingest metrics from orchestration services and Prometheus,
#   retain a 24-hour history, and render interactive visual analytics that
#   surface health, performance, cost, and reliability indicators to operators.
# Key Dependencies: Streamlit for UI composition, Plotly for charts, Requests
#   for HTTP ingestion, Pandas for tabular transformations, and local Prometheus
#   endpoints (http://localhost:9090, http://localhost:9091) plus the integration
#   metrics service at http://localhost:8080/metrics.
# Interfaces: Provides an HTTP interface on http://localhost:8501 via Streamlit.
#   Consumes Prometheus HTTP APIs (/api/v1/query) and an orchestration metrics
#   JSON endpoint. Exposes CSV and JSON export downloads for historical data.
# Invariants: Historical buffers are truncated to a rolling 24-hour window;
#   numeric metrics are coerced to floating-point values; missing data never
#   blocks rendering and instead surfaces operator warnings.
# Assumptions: Prometheus metrics follow the documented naming conventions and
#   expose an "agent" label. The integration metrics endpoint includes health
#   scores, sandbox counts, task history, and budget spend when available.
# Known Limitations: UI fidelity depends on upstream metric availability;
#   exported datasets are generated on-demand and may be large if traffic is
#   high; drill-down granularity follows provided labels without additional
#   enrichment. This module does not enforce authentication or TLS.
# =============================================================================
"""Streamlit monitoring dashboard for the AI orchestration platform.

The dashboard auto-refreshes every five seconds, persists metrics for twenty-four
hours in session memory, and offers multiple interactive visualizations including
latency timelines, resource gauges, cost distributions, and error heat maps. All
sections are responsive to mobile viewports and provide export utilities for
operators who require downstream analysis.
"""

from __future__ import annotations

import json
import logging
import math
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from io import StringIO
from typing import Any, Dict, Iterable, List, Optional, Tuple

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
from streamlit.errors import StreamlitAPIException

# -----------------------------------------------------------------------------
# Configuration constants
# -----------------------------------------------------------------------------
PROMETHEUS_ENDPOINTS: Tuple[str, ...] = (
    "http://localhost:9090",
    "http://localhost:9091",
)
SYSTEM_METRICS_URL = "http://localhost:8080/metrics"
PROM_QUERY_TIMEOUT_SECONDS = 2.0
REFRESH_INTERVAL_MS = 5_000
HISTORY_WINDOW = timedelta(hours=24)
DAILY_BUDGET_LIMIT_USD = 50.0

PCT_THRESHOLD_WARNING = 85.0
PCT_THRESHOLD_CRITICAL = 95.0

PROM_QUERIES = {
    "tokens_realtime": "sum(increase(agent_token_usage_total[5m])) by (agent)",
    "tokens_cumulative": "sum(agent_token_usage_total) by (agent)",
    "cost_realtime": "sum(increase(agent_cost_dollars_total[5m])) by (agent)",
    "cost_cumulative": "sum(agent_cost_dollars_total) by (agent)",
    "tasks_success": "sum(increase(agent_tasks_total{status=\"success\"}[5m]))",
    "tasks_failure": "sum(increase(agent_tasks_total{status=\"failure\"}[5m]))",
    "latency_p95": (
        "histogram_quantile(0.95, sum(rate(agent_latency_bucket[5m]))"
        " by (agent, le))"
    ),
    "cpu_util": (
        "(1 - avg(rate(node_cpu_seconds_total{mode=\"idle\"}[5m]))) * 100"
    ),
    "memory_util": (
        "avg( (node_memory_Active_bytes / node_memory_MemTotal_bytes) * 100 )"
    ),
    "gpu_util": "avg(gpu_utilization_ratio * 100)",
    "sandbox_count": "sum(sandbox_active_containers)",
    "errors_rate": "sum(rate(service_errors_total[5m])) by (service, error_type)",
}

# -----------------------------------------------------------------------------
# Logging setup
# -----------------------------------------------------------------------------
LOGGER = logging.getLogger("monitoring_dashboard")
if not LOGGER.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler.setFormatter(formatter)
    LOGGER.addHandler(handler)
LOGGER.setLevel(logging.INFO)

# -----------------------------------------------------------------------------
# Helper data structures
# -----------------------------------------------------------------------------
@dataclass
class MetricRecord:
    """Represents a single metric observation used for historical export."""

    timestamp: datetime
    metric: str
    value: float
    dimension: Optional[str] = None
    detail: Optional[str] = None


# -----------------------------------------------------------------------------
# Utility functions for metric ingestion and normalization
# -----------------------------------------------------------------------------
def _coerce_float(value: Any) -> float:
    """Convert arbitrary values to float, returning NaN on failure."""

    try:
        if value is None:
            return float("nan")
        if isinstance(value, (int, float)):
            return float(value)
        return float(str(value))
    except (ValueError, TypeError):
        return float("nan")


def _utc_now() -> datetime:
    """Return the current UTC timestamp with timezone awareness."""

    return datetime.now(timezone.utc)


def _prune_history(history: Dict[str, List[MetricRecord]], cutoff: datetime) -> None:
    """Remove historical entries older than the cutoff timestamp."""

    for key, records in history.items():
        history[key] = [record for record in records if record.timestamp >= cutoff]
        LOGGER.debug("History size for %s after pruning: %d", key, len(history[key]))


def _ensure_session_state() -> None:
    """Initialize Streamlit session state containers when absent."""

    if "metric_history" not in st.session_state:
        st.session_state["metric_history"] = defaultdict(list)
    if "latest_payload" not in st.session_state:
        st.session_state["latest_payload"] = {}
    if "last_refresh" not in st.session_state:
        st.session_state["last_refresh"] = None
    if "last_errors" not in st.session_state:
        st.session_state["last_errors"] = []


def _prometheus_query(session: requests.Session, query: str) -> Optional[List[Dict[str, Any]]]:
    """Execute a Prometheus instant query with automatic endpoint failover."""

    for endpoint in PROMETHEUS_ENDPOINTS:
        url = f"{endpoint}/api/v1/query"
        try:
            response = session.get(
                url,
                params={"query": query},
                timeout=PROM_QUERY_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            payload = response.json()
            if payload.get("status") == "success":
                return payload.get("data", {}).get("result", [])
            LOGGER.warning("Prometheus query returned non-success status from %s", endpoint)
        except requests.RequestException as exc:
            LOGGER.debug("Prometheus query to %s failed: %s", endpoint, exc)
            continue
    return None


def _extract_vector_results(
    prom_result: Optional[List[Dict[str, Any]]],
    default_dimension: str = "unknown",
) -> List[Dict[str, Any]]:
    """Normalize Prometheus vector results into dimension-value dictionaries."""

    if not prom_result:
        return []

    normalized: List[Dict[str, Any]] = []
    for sample in prom_result:
        metric_labels = sample.get("metric", {})
        dimension = metric_labels.get("agent") or metric_labels.get("service") or default_dimension
        value_field = sample.get("value")
        if not value_field or len(value_field) < 2:
            continue
        value = _coerce_float(value_field[1])
        detail = metric_labels.get("error_type")
        normalized.append({
            "dimension": dimension,
            "value": value,
            "detail": detail,
            "labels": metric_labels,
        })
    return normalized


def _capture_records(
    history: Dict[str, List[MetricRecord]],
    metric_name: str,
    timestamp: datetime,
    records: Iterable[Dict[str, Any]],
) -> None:
    """Persist metric observations into session history buffers."""

    for record in records:
        history[metric_name].append(
            MetricRecord(
                timestamp=timestamp,
                metric=metric_name,
                value=_coerce_float(record.get("value")),
                dimension=record.get("dimension"),
                detail=record.get("detail"),
            )
        )


def _safe_mean(values: Iterable[float]) -> float:
    """Compute the mean while ignoring NaN values."""

    finite_values = [value for value in values if not math.isnan(value)]
    if not finite_values:
        return float("nan")
    return sum(finite_values) / len(finite_values)


def _sum_vector_values(result: Optional[List[Dict[str, Any]]]) -> float:
    """Aggregate scalar Prometheus vector results by summing values."""

    if not result:
        return float("nan")
    values = []
    for sample in result:
        value_field = sample.get("value")
        if not value_field or len(value_field) < 2:
            continue
        values.append(_coerce_float(value_field[1]))
    return sum(value for value in values if not math.isnan(value)) if values else float("nan")


def _first_vector_value(result: Optional[List[Dict[str, Any]]]) -> float:
    """Return the first scalar value from a Prometheus vector result."""

    if not result:
        return float("nan")
    for sample in result:
        value_field = sample.get("value")
        if value_field and len(value_field) >= 2:
            return _coerce_float(value_field[1])
    return float("nan")


def _has_valid_measurements(series: Iterable[Dict[str, Any]]) -> bool:
    """Return True when a metric series contains at least one finite value."""

    for entry in series:
        if not math.isnan(_coerce_float(entry.get("value"))):
            return True
    return False


def _should_use_sample_data(
    metric_series: Iterable[List[Dict[str, Any]]],
    resource_values: Iterable[float],
    health_value: float,
    budget_value: float,
    sandbox_value: float,
    recent_tasks: List[Dict[str, Any]],
) -> bool:
    """Decide whether synthetic telemetry should backfill missing sources."""

    metrics_present = any(_has_valid_measurements(series) for series in metric_series)
    resources_present = any(not math.isnan(value) for value in resource_values)
    system_present = (
        not math.isnan(health_value)
        or not math.isnan(budget_value)
        or not math.isnan(sandbox_value)
        or bool(recent_tasks)
    )
    return not (metrics_present or resources_present or system_present)


def _generate_sample_payload(seed: datetime) -> Dict[str, Any]:
    """Produce deterministic synthetic telemetry for demo and offline modes."""

    agents = ("planner", "executor", "reviewer")
    services = ("orchestrator-api", "knowledge-base", "vector-service")
    error_types = ("timeout", "validation", "upstream")

    epoch_minutes = int(seed.timestamp() // 60)
    phase = epoch_minutes / 6.0

    tokens_realtime: List[Dict[str, Any]] = []
    tokens_cumulative: List[Dict[str, Any]] = []
    cost_realtime: List[Dict[str, Any]] = []
    cost_cumulative: List[Dict[str, Any]] = []
    latency_p95: List[Dict[str, Any]] = []

    for index, agent in enumerate(agents):
        rt_base = 420 + (index * 55)
        rt_value = max(0.0, rt_base + 60.0 * math.sin(phase + index))
        cumulative_value = rt_value * (60 + index * 10)
        cost_rt = rt_value * 0.0008
        cost_total = cumulative_value * 0.0008 + 12.0 * index
        latency_value = 140.0 + 20.0 * index + 15.0 * abs(math.sin(phase + index / 2))

        tokens_realtime.append({"dimension": agent, "value": round(rt_value, 2)})
        tokens_cumulative.append({"dimension": agent, "value": round(cumulative_value, 2)})
        cost_realtime.append({"dimension": agent, "value": round(cost_rt, 4)})
        cost_cumulative.append({"dimension": agent, "value": round(cost_total, 2)})
        latency_p95.append({"dimension": agent, "value": round(latency_value, 2)})

    errors_rate: List[Dict[str, Any]] = []
    for service_index, service in enumerate(services):
        for error_index, error_type in enumerate(error_types):
            magnitude = 0.02 * (service_index + 1) * (1 + 0.3 * error_index)
            jitter = 0.01 * abs(math.sin(phase + service_index + error_index))
            errors_rate.append(
                {
                    "dimension": service,
                    "detail": error_type,
                    "value": round(magnitude + jitter, 4),
                }
            )

    cpu_util = min(100.0, max(20.0, 63.0 + 15.0 * math.sin(phase)))
    memory_util = min(100.0, max(30.0, 58.0 + 12.0 * math.cos(phase / 1.5)))
    gpu_util = min(100.0, max(10.0, 35.0 + 18.0 * abs(math.sin(phase / 2.0))))

    sandbox_count = 4 + (epoch_minutes % 3)
    health_score = min(100.0, max(40.0, 82.0 + 8.0 * math.cos(phase / 2.0)))
    budget_spent = min(DAILY_BUDGET_LIMIT_USD, round(24.0 + 6.5 * abs(math.sin(phase)), 2))
    tasks_success = 48.0 + 6.0 * math.sin(phase)
    tasks_failure = max(1.0, 4.0 + 1.5 * abs(math.cos(phase)))

    recent_tasks: List[Dict[str, Any]] = []
    for task_offset in range(5):
        agent = agents[task_offset % len(agents)]
        status = "success" if task_offset != len(agents) - 1 else "failure"
        recent_tasks.append(
            {
                "task_id": f"SAMPLE-{epoch_minutes}-{task_offset}",
                "agent": agent,
                "status": status,
                "started_at": (seed - timedelta(minutes=task_offset * 3)).isoformat(),
                "duration_ms": 1200 + task_offset * 140,
                "cost_usd": round(0.08 + task_offset * 0.01, 3),
            }
        )

    return {
        "tokens_realtime": tokens_realtime,
        "tokens_cumulative": tokens_cumulative,
        "cost_realtime": cost_realtime,
        "cost_cumulative": cost_cumulative,
        "latency_p95": latency_p95,
        "errors_rate": errors_rate,
        "resources": {
            "cpu": round(cpu_util, 2),
            "memory": round(memory_util, 2),
            "gpu": round(gpu_util, 2),
        },
        "sandbox_count": float(sandbox_count),
        "health_score": round(health_score, 2),
        "budget_spent": budget_spent,
        "tasks_success": round(tasks_success, 2),
        "tasks_failure": round(tasks_failure, 2),
        "recent_tasks": recent_tasks,
    }


# -----------------------------------------------------------------------------
# Metrics ingestion orchestrator
# -----------------------------------------------------------------------------
def fetch_metrics() -> Dict[str, Any]:
    """Fetch metrics from Prometheus and the system endpoint, updating history."""

    _ensure_session_state()
    timestamp = _utc_now()
    history: Dict[str, List[MetricRecord]] = st.session_state["metric_history"]
    issues: List[str] = []

    session = requests.Session()
    prom_cache: Dict[str, Optional[List[Dict[str, Any]]]] = {}

    # Execute all Prometheus queries defined in PROM_QUERIES
    for key, query in PROM_QUERIES.items():
        prom_cache[key] = _prometheus_query(session, query)
        if prom_cache[key] is None:
            issues.append(f"Prometheus query failed: {key}")

    # Normalize specific metric categories
    tokens_realtime = _extract_vector_results(prom_cache.get("tokens_realtime"))
    tokens_cumulative = _extract_vector_results(prom_cache.get("tokens_cumulative"))
    cost_realtime = _extract_vector_results(prom_cache.get("cost_realtime"))
    cost_cumulative = _extract_vector_results(prom_cache.get("cost_cumulative"))
    latency_p95 = _extract_vector_results(prom_cache.get("latency_p95"))
    errors_rate = _extract_vector_results(prom_cache.get("errors_rate"))

    sandbox_count_value = _sum_vector_values(prom_cache.get("sandbox_count"))

    cpu_util_value = _first_vector_value(prom_cache.get("cpu_util"))
    memory_util_value = _first_vector_value(prom_cache.get("memory_util"))
    gpu_util_value = _first_vector_value(prom_cache.get("gpu_util"))

    tasks_success_result = prom_cache.get("tasks_success") or []
    tasks_failure_result = prom_cache.get("tasks_failure") or []
    tasks_success_value = _safe_mean(
        [_coerce_float(entry.get("value", [None, None])[1]) for entry in tasks_success_result]
    )
    tasks_failure_value = _safe_mean(
        [_coerce_float(entry.get("value", [None, None])[1]) for entry in tasks_failure_result]
    )

    # Fetch system metrics JSON payload
    system_payload: Dict[str, Any] = {}
    try:
        response = session.get(SYSTEM_METRICS_URL, timeout=2.0)
        response.raise_for_status()
        system_payload = response.json()
    except requests.RequestException as exc:
        issues.append(f"System metrics endpoint unreachable: {exc}")

    health_score_value = _coerce_float(system_payload.get("system_health_score"))
    sandbox_count_value = (
        _coerce_float(system_payload.get("active_sandbox_containers"))
        if not math.isnan(_coerce_float(system_payload.get("active_sandbox_containers")))
        else sandbox_count_value
    )
    budget_spent_value = _coerce_float(system_payload.get("daily_budget_spent"))

    recent_tasks = system_payload.get("recent_tasks", [])

    use_sample = _should_use_sample_data(
        [
            tokens_realtime,
            tokens_cumulative,
            cost_realtime,
            cost_cumulative,
            latency_p95,
            errors_rate,
        ],
        [cpu_util_value, memory_util_value, gpu_util_value],
        health_score_value,
        budget_spent_value,
        sandbox_count_value,
        recent_tasks,
    )

    if use_sample:
        sample = _generate_sample_payload(timestamp)
        tokens_realtime = sample["tokens_realtime"]
        tokens_cumulative = sample["tokens_cumulative"]
        cost_realtime = sample["cost_realtime"]
        cost_cumulative = sample["cost_cumulative"]
        latency_p95 = sample["latency_p95"]
        errors_rate = sample["errors_rate"]
        cpu_util_value = sample["resources"]["cpu"]
        memory_util_value = sample["resources"]["memory"]
        gpu_util_value = sample["resources"]["gpu"]
        sandbox_count_value = sample["sandbox_count"]
        health_score_value = sample["health_score"]
        budget_spent_value = sample["budget_spent"]
        tasks_success_value = sample["tasks_success"]
        tasks_failure_value = sample["tasks_failure"]
        recent_tasks = sample["recent_tasks"]
        issues.append("Synthetic sample telemetry is displayed because live metrics sources are unavailable.")

    # Capture finalized observations
    _capture_records(history, "tokens_realtime", timestamp, tokens_realtime)
    _capture_records(history, "tokens_cumulative", timestamp, tokens_cumulative)
    _capture_records(history, "cost_realtime", timestamp, cost_realtime)
    _capture_records(history, "cost_cumulative", timestamp, cost_cumulative)
    _capture_records(history, "latency_p95", timestamp, latency_p95)
    _capture_records(history, "errors_rate", timestamp, errors_rate)
    _capture_records(
        history,
        "tasks_outcomes",
        timestamp,
        [
            {"dimension": "success", "value": tasks_success_value},
            {"dimension": "failure", "value": tasks_failure_value},
        ],
    )
    _capture_records(
        history,
        "resources",
        timestamp,
        [
            {"dimension": "cpu", "value": cpu_util_value},
            {"dimension": "memory", "value": memory_util_value},
            {"dimension": "gpu", "value": gpu_util_value},
        ],
    )
    _capture_records(
        history,
        "sandbox_count",
        timestamp,
        [{"dimension": "sandbox", "value": sandbox_count_value}],
    )
    _capture_records(
        history,
        "health_score",
        timestamp,
        [{"dimension": "health", "value": health_score_value}],
    )
    _capture_records(
        history,
        "daily_budget",
        timestamp,
        [{"dimension": "spent", "value": budget_spent_value}],
    )

    if recent_tasks:
        for task in recent_tasks:
            _capture_records(
                history,
                "recent_tasks",
                timestamp,
                [
                    {
                        "dimension": str(task.get("task_id", "unknown")),
                        "value": 1.0,
                        "detail": json.dumps(task),
                    }
                ],
            )

    _prune_history(history, timestamp - HISTORY_WINDOW)

    st.session_state["last_refresh"] = timestamp
    st.session_state["last_errors"] = issues
    st.session_state["latest_payload"] = {
        "health_score": health_score_value,
        "sandbox_count": sandbox_count_value,
        "budget_spent": budget_spent_value,
        "recent_tasks": recent_tasks,
        "tokens_realtime": tokens_realtime,
        "tokens_cumulative": tokens_cumulative,
        "cost_realtime": cost_realtime,
        "cost_cumulative": cost_cumulative,
        "latency_p95": latency_p95,
        "errors_rate": errors_rate,
        "resources": {
            "cpu": cpu_util_value,
            "memory": memory_util_value,
            "gpu": gpu_util_value,
        },
        "tasks_success": tasks_success_value,
        "tasks_failure": tasks_failure_value,
        "sample_mode": use_sample,
    }

    return st.session_state["latest_payload"]


# -----------------------------------------------------------------------------
# Data transformation helpers for visualization
# -----------------------------------------------------------------------------
def _history_frame(metric_name: str) -> pd.DataFrame:
    """Return a long-form DataFrame for a given metric history buffer."""

    history: Dict[str, List[MetricRecord]] = st.session_state["metric_history"]
    records = history.get(metric_name, [])
    if not records:
        return pd.DataFrame(columns=["timestamp", "metric", "dimension", "detail", "value"])
    data = {
        "timestamp": [record.timestamp for record in records],
        "metric": [record.metric for record in records],
        "dimension": [record.dimension for record in records],
        "detail": [record.detail for record in records],
        "value": [record.value for record in records],
    }
    frame = pd.DataFrame(data)
    frame.sort_values("timestamp", inplace=True)
    return frame


def _history_frame_with_window(metric_name: str, window_hours: Optional[int]) -> pd.DataFrame:
    frame = _history_frame(metric_name)
    if frame.empty or window_hours is None:
        return frame
    cutoff = _utc_now() - timedelta(hours=window_hours)
    return frame[frame["timestamp"] >= cutoff]


def _latest_frame(metric_name: str, window_hours: Optional[int] = None) -> pd.DataFrame:
    """Return the latest snapshot for each dimension of a metric."""

    history_frame = _history_frame_with_window(metric_name, window_hours)
    if history_frame.empty:
        return history_frame
    latest_indices = history_frame.groupby("dimension")["timestamp"].idxmax()
    return history_frame.loc[latest_indices].set_index("dimension")


def _budget_percentage(spent: float) -> float:
    """Compute budget consumption percentage relative to the limit."""

    if math.isnan(spent) or DAILY_BUDGET_LIMIT_USD <= 0:
        return float("nan")
    return max(0.0, min(100.0, (spent / DAILY_BUDGET_LIMIT_USD) * 100.0))


def _projected_daily_spend(window_hours: int) -> float:
    """Project daily spend based on average cost accrual in the window."""

    if window_hours <= 0:
        return float("nan")
    frame = _history_frame_with_window("cost_realtime", window_hours)
    if frame.empty:
        return float("nan")
    per_interval = (
        frame.assign(value=frame["value"].apply(_coerce_float))
        .groupby("timestamp")["value"]
        .sum()
    )
    per_interval = per_interval[~per_interval.isna()]
    if per_interval.empty:
        return float("nan")
    average_interval_cost = per_interval.mean()
    intervals_per_day = (24 * 60) / 5  # 5-minute windows from Prometheus queries
    return round(average_interval_cost * intervals_per_day, 2)


def _success_failure_summary(window_hours: int) -> Tuple[float, float, float]:
    """Return total successes, failures, and success percentage for the window."""

    if window_hours <= 0:
        return float("nan"), float("nan"), float("nan")
    frame = _history_frame_with_window("tasks_outcomes", window_hours)
    if frame.empty:
        return float("nan"), float("nan"), float("nan")
    totals = (
        frame.assign(value=frame["value"].apply(_coerce_float))
        .groupby("dimension")["value"]
        .sum()
    )
    success_total = float(totals.get("success", 0.0))
    failure_total = float(totals.get("failure", 0.0))
    combined = success_total + failure_total
    success_rate = float("nan") if combined <= 0 else (success_total / combined) * 100.0
    return success_total, failure_total, success_rate


# -----------------------------------------------------------------------------
# Visualization builders
# -----------------------------------------------------------------------------
def _render_gauge(label: str, value: float, suffix: str = "%", threshold: float = PCT_THRESHOLD_WARNING) -> None:
    """Render a gauge chart using Plotly with threshold annotations."""

    if math.isnan(value):
        st.caption(f"{label}: data unavailable")
        return

    value = max(0.0, min(100.0, value))
    color = "#1f77b4"
    if value >= PCT_THRESHOLD_CRITICAL:
        color = "#d62728"
    elif value >= threshold:
        color = "#ff7f0e"

    figure = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=value,
            number={"suffix": suffix},
            title={"text": label},
            gauge={
                "axis": {"range": [None, 100]},
                "bar": {"color": color},
                "threshold": {
                    "line": {"color": "#d62728", "width": 4},
                    "thickness": 0.75,
                    "value": PCT_THRESHOLD_CRITICAL,
                },
            },
        )
    )
    figure.update_layout(margin=dict(l=20, r=20, t=60, b=20), height=250)
    st.plotly_chart(figure, use_container_width=True, config={"displayModeBar": False})


def _render_latency_timeseries(window_hours: int) -> None:
    frame = _history_frame_with_window("latency_p95", window_hours)
    if frame.empty:
        st.info("Latency data is not yet available.")
        return
    figure = px.line(
        frame,
        x="timestamp",
        y="value",
        color="dimension",
        labels={"value": "Latency (ms)", "timestamp": "Time", "dimension": "Agent"},
        title="P95 Latency per Agent",
    )
    figure.update_layout(margin=dict(l=20, r=20, t=60, b=20), height=360)
    st.plotly_chart(figure, use_container_width=True)


def _render_cost_pie(window_hours: int) -> None:
    frame = _latest_frame("cost_cumulative", window_hours)
    if frame.empty:
        st.info("Cost data is not yet available.")
        return
    frame = frame.reset_index()
    figure = px.pie(
        frame,
        names="dimension",
        values="value",
        title="Cost Distribution by Agent (Cumulative)",
        hole=0.35,
    )
    figure.update_layout(margin=dict(l=20, r=20, t=40, b=20))
    st.plotly_chart(figure, use_container_width=True)


def _render_task_outcomes(window_hours: int) -> None:
    frame = _history_frame_with_window("tasks_outcomes", window_hours)
    if frame.empty:
        st.info("Task outcome metrics are not yet available.")
        return
    figure = px.area(
        frame,
        x="timestamp",
        y="value",
        color="dimension",
        labels={"value": "Tasks per 5m", "timestamp": "Time", "dimension": "Outcome"},
        title="Task Success vs Failure Trend",
    )
    figure.update_layout(margin=dict(l=20, r=20, t=60, b=20), height=360, yaxis_title="Tasks")
    st.plotly_chart(figure, use_container_width=True)


def _render_error_heatmap(window_hours: int, selected_service: Optional[str] = None) -> None:
    frame = _history_frame_with_window("errors_rate", window_hours)
    if frame.empty:
        st.info("Error rate metrics are not yet available.")
        return
    if selected_service:
        frame = frame[frame["dimension"] == selected_service]
    pivot = (
        frame.assign(detail=frame["detail"].fillna("unknown"))
        .groupby(["dimension", "detail"])["value"]
        .mean()
        .reset_index()
    )
    if pivot.empty:
        st.info("No error records for the selected service.")
        return
    figure = px.density_heatmap(
        pivot,
        x="detail",
        y="dimension",
        z="value",
        color_continuous_scale="RdYlGn_r",
        labels={"detail": "Error Type", "dimension": "Service", "value": "Rate"},
        title="Error Rate Heat Map",
    )
    figure.update_layout(margin=dict(l=20, r=20, t=60, b=20), height=360)
    st.plotly_chart(figure, use_container_width=True)


def _render_resource_trends(window_hours: int) -> None:
    frame = _history_frame_with_window("resources", window_hours)
    if frame.empty:
        st.info("Resource utilization data is not yet available.")
        return
    figure = px.line(
        frame,
        x="timestamp",
        y="value",
        color="dimension",
        labels={"value": "Utilization (%)", "timestamp": "Time", "dimension": "Resource"},
        title="Resource Utilization Trend",
    )
    figure.update_layout(margin=dict(l=20, r=20, t=60, b=20), height=360)
    st.plotly_chart(figure, use_container_width=True)


def _render_token_cost_tables(payload: Dict[str, Any]) -> None:
    realtime = payload.get("tokens_realtime", [])
    cumulative = payload.get("tokens_cumulative", [])
    cost_cumulative = payload.get("cost_cumulative", [])
    cost_realtime = payload.get("cost_realtime", [])

    realtime_frame = pd.DataFrame(realtime)
    cumulative_frame = pd.DataFrame(cumulative)
    cost_frame = pd.DataFrame(cost_cumulative)
    cost_realtime_frame = pd.DataFrame(cost_realtime)

    cols = st.columns(2)
    with cols[0]:
        if realtime_frame.empty:
            st.caption("Real-time token usage unavailable.")
        else:
            st.dataframe(
                realtime_frame.rename(columns={"dimension": "Agent", "value": "Tokens (5m)"})[
                    ["Agent", "Tokens (5m)"]
                ],
                use_container_width=True,
            )

    with cols[1]:
        if cumulative_frame.empty:
            st.caption("Cumulative token usage unavailable.")
        else:
            st.dataframe(
                cumulative_frame.rename(columns={"dimension": "Agent", "value": "Tokens (Total)"})[
                    ["Agent", "Tokens (Total)"]
                ],
                use_container_width=True,
            )

    cost_cols = st.columns(2)
    with cost_cols[0]:
        if cost_realtime_frame.empty:
            st.caption("Real-time cost data unavailable.")
        else:
            st.dataframe(
                cost_realtime_frame.rename(columns={"dimension": "Agent", "value": "Cost (5m, USD)"})[
                    ["Agent", "Cost (5m, USD)"]
                ],
                use_container_width=True,
            )
    with cost_cols[1]:
        if cost_frame.empty:
            st.caption("Cumulative cost data unavailable.")
        else:
            st.dataframe(
                cost_frame.rename(columns={"dimension": "Agent", "value": "Cost (USD)"})[
                    ["Agent", "Cost (USD)"]
                ],
                use_container_width=True,
            )


def _render_recent_tasks_table(recent_tasks: List[Dict[str, Any]]) -> None:
    if not recent_tasks:
        st.caption("No recent tasks reported.")
        return
    table_frame = pd.DataFrame(recent_tasks)
    st.dataframe(table_frame, use_container_width=True)


# -----------------------------------------------------------------------------
# Export utilities
# -----------------------------------------------------------------------------
def _build_export_dataset() -> pd.DataFrame:
    history: Dict[str, List[MetricRecord]] = st.session_state["metric_history"]
    rows: List[Dict[str, Any]] = []
    for metric_name, records in history.items():
        for record in records:
            rows.append(
                {
                    "timestamp": record.timestamp.isoformat(),
                    "metric": metric_name,
                    "dimension": record.dimension,
                    "detail": record.detail,
                    "value": record.value,
                }
            )
    if not rows:
        return pd.DataFrame(columns=["timestamp", "metric", "dimension", "detail", "value"])
    return pd.DataFrame(rows)


def _export_csv() -> Tuple[str, str]:
    frame = _build_export_dataset()
    buffer = StringIO()
    frame.to_csv(buffer, index=False)
    return "metrics_export.csv", buffer.getvalue()


def _export_json() -> Tuple[str, str]:
    frame = _build_export_dataset()
    json_payload = frame.to_dict(orient="records")
    return "metrics_export.json", json.dumps(json_payload, indent=2)


# -----------------------------------------------------------------------------
# Streamlit page assembly
# -----------------------------------------------------------------------------
def configure_layout() -> None:
    st.set_page_config(page_title="AI Orchestration Monitoring", layout="wide")
    st.markdown(
        """
        <style>
        .metric-label { font-weight: 600; }
        @media (max-width: 768px) {
            .block-container { padding-left: 1rem; padding-right: 1rem; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    configure_layout()
    _ensure_session_state()

    payload = fetch_metrics()
    history: Dict[str, List[MetricRecord]] = st.session_state["metric_history"]
    last_refresh: Optional[datetime] = st.session_state.get("last_refresh")
    issues: List[str] = st.session_state.get("last_errors", [])
    sample_mode = payload.get("sample_mode", False)

    st.title("AI Orchestration Monitoring Dashboard")
    st.caption("Auto-refreshes every 5 seconds. Data retained for 24 hours.")

    available_services = sorted(
        {
            record.dimension
            for record in history.get("errors_rate", [])
            if record.dimension
        }
    )

    st.sidebar.header("Controls")
    selected_service_label = st.sidebar.selectbox(
        "Error drill-down service",
        options=["All"] + available_services,
        index=0,
    )
    selected_service = None if selected_service_label == "All" else selected_service_label
    time_window_hours = st.sidebar.slider("Time window (hours)", min_value=1, max_value=24, value=24)
    st.sidebar.markdown("---")

    csv_name, csv_data = _export_csv()
    st.sidebar.download_button(
        label="Download metrics (CSV)",
        data=csv_data,
        file_name=csv_name,
        mime="text/csv",
    )
    json_name, json_data = _export_json()
    st.sidebar.download_button(
        label="Download metrics (JSON)",
        data=json_data,
        file_name=json_name,
        mime="application/json",
    )

    if issues:
        with st.expander("Metric ingestion warnings", expanded=False):
            for issue in issues:
                if "Synthetic sample telemetry" in issue:
                    st.info(issue)
                else:
                    st.warning(issue)

    if sample_mode:
        st.info("Displaying synthetic sample telemetry while live metric sources are offline.")

    if last_refresh:
        st.caption(
            f"Last updated: {last_refresh.astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')}"
        )

    health_score = payload.get("health_score", float("nan"))
    sandbox_count = payload.get("sandbox_count", float("nan"))
    budget_spent = payload.get("budget_spent", float("nan"))
    budget_pct = _budget_percentage(budget_spent)
    projected_window = min(time_window_hours, 6)
    projected_spend = _projected_daily_spend(projected_window)
    budget_remaining = (
        float("nan")
        if math.isnan(budget_spent)
        else max(0.0, DAILY_BUDGET_LIMIT_USD - budget_spent)
    )

    top_cols = st.columns(4)
    with top_cols[0]:
        display_value = "n/a" if math.isnan(health_score) else f"{health_score:.0f}"
        st.metric("System Health Score", display_value)
    with top_cols[1]:
        display_value = "n/a" if math.isnan(budget_spent) else f"${budget_spent:,.2f}"
        st.metric("Daily Spend", display_value, help=f"Budget limit: ${DAILY_BUDGET_LIMIT_USD:,.2f}")
    with top_cols[2]:
        display_value = "n/a" if math.isnan(budget_pct) else f"{budget_pct:.1f}%"
        st.metric("Budget Utilization", display_value)
    with top_cols[3]:
        display_value = "n/a" if math.isnan(sandbox_count) else f"{sandbox_count:.0f}"
        st.metric("Active Sandboxes", display_value)

    forecast_cols = st.columns(2)
    with forecast_cols[0]:
        display_value = "n/a" if math.isnan(projected_spend) else f"${projected_spend:,.2f}"
        st.metric(
            "Projected Daily Spend",
            display_value,
            help="Projection based on average 5-minute spend across the selected time window.",
        )
    with forecast_cols[1]:
        display_value = "n/a" if math.isnan(budget_remaining) else f"${budget_remaining:,.2f}"
        delta_value = None
        if not math.isnan(budget_spent):
            delta_value = f"-${budget_spent:,.2f} spent today"
        st.metric("Budget Remaining", display_value, delta=delta_value)

    overview_tab, performance_tab, reliability_tab, operations_tab = st.tabs(
        ["Overview", "Performance", "Reliability", "Operations"]
    )

    with overview_tab:
        gauge_cols = st.columns(2)
        with gauge_cols[0]:
            _render_gauge("System Health Score", health_score, suffix="", threshold=70.0)
        with gauge_cols[1]:
            _render_gauge("Daily Budget Utilization", budget_pct, threshold=80.0)
        _render_cost_pie(time_window_hours)
        _render_token_cost_tables(payload)

    with performance_tab:
        resource_cols = st.columns(3)
        cpu_value = payload.get("resources", {}).get("cpu", float("nan"))
        memory_value = payload.get("resources", {}).get("memory", float("nan"))
        gpu_value = payload.get("resources", {}).get("gpu", float("nan"))
        with resource_cols[0]:
            _render_gauge("CPU Utilization", cpu_value)
        with resource_cols[1]:
            _render_gauge("Memory Utilization", memory_value)
        with resource_cols[2]:
            _render_gauge("GPU Utilization", gpu_value)
        _render_resource_trends(time_window_hours)
        _render_latency_timeseries(time_window_hours)

    with reliability_tab:
        success_total, failure_total, success_rate = _success_failure_summary(time_window_hours)
        if math.isnan(success_rate):
            st.caption("Insufficient data to compute a rolling success rate in the selected window.")
        else:
            summary_cols = st.columns([2, 1])
            task_volume = success_total + failure_total
            with summary_cols[0]:
                st.metric(
                    "Rolling Success Rate",
                    f"{success_rate:.1f}%",
                    delta=f"{task_volume:.0f} tasks",
                )
                st.progress(min(100.0, success_rate) / 100.0)
            with summary_cols[1]:
                st.metric("Failures (window)", f"{failure_total:.1f}")
        _render_task_outcomes(time_window_hours)
        _render_error_heatmap(time_window_hours, selected_service)

    with operations_tab:
        _render_recent_tasks_table(payload.get("recent_tasks", []))

    try:
        time.sleep(REFRESH_INTERVAL_MS / 1000)
        st.rerun()
    except (StreamlitAPIException, RuntimeError) as exc:
        LOGGER.debug("Auto-refresh unavailable: %s", exc)

if __name__ == "__main__":
    main()
