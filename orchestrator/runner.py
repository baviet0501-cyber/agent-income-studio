"""24/7 safe scheduler loop designed for deployment on an always-on VPS or local PC."""

from __future__ import annotations

import signal
import time
from typing import Callable

from .config import Settings
from .lead import LeadOrchestratorAgent
from .storage import StudioStorage


class ContinuousRunner:
    """Runs LeadOrchestratorAgent periodically until stopped or verified revenue goal is met."""

    def __init__(
        self,
        settings: Settings,
        storage: StudioStorage,
        lead: LeadOrchestratorAgent,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.settings = settings
        self.storage = storage
        self.lead = lead
        self.sleep_fn = sleep_fn
        self._stop_requested = False

    def request_stop(self, *_args: object) -> None:
        self._stop_requested = True

    def run_forever(self, interval_seconds: int | None = None, max_cycles: int | None = None) -> int:
        """Execute scheduled cycles safely with budget caps and graceful shutdown."""
        interval = max(60, int(interval_seconds or self.settings.cycle_interval_seconds))

        try:
            signal.signal(signal.SIGINT, self.request_stop)
            signal.signal(signal.SIGTERM, self.request_stop)
        except ValueError:
            pass  # Not running in main thread (e.g., unit tests)

        cycles_done = 0
        print(
            f"[Runner] Started 24/7 scheduler (interval={interval}s, "
            f"goal=${self.settings.revenue_goal_usd:.2f}, provider={self.settings.llm_provider})"
        )

        while not self._stop_requested:
            rev = self.storage.get_revenue_summary(self.settings.revenue_goal_usd)
            if rev["goal_reached"]:
                print(
                    f"[Runner] Verified revenue goal reached: ${rev['total_usd']:.2f} "
                    f"/ ${self.settings.revenue_goal_usd:.2f}. Stopping scheduler cleanly."
                )
                break

            result = self.lead.run_cycle()
            cycles_done += 1
            print(
                f"[Runner] Cycle #{cycles_done} -> run_id={result.run_id} "
                f"status={result.status} product={result.brief.slug if result.brief else 'none'}"
            )

            if max_cycles is not None and cycles_done >= max_cycles:
                break

            # Sleep in small increments so SIGTERM/SIGINT responds promptly
            remaining = interval
            while remaining > 0 and not self._stop_requested:
                chunk = min(5, remaining)
                self.sleep_fn(chunk)
                remaining -= chunk

        print(f"[Runner] Stopped cleanly after {cycles_done} cycle(s).")
        return cycles_done
