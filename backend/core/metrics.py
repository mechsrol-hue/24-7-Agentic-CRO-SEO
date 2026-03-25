"""
Prometheus Metrics Exporter
Exposes key business metrics in Prometheus format so Grafana can
visualize the autonomous agent's health in real time.

Metrics exposed:
  - cro_conversion_rate{variant}    → live conversion rates per variant
  - seo_avg_position{url}           → average SERP position per page
  - llm_tokens_used_today_total     → rolling daily token usage
  - agent_cycle_duration_seconds    → LangGraph pipeline run time
  - rollbacks_triggered_total       → cumulative rollback count
"""

from prometheus_client import (
    Gauge, Counter, Histogram, CollectorRegistry, generate_latest, CONTENT_TYPE_LATEST
)
from fastapi import Response

# ── Registry & Metrics ────────────────────────────────────────────────────────
registry = CollectorRegistry()

conversion_rate = Gauge(
    "cro_conversion_rate",
    "Live conversion rate per experiment variant",
    ["experiment_id", "variant"],
    registry=registry
)

seo_position = Gauge(
    "seo_avg_position",
    "Average Google SERP position for a tracked page",
    ["url"],
    registry=registry
)

tokens_used = Gauge(
    "llm_tokens_used_today_total",
    "Total LLM tokens consumed in the rolling 24-hour window",
    registry=registry
)

agent_cycle_duration = Histogram(
    "agent_cycle_duration_seconds",
    "LangGraph full pipeline duration (Researcher → Writer → Auditor → Deploy)",
    buckets=[5, 10, 20, 40, 60, 120],
    registry=registry
)

rollbacks_total = Counter(
    "rollbacks_triggered_total",
    "Cumulative number of automated rollbacks triggered by the self-healing monitor",
    registry=registry
)


# ── Update helpers (called from app.py routes) ────────────────────────────────

def record_conversion_rates(experiment_id: str, rates: list[float]):
    for i, rate in enumerate(rates):
        conversion_rate.labels(experiment_id=experiment_id, variant=str(i)).set(rate)

def record_seo_position(url: str, position: float):
    seo_position.labels(url=url).set(position)

def record_token_usage(total: int):
    tokens_used.set(total)

def record_rollback():
    rollbacks_total.inc()

def record_cycle_duration(duration_seconds: float):
    agent_cycle_duration.observe(duration_seconds)



# ── FastAPI route handler ─────────────────────────────────────────────────────

def metrics_endpoint():
    """Mount at GET /metrics for Prometheus scraping."""
    data = generate_latest(registry)
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)
