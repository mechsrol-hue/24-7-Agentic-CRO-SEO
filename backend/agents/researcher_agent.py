"""Mock-friendly researcher agent used during local development."""

from typing import Dict

from agents.common import SimpleAgentExecutor, to_pretty_json


def fetch_gsc_data(url: str) -> Dict:
    return {
        "url": url,
        "impressions": 14000,
        "clicks": 320,
        "ctr": 0.022,
        "avg_position": 14.2,
        "top_keywords": ["ai ab testing", "autonomous cro", "seo metadata optimizer"],
    }


def fetch_competitor_data(keyword: str) -> Dict:
    return {
        "keyword": keyword,
        "top_competitors": [
            {"url": "https://surfer-seo.com/guide", "da": 78, "word_count": 2400},
            {"url": "https://ahrefs.com/blog/cro", "da": 91, "word_count": 3100},
        ],
    }


def search_pinecone_context(query: str) -> Dict:
    return {
        "query": query,
        "matches": [
            {"content": "Our previous guide on conversion rate optimization benchmarks.", "score": 0.87},
            {"content": "Technical SEO checklist 2024.", "score": 0.83},
        ],
    }


def _extract_url_and_keyword(raw_input: str) -> tuple[str, str]:
    url = "https://example.com/cro-guide"
    keyword = "autonomous cro"

    if "URL:" in raw_input:
        url = raw_input.split("URL:", 1)[1].splitlines()[0].strip() or url
    if "KEYWORD:" in raw_input:
        keyword = raw_input.split("KEYWORD:", 1)[1].splitlines()[0].strip() or keyword

    return url, keyword


def _build_research_brief(raw_input: str) -> str:
    url, keyword = _extract_url_and_keyword(raw_input)
    gsc = fetch_gsc_data(url)
    competitor = fetch_competitor_data(keyword)
    pinecone = search_pinecone_context(keyword)

    brief = {
        "summary": f"Refresh {url} around '{keyword}' with stronger conversion-led framing.",
        "top_keywords": gsc["top_keywords"],
        "content_gaps": [
            "Competitors use clearer benefit-driven headings.",
            "Current page likely underuses proof points and benchmark data.",
            "Opportunity to connect SEO intent with CRO outcomes more directly.",
        ],
        "competitors": [entry["url"] for entry in competitor["top_competitors"]],
        "supporting_stats": [
            f"{gsc['impressions']} impressions",
            f"{gsc['clicks']} clicks",
            f"{round(gsc['ctr'] * 100, 2)}% CTR",
            f"Average position {gsc['avg_position']}",
        ],
        "related_context": [match["content"] for match in pinecone["matches"]],
        "recommended_angle": "Position the page as an always-on optimization system with measurable lift and safe rollout controls.",
    }
    return to_pretty_json(brief)


def build_researcher_agent() -> SimpleAgentExecutor:
    return SimpleAgentExecutor("researcher", _build_research_brief)
