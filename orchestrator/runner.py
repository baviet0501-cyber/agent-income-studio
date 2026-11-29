"""24/7 safe scheduler loop designed for deployment on an always-on VPS or local PC."""

from __future__ import annotations

import signal
import time
from datetime import date
from typing import Callable

from .config import Settings
from .lead import LeadOrchestratorAgent
from .storage import StudioStorage


class ContinuousRunner:
    """Runs LeadOrchestratorAgent periodically until stopped, deadline passed, or verified goal met."""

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

    def run_forever(
        self,
        interval_seconds: int | None = None,
        max_cycles: int | None = None,
        as_of_date: date | None = None,
    ) -> int:
        """Execute scheduled cycles safely with verified-goal, deadline & budget caps."""
        interval = max(60, int(interval_seconds or self.settings.cycle_interval_seconds))

        try:
            signal.signal(signal.SIGINT, self.request_stop)
            signal.signal(signal.SIGTERM, self.request_stop)
        except ValueError:
            pass  # Not running in main thread (e.g., unit tests)

        cycles_done = 0
        print(
            f"[Runner] Started 24/7 scheduler (interval={interval}s, "
            f"goal=${self.settings.revenue_goal_usd:.2f}, "
            f"deadline={self.settings.goal_deadline}, "
            f"provider={self.settings.llm_provider})"
        )

        while not self._stop_requested:
            rev = self.storage.get_revenue_summary(
                self.settings.revenue_goal_usd,
                goal_deadline=self.settings.goal_deadline,
                as_of_date=as_of_date,
            )
            if rev["goal_reached"]:
                print(
                    f"[Runner] Verified revenue goal reached: ${rev['verified_usd']:.2f} "
                    f"/ ${self.settings.revenue_goal_usd:.2f}. Stopping scheduler cleanly."
                )
                break

            if rev["deadline_passed"]:
                print(
                    f"[Runner] Sprint deadline {rev['goal_deadline']} has passed "
                    f"(verified=${rev['verified_usd']:.2f} / ${self.settings.revenue_goal_usd:.2f}). "
                    "Stopping scheduler cleanly."
                )
                break

            result = self.lead.run_cycle(as_of_date=as_of_date)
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
