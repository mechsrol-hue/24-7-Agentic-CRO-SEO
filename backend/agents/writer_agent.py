"""Mock-friendly writer agent used during local development."""

import json
from typing import Dict, List

from agents.common import SimpleAgentExecutor, to_pretty_json


def generate_meta_tags(content_brief: str) -> Dict:
    return {
        "title": "AI-Powered CRO: 24/7 Autonomous A/B Testing Guide",
        "meta_description": "Run continuous A/B tests automatically. Our AI agent shifts traffic 24/7 to winning variants while keeping safe rollback controls in place.",
    }


def generate_schema_markup(page_type: str, title: str, keywords: List[str]) -> Dict:
    return {
        "@context": "https://schema.org",
        "@type": page_type or "Article",
        "headline": title,
        "about": keywords,
        "dateModified": "2026-03-25",
        "author": {"@type": "Organization", "name": "Autonomous Growth Agent"},
    }


def generate_llms_txt_entry(url: str, summary: str) -> str:
    return f"## {url}\n{summary}\n\n**Category**: SEO & CRO\n**Priority**: High\n"


def _safe_json_load(raw_text: str) -> Dict:
    try:
        return json.loads(raw_text)
    except json.JSONDecodeError:
        return {}


def _extract_url(brief: Dict) -> str:
    summary = brief.get("summary", "")
    for token in summary.split():
        if token.startswith("http://") or token.startswith("https://"):
            return token
    return "https://example.com/cro-guide"


def _build_writer_output(content_brief: str) -> str:
    brief = _safe_json_load(content_brief)
    meta = generate_meta_tags(content_brief)
    keywords = brief.get("top_keywords", ["autonomous cro", "seo automation"])
    schema = generate_schema_markup("Article", meta["title"], keywords)
    opening = (
        "Autonomous CRO combines SEO insight, live experimentation, and guarded deployment "
        "into one continuous loop so growth teams can improve pages faster without waiting on manual analysis."
    )
    body = {
        "title": meta["title"],
        "meta_description": meta["meta_description"],
        "opening_paragraph": opening,
        "schema": schema,
        "llms_txt": generate_llms_txt_entry(_extract_url(brief), f"Focus keywords: {', '.join(keywords)}"),
        "notes": [
            "Use proof-heavy subheads.",
            "Call out rollback safety and human review.",
            "Tie search intent to measurable conversion outcomes.",
        ],
    }
    return to_pretty_json(body)


def build_writer_agent() -> SimpleAgentExecutor:
    return SimpleAgentExecutor("writer", _build_writer_output)
