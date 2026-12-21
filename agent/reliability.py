"""Error handling, retries, fallbacks and circuit breaking (Day 8).

Implements spec Section 10. Three error families are handled
differently, because treating them alike is how agents waste budget
or, worse, invent data:

* **Transient tool-execution errors** (timeout, HTTP 429/502/503/504,
  connection reset) are retried with exponential backoff and jitter,
  up to ``RetryPolicy.max_attempts`` total attempts. The sleeper and
  the jitter source are injectable, so tests verify the schedule
  without waiting and live runs actually wait.
* **Permanent errors** (schema validation, unknown tool, a handler
  bug) are never retried — the same call would fail the same way.
  They go straight to the fallback chain.
* **Repeated failures** of one tool open a per-tool circuit breaker:
  for a cooling-off period the agent stops routing calls to that
  tool and goes straight to fallbacks, so one dead API cannot eat
  the whole tool-call budget (the Challenge 8 scenario).

Fallback chains (:func:`fallback_plan`) give every evidence tool at
least two substitutes that provide similar, if less precise,
information, in descending reliability order, ending at long-term
memory. Using a fallback is always disclosed by the caller with the
confidence reduction labelled — a fallback is degraded evidence,
never silently equivalent evidence. Local computation tools
(calculator, report generator) and memory writes have no fallback:
if they fail, the honest outcome is a disclosed gap.

Nothing in this module invents data. It only decides *whether and
how to ask again, ask something else, or stop asking*.
"""

from __future__ import annotations

import random
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable

#: Error-envelope codes that are never worth retrying as-is.
PERMANENT_CODES = {"validation_error", "unknown_tool", "rate_limited"}

#: Substrings (lower-cased) that mark a tool_error as transient.
_TRANSIENT_MARKERS = (
    "timeout", "timed out", "temporarily", "connection",
    "http 429", "http 500", "http 502", "http 503", "http 504",
    "rate limit", "too many requests", "service unavailable",
    "bad gateway", "gateway timeout", "eof occurred",
    "name resolution", "network is unreachable",
)


def is_transient(envelope: dict[str, Any]) -> bool:
    """True if this failed envelope is worth retrying unchanged.

    Only ``tool_error`` envelopes can be transient, and only when the
    message names a transient cause. A handler bug ("boom", a
    KeyError) is permanent: retrying it burns budget for nothing.
    """
    error = envelope.get("error")
    if not error or error.get("code") in PERMANENT_CODES:
        return False
    if error.get("code") != "tool_error":
        return False
    message = str(error.get("message", "")).lower()
    return any(marker in message for marker in _TRANSIENT_MARKERS)


@dataclass
class RetryPolicy:
    """Exponential backoff with jitter (spec Section 10).

    ``max_attempts`` counts the first try, so the default of 5 means
    up to four retries. Delay before retry *n* (1-based) is
    ``min(cap, base * 2**(n-1))`` plus uniform jitter in
    ``[0, jitter]`` so simultaneous retries do not hammer a
    recovering service in lockstep.
    """

    max_attempts: int = 5
    base_delay_seconds: float = 1.0
    max_delay_seconds: float = 30.0
    jitter_seconds: float = 0.5
    sleeper: Callable[[float], None] = time.sleep
    _rng: random.Random = field(default_factory=random.Random, repr=False)

    def delay_before_retry(self, retry_number: int) -> float:
        """Seconds to wait before retry ``retry_number`` (1 = first)."""
        if retry_number < 1:
            raise ValueError("retry_number is 1-based")
        backoff = min(self.max_delay_seconds,
                      self.base_delay_seconds * (2 ** (retry_number - 1)))
        return backoff + self._rng.uniform(0, self.jitter_seconds)

    def wait_before_retry(self, retry_number: int) -> float:
        """Sleep for the scheduled delay; returns the delay used."""
        delay = self.delay_before_retry(retry_number)
        if delay > 0:
            self.sleeper(delay)
        return delay


