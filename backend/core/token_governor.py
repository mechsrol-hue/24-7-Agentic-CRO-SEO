"""
Token Cost Governor
Manages LLM API spend 24/7 by:
  1. Counting tokens per task via Redis rolling 24-hour counter
  2. Caching identical prompts so we never hit the LLM twice for the same content
  3. Hard-blocking any task that would blow the daily token budget
"""

import hashlib
import json
import logging
import os
import time
from typing import Any

log = logging.getLogger(__name__)

# Daily token budget — adjust per your OpenAI tier
DAILY_TOKEN_LIMIT = int(os.getenv("DAILY_TOKEN_LIMIT", 300_000))
REDIS_TTL_SECONDS = 86_400   # 24-hour rolling window

try:
    import redis
    _redis = redis.Redis(host=os.getenv("REDIS_HOST", "localhost"), port=6379, decode_responses=True)
    _redis.ping()
    REDIS_AVAILABLE = True
    log.info("Redis connected — Token Governor active.")
except Exception:
    REDIS_AVAILABLE = False
    _cache: dict = {}          # In-memory fallback
    log.warning("Redis unavailable — using in-memory cache (not production-safe).")


class TokenGovernor:
    """
    Wraps every LLM call with budget checks and semantic caching.
    Usage:
        governor = TokenGovernor()
        result = governor.call_llm(prompt, call_fn)
    """

    def __init__(self):
        self.counter_key = "token_governor:daily_usage"

    # ── Public API ──────────────────────────────────────────────────────────

    def call_llm(self, prompt: str, call_fn, estimated_tokens: int = 1000) -> Any:
        """
        Main entry point. Checks cache first, then budget, then executes the LLM call.
        call_fn should be a zero-arg callable that returns the LLM response string.
        """
        cache_key = self._cache_key(prompt)

        # 1. Cache hit — return instantly, no tokens spent
        cached = self._cache_get(cache_key)
        if cached is not None:
            log.info(f"Cache HIT — saved ~{estimated_tokens} tokens.")
            return cached

        # 2. Budget check
        current_usage = self._get_usage()
        if current_usage + estimated_tokens > DAILY_TOKEN_LIMIT:
            log.error(f"❌ Token budget exceeded! Used={current_usage} Limit={DAILY_TOKEN_LIMIT}")
            raise RuntimeError(
                f"Daily token budget ({DAILY_TOKEN_LIMIT:,}) exceeded. "
                "Retry after midnight UTC or increase DAILY_TOKEN_LIMIT."
            )

        # 3. Execute LLM call
        result = call_fn()

        # 4. Update counter and cache
        self._increment_usage(estimated_tokens)
        self._cache_set(cache_key, result)
        log.info(f"LLM call complete — tokens used: ~{estimated_tokens} | total today: {current_usage + estimated_tokens:,}")

        return result

    def get_usage_report(self) -> dict:
        used = self._get_usage()
        return {
            "tokens_used_today": used,
            "daily_limit": DAILY_TOKEN_LIMIT,
            "remaining": DAILY_TOKEN_LIMIT - used,
            "percent_used": round(used / DAILY_TOKEN_LIMIT * 100, 1)
        }

    # ── Internal ────────────────────────────────────────────────────────────

    def _cache_key(self, prompt: str) -> str:
        return "llm_cache:" + hashlib.sha256(prompt.encode()).hexdigest()

    def _get_usage(self) -> int:
        if REDIS_AVAILABLE:
            val = _redis.get(self.counter_key)
            return int(val) if val else 0
        return _cache.get(self.counter_key, 0)

    def _increment_usage(self, tokens: int):
        if REDIS_AVAILABLE:
            pipe = _redis.pipeline()
            pipe.incrby(self.counter_key, tokens)
            pipe.expire(self.counter_key, REDIS_TTL_SECONDS)
            pipe.execute()
        else:
            _cache[self.counter_key] = _cache.get(self.counter_key, 0) + tokens

    def _cache_get(self, key: str):
        if REDIS_AVAILABLE:
            val = _redis.get(key)
            return json.loads(val) if val else None
        return _cache.get(key)

    def _cache_set(self, key: str, value: Any):
        serialized = json.dumps(value) if not isinstance(value, str) else value
        if REDIS_AVAILABLE:
            _redis.setex(key, REDIS_TTL_SECONDS, serialized)
        else:
            _cache[key] = value


# ── Singleton ──────────────────────────────────────────────────────────────────
governor = TokenGovernor()
