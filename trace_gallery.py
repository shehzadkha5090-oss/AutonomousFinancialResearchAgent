"""Generate docs/trace_gallery.md from real offline agent runs (Day 10).

A trace gallery is only worth reading if the traces are real. Every
scenario below runs the actual ``ResearchAgent`` (planner, executor,
reliability discipline, synthesis, report assembly) and renders its
actual plan, trace events, recoveries and gaps. The registry is the
Day 2 stub registry, so tool payloads are MOCK and labelled as such
in every trace — the gallery demonstrates *agent behaviour* (planning,
disambiguation, retries, fallbacks, circuit breaking, graceful
degradation), not financial data. Live-data behaviour is in
``results/challenge_1.md`` … ``results/challenge_8.md``.

Failure scenarios use the same fault-injection wrapper as Challenge 8
(``agent/fault_injection.py``), plus one fail-first-N wrapper for the
retry scenario. Retry sleepers are no-ops so generation is instant;
the backoff delays the policy *would* wait are still in the trace.

Run:  python3 trace_gallery.py   # writes docs/trace_gallery.md
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agent import CircuitBreaker, ResearchAgent, RetryPolicy, load_settings
from agent.fault_injection import FaultInjectingRegistry
from tools import build_default_registry

FAST = RetryPolicy(sleeper=lambda _seconds: None, jitter_seconds=0.0)
OUT = Path(__file__).parent / "docs" / "trace_gallery.md"


class FailFirstRegistry:
    """Fail the first N calls to named tools, then pass through.

    Models a transient outage that recovers — the case retry with
    backoff exists for. Failures are labelled simulated, exactly
    like Challenge 8 fault injection.
    """

    def __init__(self, registry: Any, fail_first: dict[str, int]) -> None:
        self._registry = registry
        self._remaining = dict(fail_first)

    def call(self, name: str, arguments: dict | None = None,
             **kwargs: Any) -> dict:
        if self._remaining.get(name, 0) > 0:
            self._remaining[name] -= 1
            return {
                "tool": name,
                "source": "simulated transient failure (trace gallery)",
                "reliability_tier": 5, "data": None, "cached": False,
                "mock": False,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "error": {"code": "tool_error",
                          "message": f"simulated HTTP 503 service "
                                     f"unavailable: {name} (trace "
                                     "gallery, not a real outage)",
                          "details": {"simulated": True}},
            }
        return self._registry.call(name, arguments, **kwargs)

    def __contains__(self, name: str) -> bool:
        return name in self._registry

    def list_tools(self) -> list[str]:
        return self._registry.list_tools()


def _settings():
    return load_settings(env={}, dotenv_path=None)


def _run(registry, query: str, **agent_kwargs):
    agent = ResearchAgent(registry, settings=_settings(),
                          retry_policy=FAST, **agent_kwargs)
    return agent.run(query)


def _render(title: str, purpose: str, setup: str, result) -> str:
    lines = [f"## {title}", "", f"**Purpose:** {purpose}", "",
             f"**Setup:** {setup}", "",
             f"**Query:** \"{result.query}\"", "",
             "**Plan the agent made by itself:**", "",
             "| Step | Tool | Description | Status |",
             "|---|---|---|---|"]
    for step in result.plan.steps:
        lines.append(f"| {step.number} | {step.tool} | "
                     f"{step.description} | {step.status} |")
    lines += ["", "**Trace (actual events, in order):**", "",
              "| # | Kind | Step | Event |", "|---|---|---|---|"]
    for index, event in enumerate(result.trace, start=1):
        message = " ".join(event.message.split())
        if len(message) > 220:
            message = message[:217] + "..."
        message = message.replace("|", "\\|")
        lines.append(f"| {index} | {event.kind} | "
                     f"{event.step or '-'} | {message} |")
    lines += ["",
              f"**Outcome:** status `{result.status}`; "
              f"{result.tool_calls_used} tool calls; "
              f"{len(result.recoveries)} fallback recoveries; "
              f"{len(result.gaps)} disclosed gaps."]
    if result.recoveries:
        lines += ["", "Recoveries:"]
        lines += [f"- Step {r['step']}: {r['failed_tool']} -> "
                  f"{r['fallback_tool']} ({r['confidence_note']})"
                  for r in result.recoveries]
    if result.gaps:
        lines += ["", "Disclosed gaps (never filled by invention):"]
        lines += [f"- {gap}" for gap in result.gaps]
    lines.append("")
    return "\n".join(lines)


def build_gallery() -> str:
    sections = [
        "# ARA-1 Trace Gallery",
        "",
        f"Generated {datetime.now(timezone.utc).date().isoformat()} "
        "by `python3 trace_gallery.py`. Every trace below is a real "
        "run of the agent (planner, executor, Day 8 reliability, "
        "Day 9 disambiguation, synthesis, report assembly) against "
        "the stub registry, so tool payloads are **MOCK and labelled "
        "as such** — this gallery demonstrates agent behaviour, not "
        "financial data. Live-data runs are the eight challenge "
        "reports in `results/`. Failure scenarios use the Challenge "
        "8 fault-injection wrapper; injected failures say "
        "\"simulated\" in the trace. Retry backoff delays are shown "
        "as the policy computed them; the gallery sleeper is a "
        "no-op so generation is instant.",
        "",
    ]

    # 1. Standard planning and execution.
    result = _run(build_default_registry(),
                  "Create a comprehensive profile of Microsoft "
                  "Corporation")
    sections.append(_render(
        "1. Standard run — plan, execute, report",
        "The baseline loop: memory first, high-tier sources before "
        "web search, report last, every step traced as "
        "Thought/Action/Observation.",
        "Stub registry, no failures.",
        result))

    # 2. Ambiguous query disambiguation.
    result = _run(build_default_registry(),
                  "What's happening with the banks?")
    sections.append(_render(
        "2. Ambiguous query — disambiguation before planning",
        "A vague question is analysed (ambiguity score with "
        "reasons), interpreted with stated assumptions and flagged "
        "assumed scope, then planned — never refused, never "
        "silently guessed.",
        "Stub registry, no failures.",
        result))

    # 3. Transient failure recovered by retry.
    flaky = FailFirstRegistry(build_default_registry(),
                              {"financial_data_api": 2})
    result = _run(flaky,
                  "Create a comprehensive profile of Microsoft "
                  "Corporation")
    sections.append(_render(
        "3. Transient failure — retry with backoff",
        "The financial-data tool fails twice with a simulated "
        "HTTP 503, then recovers. The executor retries with "
        "exponential backoff and jitter instead of giving up or "
        "inventing the numbers.",
        "Fail-first-2 wrapper on financial_data_api.",
        result))

    # 4. Permanent failure recovered by fallback chain.
    faulty = FaultInjectingRegistry(
        build_default_registry(), failure_rate=1.0,
        faulted_tools=("financial_data_api",), seed=8)
    result = _run(faulty,
                  "Create a comprehensive profile of Microsoft "
                  "Corporation")
    sections.append(_render(
        "4. Tool down — fallback chain recovery",
        "Financial data never recovers, so after retries the "
        "executor walks the fallback chain (filing, web, memory), "
        "skipping substitutes already planned, and labels the "
        "substitute evidence lower-confidence.",
        "100% simulated failure on financial_data_api.",
        result))

    # 5. Circuit breaker opens across runs sharing one breaker.
    breaker = CircuitBreaker(failure_threshold=3,
                             cooldown_seconds=60.0)
    faulty = FaultInjectingRegistry(
        build_default_registry(), failure_rate=1.0,
        faulted_tools=("financial_data_api", "sec_filing_search"),
        seed=8)
    first = _run(faulty,
                 "Create a comprehensive profile of Microsoft "
                 "Corporation",
                 circuit_breaker=breaker)
    second = _run(faulty,
                  "Create a comprehensive profile of Microsoft "
                  "Corporation",
                  circuit_breaker=breaker)
    sections.append(_render(
        "5. Circuit breaker — stop routing to a dead tool",
        "Two runs share one circuit breaker while both evidence "
        "tools fail at 100%. The first run's repeated failures "
        "open the breakers; the second run routes straight to "
        "fallbacks instead of burning its call budget retrying "
        "dead tools (the Challenge 8 scenario).",
        "100% simulated failure on financial_data_api and "
        "sec_filing_search; shared CircuitBreaker(threshold=3). "
        "First run shown in outcome note; second run traced.",
        second))
    sections.append(
        f"First run (for comparison): status `{first.status}`, "
        f"{first.tool_calls_used} tool calls, breaker afterwards "
        f"{breaker.snapshot()}. The second run above spends its "
        "budget on fallbacks and the report, not on retries "
        "against tools already known to be down.\n")

    # 6. Everything external failing: graceful degradation.
    evidence_tools = tuple(
        tool for tool in build_default_registry().list_tools()
        if tool not in ("report_generator", "calculation_engine"))
    faulty = FaultInjectingRegistry(
        build_default_registry(), failure_rate=1.0,
        faulted_tools=evidence_tools, seed=8)
    result = _run(faulty,
                  "Create a comprehensive profile of Microsoft "
                  "Corporation")
    sections.append(_render(
        "6. All external tools failing — graceful degradation",
        "The worst case: every evidence tool is down. The agent "
        "still finishes, assembles a report from whatever arrived, "
        "and discloses every missing piece. An honest gap scores "
        "better than a confident fabrication.",
        "100% simulated failure on every evidence tool "
        "(report generator left running).",
        result))

    sections += [
        "## How to read these traces",
        "",
        "- `analysis` — Day 9 query analysis/disambiguation, "
        "before planning.",
        "- `plan` — the plan the agent made by itself, with budget.",
        "- `thought` / `action` / `observation` — the bounded "
        "ReAct loop inside each plan step.",
        "- `retry` / `fallback` / `circuit` — Day 8 reliability "
        "engaging, in that order.",
        "- `revision` — a step proceeding with reduced evidence "
        "because a dependency failed.",
        "- `synthesis` — findings/conflict resolutions derived "
        "from the evidence that actually arrived (mock excluded).",
        "- `gap` — a disclosed shortfall. Gaps are a feature: "
        "they are where the agent refuses to invent.",
        "- `final` — status, calls, observations, recoveries, gaps.",
        "",
    ]
    return "\n".join(sections)


def main() -> int:
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(build_gallery(), encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