class CircuitBreaker:
    """Per-tool breaker: closed -> open -> half-open -> closed.

    After ``failure_threshold`` consecutive failures the breaker
    opens for ``cooldown_seconds``; calls are refused (the caller
    routes to fallbacks instead). After the cooldown one trial call
    is allowed (half-open): success closes the breaker, failure
    re-opens it for another cooldown. The clock is injectable so
    tests control time.
    """

    def __init__(self, failure_threshold: int = 3,
                 cooldown_seconds: float = 60.0,
                 clock: Callable[[], float] = time.monotonic) -> None:
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self._clock = clock
        self._consecutive_failures: dict[str, int] = {}
        self._opened_at: dict[str, float] = {}
        self._half_open_trial: set[str] = set()

    def state(self, tool: str) -> str:
        if tool not in self._opened_at:
            return "closed"
        if self._clock() - self._opened_at[tool] >= self.cooldown_seconds:
            return "half_open"
        return "open"

    def allow(self, tool: str) -> bool:
        """Whether a call to ``tool`` may proceed right now."""
        state = self.state(tool)
        if state == "closed":
            return True
        if state == "open":
            return False
        # Half-open: exactly one trial call gets through.
        if tool in self._half_open_trial:
            return False
        self._half_open_trial.add(tool)
        return True

    def record_success(self, tool: str) -> None:
        self._consecutive_failures.pop(tool, None)
        self._opened_at.pop(tool, None)
        self._half_open_trial.discard(tool)

    def record_failure(self, tool: str) -> str:
        """Register a failure; returns the breaker's new state."""
        self._half_open_trial.discard(tool)
        failures = self._consecutive_failures.get(tool, 0) + 1
        self._consecutive_failures[tool] = failures
        if failures >= self.failure_threshold:
            self._opened_at[tool] = self._clock()
        return self.state(tool)

    def snapshot(self) -> dict[str, Any]:
        """JSON-friendly view for traces and reports."""
        tools = sorted(set(self._consecutive_failures) | set(self._opened_at))
        return {
            tool: {
                "state": self.state(tool),
                "consecutive_failures": self._consecutive_failures.get(tool, 0),
            }
            for tool in tools
        }


# ----------------------------------------------------------------------
# Fallback chains (spec Section 10)
# ----------------------------------------------------------------------

@dataclass
class FallbackStep:
    """One substitute call in a fallback chain."""

    tool: str
    arguments: dict[str, Any]
    reason: str
    confidence_note: str

    def to_dict(self) -> dict[str, Any]:
        return {"tool": self.tool, "arguments": self.arguments,
                "reason": self.reason,
                "confidence_note": self.confidence_note}


def _ticker(arguments: dict[str, Any]) -> str | None:
    ticker = arguments.get("ticker")
    return str(ticker).upper() if ticker else None


