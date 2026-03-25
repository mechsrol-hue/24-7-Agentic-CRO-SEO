from contextlib import asynccontextmanager
import json
from typing import Any

from fastapi import BackgroundTasks, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from core.bandit_engine import MultiArmedBandit
from core.data_ingestion import GA4Ingestor, GSCIngestor
from core.freshness_scheduler import scheduler as freshness_scheduler
from core.metrics import metrics_endpoint, record_conversion_rates
from core.self_healing import monitor as healing_monitor
from core.token_governor import governor as token_governor
from orchestrator import run_optimization_cycle


@asynccontextmanager
async def lifespan(_: FastAPI):
    healing_monitor.start()
    yield
    healing_monitor.stop()


app = FastAPI(
    title="24/7 Autonomous Growth Agent API",
    description="Mock-ready orchestration, experimentation, and safety guardrails.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

bandit_engine = MultiArmedBandit(n_variants=2)
ga4_client = GA4Ingestor(property_id="mock_property_123")
gsc_client = GSCIngestor(site_url="https://example.com")

app.add_route("/metrics", metrics_endpoint)


class OptimizationRequest(BaseModel):
    url: str
    target_keyword: str
    experiment_id: str


class ExperimentResult(BaseModel):
    experiment_id: str
    variant_id: int
    conversion_event: bool


class HITLApproval(BaseModel):
    run_id: str
    approved: bool


recent_runs: list[dict[str, Any]] = []


def _append_recent_run(result: dict[str, Any]) -> None:
    recent_runs.insert(0, result)
    del recent_runs[10:]


def _parse_audit_verdict(raw_text: str) -> dict[str, Any]:
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        return {"verdict": "UNKNOWN", "reasons": ["Unable to parse audit result."]}


def _build_agent_statuses(latest_run: dict[str, Any] | None) -> list[dict[str, str]]:
    if not latest_run:
        return [
            {"name": "Researcher Agent", "task": "Waiting for optimization request", "status": "idle"},
            {"name": "Writer Agent", "task": "Ready to generate content package", "status": "idle"},
            {"name": "Auditor Agent", "task": "Monitoring quality and token budget", "status": "idle"},
            {"name": "Deploy Node", "task": "Prepared for CMS or edge publish", "status": "idle"},
        ]

    verdict = _parse_audit_verdict(latest_run.get("audit_verdict", ""))
    is_hitl = verdict.get("verdict") == "HITL_REQUIRED"
    return [
        {"name": "Researcher Agent", "task": f"Analyzed {latest_run['url']}", "status": "done"},
        {"name": "Writer Agent", "task": "Generated metadata and opening copy", "status": "done"},
        {"name": "Auditor Agent", "task": f"Verdict: {verdict.get('verdict', 'UNKNOWN')}", "status": "waiting" if is_hitl else "done"},
        {"name": "Deploy Node", "task": "Waiting for manual approval" if is_hitl else "Content package ready", "status": "waiting" if is_hitl else "idle"},
    ]


def _build_chart_data() -> list[dict[str, float | str]]:
    allocations = bandit_engine.get_probabilities()
    points = []
    for index in range(12):
        scale = (index + 1) / 12
        points.append(
            {
                "time": f"T-{11 - index}",
                "variant0": round(max(0.01, allocations[0] * (0.94 + scale * 0.08)), 4),
                "variant1": round(max(0.01, allocations[1] * (1.02 - scale * 0.06)), 4),
            }
        )
    return points


def _build_dashboard_summary() -> dict[str, Any]:
    latest_run = recent_runs[0] if recent_runs else None
    allocations = bandit_engine.get_probabilities()
    average_conversion = sum(allocations) / len(allocations)
    stale_pages = freshness_scheduler.get_stale_pages()
    latest_verdict = _parse_audit_verdict(latest_run.get("audit_verdict", "")) if latest_run else None

    return {
        "mode": "mock-ready",
        "status": "online",
        "metrics": [
            {
                "label": "Avg. Conversion Rate",
                "value": f"{average_conversion * 100:.1f}%",
                "delta": "Live Thompson sampling estimate",
                "trend": "up",
            },
            {
                "label": "Active Experiments",
                "value": str(len(recent_runs) or 1),
                "delta": "Latest optimization runs kept in memory",
                "trend": "neutral",
            },
            {
                "label": "Stale Pages",
                "value": str(len(stale_pages)),
                "delta": "Pages queued by freshness scheduler",
                "trend": "down" if stale_pages else "up",
            },
        ],
        "agents": _build_agent_statuses(latest_run),
        "chart": _build_chart_data(),
        "hitl_required": bool(latest_verdict and latest_verdict.get("verdict") == "HITL_REQUIRED"),
        "latest_run": latest_run,
        "token_status": token_governor.get_usage_report(),
    }


@app.get("/")
def health_check():
    return {
        "status": "online",
        "agent_mode": "24/7 Autopilot - Mock-ready backend + Cloudflare Edge",
        "tokens_status": token_governor.get_usage_report(),
    }


@app.post("/api/optimize")
async def request_optimization(req: OptimizationRequest, background: BackgroundTasks):
    if healing_monitor.is_rolled_back(req.experiment_id):
        return {
            "status": "blocked_by_rollback",
            "message": f"Experiment {req.experiment_id} is currently rolled back. Manual intervention required.",
        }

    if token_governor.get_usage_report()["remaining"] < 1000:
        return {"status": "budget_exceeded", "message": "Daily LLM tokens exhausted."}

    freshness_scheduler.register_page(req.url)

    def _run_and_store() -> None:
        result = run_optimization_cycle(url=req.url, target_keyword=req.target_keyword)
        result["experiment_id"] = req.experiment_id
        _append_recent_run(result)

    background.add_task(_run_and_store)
    return {"status": "cycle_started", "url": req.url, "keyword": req.target_keyword}


@app.post("/api/track-conversion")
def track(result: ExperimentResult):
    reward = 1.0 if result.conversion_event else 0.0
    bandit_engine.update(result.variant_id, reward)
    allocations = bandit_engine.get_probabilities()
    record_conversion_rates(result.experiment_id, allocations)
    return {"status": "recorded", "current_traffic_allocation": allocations}


@app.get("/api/decision/{experiment_id}")
def get_traffic_decision(experiment_id: str):
    return {
        "experiment_id": experiment_id,
        "serve_variant": bandit_engine.select_variant(),
        "current_allocations": bandit_engine.get_probabilities(),
    }


@app.post("/api/sync-data")
def sync_external_data(url: str, experiment_id: str):
    seo_metrics = gsc_client.fetch_page_rankings(url)
    cro_metrics = ga4_client.fetch_variant_conversions(experiment_id)
    stale_pages = freshness_scheduler.get_stale_pages()
    return {
        "status": "synchronized",
        "stale_pages_detected": len(stale_pages),
        "seo_data": seo_metrics,
        "cro_data": cro_metrics,
    }


@app.post("/api/hitl-approve")
def hitl_approve(approval: HITLApproval):
    return {"run_id": approval.run_id, "approved": approval.approved, "status": "resuming_pipeline"}


@app.get("/api/dashboard/summary")
def dashboard_summary():
    return _build_dashboard_summary()
