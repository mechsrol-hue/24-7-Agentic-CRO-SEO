"""Self-healing monitor with rollback hooks for the mock/dev backend."""

import json
import logging
import threading
import time
from datetime import datetime, timezone

import httpx

from core.metrics import record_rollback

logging.basicConfig(level=logging.INFO, format="%(asctime)s [MONITOR] %(message)s")
log = logging.getLogger(__name__)

THRESHOLD_DROP = 0.05
POLL_INTERVAL = 60
ALERT_WEBHOOK = ""


class SelfHealingMonitor:
    def __init__(self, backend_url: str = "http://localhost:8000"):
        self.backend_url = backend_url
        self.baselines: dict[str, float] = {}
        self.rolled_back: set[str] = set()
        self._running = False

    def is_rolled_back(self, experiment_id: str) -> bool:
        return experiment_id in self.rolled_back

    def set_baseline(self, experiment_id: str, baseline_rate: float):
        self.baselines[experiment_id] = baseline_rate
        self.rolled_back.discard(experiment_id)
        log.info("Baseline set for %s: %.4f", experiment_id, baseline_rate)

    def start(self):
        if self._running:
            return
        self._running = True
        thread = threading.Thread(target=self._loop, daemon=True)
        thread.start()
        log.info("Self-healing monitor started.")

    def stop(self):
        self._running = False

    def _loop(self):
        while self._running:
            for exp_id, baseline in list(self.baselines.items()):
                self._check(exp_id, baseline)
            time.sleep(POLL_INTERVAL)

    def _check(self, experiment_id: str, baseline: float):
        try:
            response = httpx.get(f"{self.backend_url}/api/decision/{experiment_id}", timeout=5)
            data = response.json()
            live_rates = data.get("current_allocations", [baseline])
            worst = min(live_rates) if live_rates else baseline
            drop = (baseline - worst) / baseline if baseline > 0 else 0
            log.info("[%s] baseline=%.4f live_min=%.4f drop=%.2f%%", experiment_id, baseline, worst, drop * 100)

            if drop >= THRESHOLD_DROP:
                self._rollback(experiment_id, drop)
        except Exception as exc:
            log.error("Monitor check failed for %s: %s", experiment_id, exc)

    def _rollback(self, experiment_id: str, drop: float):
        log.warning("ROLLBACK TRIGGERED for %s; drop=%.2f%%", experiment_id, drop * 100)
        try:
            self.rolled_back.add(experiment_id)
            record_rollback()
            httpx.post(
                f"{self.backend_url}/api/track-conversion",
                json={"experiment_id": experiment_id, "variant_id": 0, "conversion_event": True},
                timeout=5,
            )
            self._alert(experiment_id, drop)
        except Exception as exc:
            log.error("Rollback API call failed: %s", exc)

    def _alert(self, experiment_id: str, drop: float):
        msg = {
            "text": (
                "Autonomous Growth Agent auto-rollback triggered\n"
                f"Experiment: {experiment_id}\n"
                f"Conversion drop: {drop:.2%}\n"
                "Action: Traffic forced back to Variant 0\n"
                f"Time: {datetime.now(timezone.utc).isoformat()}"
            )
        }
        if ALERT_WEBHOOK:
            try:
                httpx.post(ALERT_WEBHOOK, json=msg, timeout=5)
            except Exception as exc:
                log.error("Alert webhook failed: %s", exc)
        else:
            log.warning("ALERT (no webhook set): %s", json.dumps(msg))


monitor = SelfHealingMonitor()