def fallback_plan(tool: str,
                  arguments: dict[str, Any]) -> list[FallbackStep]:
    """Ordered substitutes for a failed ``tool`` call.

    Each step is a real, schema-valid call to another registered
    tool, derived only from the original arguments (never from
    invented context). Chains descend the reliability tiers and end
    at long-term memory where that makes sense. Returns ``[]`` when
    no honest substitute exists (local computation, memory writes,
    or arguments too thin to derive a substitute from).
    """
    ticker = _ticker(arguments)
    query = str(arguments.get("query") or "").strip()
    memory = lambda q: FallbackStep(  # noqa: E731 - tiny local builder
        "vector_db_search", {"query": q, "top_k": 5},
        "long-term memory may hold prior research on this",
        "memory is prior research, not fresh evidence; "
        "confidence reduced and labelled")

    if tool == "financial_data_api" and ticker:
        return [
            FallbackStep(
                "sec_filing_search",
                {"ticker": ticker, "filing_type": "10-K"},
                "the audited 10-K carries the same statements",
                "Tier 1 filing text; figures need extraction, "
                "so precision is lower than structured XBRL"),
            FallbackStep(
                "web_search",
                {"query": f"{ticker} revenue net income latest "
                          "annual results", "num_results": 5},
                "web summaries of the reported figures",
                "Tier 4 context only; never a source for a number "
                "a filing answers"),
            memory(f"{ticker} financial statements revenue net income"),
        ]
    if tool == "sec_filing_search" and ticker:
        return [
            FallbackStep(
                "financial_data_api",
                {"ticker": ticker, "statement_type": "income_statement",
                 "period": "annual", "years": 3},
                "XBRL company facts are extracted from the filings",
                "Tier 1 numbers, but no filing narrative/risk text"),
            FallbackStep(
                "web_search",
                {"query": f"{ticker} SEC 10-K filing summary",
                 "num_results": 5},
                "coverage of the filing",
                "Tier 4 context only"),
            memory(f"{ticker} SEC filing 10-K"),
        ]
    if tool == "company_profile" and ticker:
        return [
            FallbackStep(
                "financial_data_api",
                {"ticker": ticker, "statement_type": "income_statement",
                 "period": "annual", "years": 3},
                "statements give scale and profitability without "
                "the profile fields",
                "Tier 1 numbers; sector/executives/market cap missing"),
            FallbackStep(
                "sec_filing_search",
                {"ticker": ticker, "filing_type": "10-K"},
                "Item 1 of the 10-K describes the business",
                "Tier 1 narrative; no structured profile fields"),
            FallbackStep(
                "web_search",
                {"query": f"{ticker} company profile sector industry",
                 "num_results": 5},
                "public profile summaries",
                "Tier 4 context only"),
        ]
    if tool == "peer_comparison" and ticker:
        return [
            FallbackStep(
                "company_profile", {"ticker": ticker},
                "the anchor company's own profile still bounds "
                "the comparison",
                "single-company evidence; no peer matrix"),
            FallbackStep(
                "financial_data_api",
                {"ticker": ticker, "statement_type": "ratios",
                 "period": "annual", "years": 3},
                "anchor ratios from EDGAR XBRL",
                "Tier 1 ratios for one company only"),
            memory(f"{ticker} peer comparison competitors"),
        ]
    if tool == "earnings_transcript" and ticker:
        return [
            FallbackStep(
                "sec_filing_search",
                {"ticker": ticker, "filing_type": "8-K"},
                "the 8-K earnings release is primary-source "
                "management commentary",
                "Tier 1 release, but NOT a call transcript; "
                "labelled as such"),
            FallbackStep(
                "web_search",
                {"query": f"{ticker} earnings call management "
                          "commentary", "num_results": 5},
                "coverage of the call",
                "Tier 4 context only; no dialogue reconstructed"),
            memory(f"{ticker} earnings call commentary"),
        ]
    if tool == "web_search" and query:
        return [
            FallbackStep(
                "news_sentiment",
                {"query": query, "lookback_days": 30},
                "recent headlines cover the same ground",
                "Tier 4 headlines with local sentiment scoring"),
            memory(query),
        ]
    if tool == "news_sentiment" and query:
        return [
            FallbackStep(
                "web_search", {"query": query, "num_results": 5},
                "web results show current coverage without a "
                "sentiment score",
                "Tier 4 context; tone not scored"),
            memory(query),
        ]
    if tool == "fact_checker":
        claim = str(arguments.get("claim") or "").strip()
        if claim:
            steps = [FallbackStep(
                "web_search", {"query": claim, "num_results": 5},
                "web coverage of the claim",
                "Tier 4 context; snippets alone can never "
                "\"support\" a claim")]
            if ticker:
                steps.insert(0, FallbackStep(
                    "sec_filing_search",
                    {"ticker": ticker, "filing_type": "10-K"},
                    "the filing is the Tier 1 record to check against",
                    "Tier 1 text; manual comparison required"))
            return steps
    if tool == "vector_db_search" and query:
        # Memory itself is down: fresh web evidence is the substitute,
        # labelled as not-memory so AB-4 is never inflated.
        return [FallbackStep(
            "web_search", {"query": query, "num_results": 5},
            "memory unavailable; fresh web coverage instead",
            "Tier 4 fresh evidence, not a memory hit")]
    return []


#: Tools with no honest substitute (local computation / writes).
NO_FALLBACK_TOOLS = {"calculation_engine", "report_generator",
                     "vector_db_store"}

_HTTP_STATUS_RE = re.compile(r"http (\d{3})")


def error_family(envelope: dict[str, Any]) -> str:
    """Classify a failed envelope for the trace/methodology section."""
    error = envelope.get("error") or {}
    code = error.get("code", "")
    if code == "validation_error":
        return "input_validation"
    if code == "unknown_tool":
        return "unknown_tool"
    if code == "rate_limited":
        return "rate_limit"
    if is_transient(envelope):
        return "transient_tool_execution"
    return "permanent_tool_execution"
