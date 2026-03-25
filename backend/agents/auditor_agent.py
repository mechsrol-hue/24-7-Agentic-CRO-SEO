"""Mock-friendly auditor agent used during local development."""

import json
import re

from agents.common import SimpleAgentExecutor, to_pretty_json


def score_content_quality(content: str) -> str:
    word_count = len(content.split())
    stat_count = len(re.findall(r"\d+%|\d+\.\d+|\d{4}", content))
    report = {
        "word_count": word_count,
        "estimated_stat_citations": stat_count,
        "quality_flag": "PASS" if stat_count >= 2 else "WARN",
        "notes": "Low factual density." if stat_count < 2 else "Content looks solid.",
    }
    return json.dumps(report)


def check_token_budget(task_description: str) -> str:
    estimated_tokens = len(task_description.split()) * 4
    daily_limit = 500_000
    remaining_estimate = daily_limit - estimated_tokens
    status = "WITHIN_BUDGET" if remaining_estimate > 0 else "BUDGET_EXCEEDED"
    return json.dumps(
        {
            "estimated_tokens": estimated_tokens,
            "daily_limit": daily_limit,
            "status": status,
        }
    )


def flag_sensitive_content(content: str) -> str:
    sensitive_patterns = ["pricing", "legal", "privacy policy", "terms of service", "guarantee", "warranty"]
    found = [pattern for pattern in sensitive_patterns if pattern in content.lower()]
    return json.dumps({"requires_human_approval": bool(found), "triggers": found})


def _audit_content(content: str) -> str:
    quality = json.loads(score_content_quality(content))
    budget = json.loads(check_token_budget(content))
    sensitivity = json.loads(flag_sensitive_content(content))

    reasons = []
    verdict = "APPROVED"

    if budget["status"] != "WITHIN_BUDGET":
        verdict = "REJECTED"
        reasons.append("Daily token budget exceeded.")

    if quality["quality_flag"] == "WARN":
        reasons.append("Content is light on factual support.")

    if sensitivity["requires_human_approval"] and verdict != "REJECTED":
        verdict = "HITL_REQUIRED"
        reasons.append(f"Sensitive content detected: {', '.join(sensitivity['triggers'])}.")

    if not reasons:
        reasons.append("Quality, budget, and safety checks passed.")

    return to_pretty_json(
        {
            "verdict": verdict,
            "reasons": reasons,
            "quality_report": quality,
            "budget_report": budget,
        }
    )


def build_auditor_agent() -> SimpleAgentExecutor:
    return SimpleAgentExecutor("auditor", _audit_content)
