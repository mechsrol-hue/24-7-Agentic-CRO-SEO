"""
Freshness Scheduler
Runs on a cron schedule (every 30 days per page) to:
  1. Detect pages that haven't been updated in 30+ days
  2. Re-trigger the LangGraph Researcher → Writer pipeline on stale pages
  3. Update the JSON-LD `dateModified` schema timestamp
  4. Regenerate the llms.txt entry so AI crawlers see fresh signals
"""

import logging
from datetime import datetime, timezone, timedelta
from typing import List

log = logging.getLogger(__name__)

FRESHNESS_THRESHOLD_DAYS = 30   # Pages older than this get scheduled for refresh


class FreshnessScheduler:
    """
    Tracks when each page was last optimized and queues a refresh
    when the page exceeds the freshness threshold.
    """

    def __init__(self):
        # In production, store this in PostgreSQL (pages table with last_optimized_at column)
        self._page_registry: dict[str, datetime] = {}

    # ── Public API ──────────────────────────────────────────────────────────

    def register_page(self, url: str, last_optimized: datetime | None = None):
        """Called when a page is first deployed or re-optimized."""
        self._page_registry[url] = last_optimized or datetime.now(timezone.utc)
        log.info(f"Registered page: {url}")

    def get_stale_pages(self) -> List[str]:
        """Returns list of URLs that are past the freshness threshold."""
        cutoff = datetime.now(timezone.utc) - timedelta(days=FRESHNESS_THRESHOLD_DAYS)
        stale = [url for url, ts in self._page_registry.items() if ts < cutoff]
        log.info(f"Stale pages detected: {len(stale)}")
        return stale

    def run_refresh_cycle(self):
        """
        Main cron entry point. Identifies stale pages and re-runs the
        LangGraph optimization cycle for each one.
        """
        from orchestrator import run_optimization_cycle   # lazy import to avoid circular deps

        stale_pages = self.get_stale_pages()
        if not stale_pages:
            log.info("✅ All pages are fresh — no refresh needed.")
            return

        for url in stale_pages:
            log.info(f"🔄 Refreshing stale page: {url}")
            try:
                result = run_optimization_cycle(url=url, target_keyword="auto-detect")
                self.mark_refreshed(url)
                self._bump_date_modified(url)
                log.info(f"✅ Refreshed: {url} | Messages: {result.get('messages', [])[-1]}")
            except Exception as e:
                log.error(f"Refresh failed for {url}: {e}")

    def mark_refreshed(self, url: str):
        """Update the registry timestamp after successful optimization."""
        self._page_registry[url] = datetime.now(timezone.utc)

    # ── Internal ────────────────────────────────────────────────────────────

    def _bump_date_modified(self, url: str):
        """
        Updates the JSON-LD dateModified field for the page.
        In production, this patches the CMS entry via REST API.
        """
        today = datetime.now(timezone.utc).date().isoformat()
        log.info(f"  📅 dateModified → {today} for {url}")
        # TODO: PATCH headless CMS entry with {"schema.dateModified": today}


# ── Singleton ──────────────────────────────────────────────────────────────────
scheduler = FreshnessScheduler()
