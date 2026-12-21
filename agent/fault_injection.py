"""Simulated tool failure for Challenge 8 (Day 10, spec Section 10).

Challenge 8 is a full NVIDIA report while the financial-data and SEC
tools fail 50% of the time. The failure has to be *simulated*
honestly: the real tools and the real agent run unchanged, and this
wrapper sits between the agent and the registry, turning a seeded
fraction of calls to the named tools into transient error envelopes
(HTTP 503 style) before they ever reach the real handler.

Design choices, and why:

* **Per-attempt failure.** Every call to a faulted tool independently
  fails with probability ``failure_rate``. A retry is a new call, so
  it faces the same 50% — exactly how a flaky upstream API behaves,
  and exactly what the Day 8 retry/backoff/fallback/circuit-breaker
  machinery was built for. (Failing whole logical calls instead would
  test only the fallback chain and never the retry path.)
* **Transient error code.** Injected failures use ``tool_error`` with
  an "HTTP 503 service unavailable" message, so
  :func:`agent.reliability.is_transient` classifies them as retryable
  and the error family is ``transient_tool_execution`` — the same
  classification a real 503 from EDGAR would get. The message says
  "simulated" in plain words: an injected failure must never be
  mistaken for a real outage in a trace or report.
* **Seeded RNG.** The same seed reproduces the same failure pattern,
  so the Challenge 8 run is repeatable and the seed is disclosed in
  the report. The seed chooses *which* calls fail, never whether the
  agent copes.
* **Statistics.** Every attempt is counted per tool, injected
  failures separately, so the report can state the realised failure
  rate rather than only the configured one.
* **Transparent delegation.** ``__contains__``, ``list_tools``,
  ``describe_tools``, ``get_schema``, ``validate`` and ``clear_cache``
  pass through to the wrapped registry, so the planner sees the same
  twelve unlocked tools and only ``call`` is intercepted.

Nothing here invents data: an injected failure returns no payload,
only an error envelope in the registry's standard shape.
"""

from __future__ import annotations

import random
from datetime import datetime, timezone
from typing import Any

#: Tools the brief faults in Challenge 8 (spec Section 10).
CHALLENGE_8_TOOLS = ("financial_data_api", "sec_filing_search")


class FaultInjectingRegistry:
    """Wrap a registry and fail a seeded fraction of named-tool calls."""

    def __init__(self, registry: Any, *,
                 failure_rate: float = 0.5,
                 faulted_tools: tuple[str, ...] = CHALLENGE_8_TOOLS,
                 seed: int = 8) -> None:
        if not 0.0 <= failure_rate <= 1.0:
            raise ValueError("failure_rate must be between 0 and 1")
        self._registry = registry
        self.failure_rate = failure_rate
        self.faulted_tools = tuple(faulted_tools)
        self.seed = seed
        self._rng = random.Random(seed)
        self._attempts: dict[str, int] = {}
        self._injected: dict[str, int] = {}

    # -- the one intercepted operation --------------------------------

    def call(self, name: str, arguments: dict[str, Any] | None = None,
             **kwargs: Any) -> dict[str, Any]:
        self._attempts[name] = self._attempts.get(name, 0) + 1
        if (name in self.faulted_tools
                and self._rng.random() < self.failure_rate):
            self._injected[name] = self._injected.get(name, 0) + 1
            return {
                "tool": name,
                "source": "simulated failure (Challenge 8 fault "
                          "injection, Day 10)",
                "reliability_tier": 5,
                "data": None,
                "cached": False,
                "mock": False,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "error": {
                    "code": "tool_error",
                    "message": (
                        f"simulated HTTP 503 service unavailable: "
                        f"{name} failed under Challenge 8 fault "
                        f"injection ({self.failure_rate:.0%} failure "
                        f"rate, seed {self.seed}) - not a real outage"),
                    "details": {"simulated": True,
                                "failure_rate": self.failure_rate,
                                "seed": self.seed},
                },
            }
        return self._registry.call(name, arguments, **kwargs)

    # -- statistics ----------------------------------------------------

    @property
    def total_attempts(self) -> int:
        return sum(self._attempts.values())

    @property
    def total_injected(self) -> int:
        return sum(self._injected.values())

    def stats(self) -> dict[str, Any]:
        """JSON-friendly realised-failure record for reports/traces."""
        faulted_attempts = sum(self._attempts.get(t, 0)
                               for t in self.faulted_tools)
        return {
            "failure_rate_configured": self.failure_rate,
            "seed": self.seed,
            "faulted_tools": list(self.faulted_tools),
            "attempts_by_tool": dict(sorted(self._attempts.items())),
            "injected_failures_by_tool": dict(
                sorted(self._injected.items())),
            "faulted_tool_attempts": faulted_attempts,
            "injected_failures": self.total_injected,
            "realised_failure_rate": (
                round(self.total_injected / faulted_attempts, 3)
                if faulted_attempts else None),
        }

    # -- transparent delegation ----------------------------------------

    def __contains__(self, name: str) -> bool:
        return name in self._registry

    def __len__(self) -> int:
        return len(self._registry)

    def list_tools(self) -> list[str]:
        return self._registry.list_tools()

    def describe_tools(self) -> list[dict[str, Any]]:
        return self._registry.describe_tools()

    def get_schema(self, name: str) -> dict[str, Any] | None:
        return self._registry.get_schema(name)

    def validate(self, name: str, arguments: Any) -> list[str]:
        return self._registry.validate(name, arguments)

    def clear_cache(self) -> None:
        clear = getattr(self._registry, "clear_cache", None)
        if clear is not None:
            clear()
