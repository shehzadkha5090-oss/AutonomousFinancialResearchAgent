"""Core planner/executor loop for ARA-1 (spec Sections 3 and 5).

Day 4 deliverable: the loop that turns a research query into a plan,
executes the plan step by step through the Day 2 tool registry, and
returns a trace a reviewer can inspect. Reasoning pattern (spec
Section 3): **Plan-and-Execute at the top level, with a bounded ReAct
loop inside each plan step** — Thought -> Action -> Observation, with
a strict iteration budget (default max 5 tool calls per step, and the
``ARA1_MAX_TOOL_CALLS`` budget, default 25, per research task).

Two planners share one executor:

* :class:`RuleBasedPlanner` — the deterministic demo/mock planner
  (spec Section 13). Same query, same plan, every time; no API key.
  It classifies the query by keywords, resolves well-known company
  names to tickers, and schedules memory first, high-tier sources
  before low-tier ones, and ``report_generator`` last.
* :class:`LLMPlanner` — asks a reasoning engine for the plan using
  ``agent/prompts.py`` and reads the reply with ``agent/parser.py``.
  The engine is any callable ``str -> str``; wiring a real provider
  is a later day's job, and if no callable is supplied the agent
  degrades to the rule-based planner and *says so* in the trace
  (graceful degradation, spec Section 10) instead of pretending.

Mock and live decisions take the same path: the executor formats each
step decision as Thought/Action text and parses it back through
``agent.parser.parse_step`` before dispatch. The parser is therefore
exercised on every run, and swapping the mock decision-maker for an
LLM changes nothing downstream.

Honesty rules enforced here:

* Every tool call goes through the registry (validation, cache, rate
  limit, envelope). The core never calls a handler directly.
* A failed step is recorded as a data gap and the run continues;
  nothing is invented to fill the hole.
* Mock envelopes stay labelled mock in observations, gaps and the
  generated report sections.
* Duplicate identical calls and budget overruns are blocked and
  logged, not silently allowed (loop/budget guards, spec Section 10).

Day 8 adds the rest of spec Section 10 inside the executor:
transient failures retry with exponential backoff and jitter,
permanent failures go straight to a disclosed fallback chain, a
per-tool circuit breaker stops routing calls to a repeatedly
failing tool, and the report step receives multi-source synthesis
(spec Section 9) over the gathered envelopes — findings, conflict
resolutions and original calculations, mock evidence excluded.
Retries and fallbacks spend from the same tool-call budget, and a
recovered step still records the degradation as a gap: substitute
evidence is never silently equivalent to the evidence planned.

Day 9 adds the spec Section 4 front end: every query is analysed
(``agent/query_analyzer.py`` — type, entities, ambiguity score with
reasons, temporal sensitivity) and, when ambiguous, disambiguated
(``agent/disambiguation.py`` — most likely interpretation, stated
assumptions, clarifying questions, focused scope) *before* planning.
Assumed scope entities are flagged as assumed in the plan, trace and
report; they are never presented as companies the user named.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from agent.config import Settings, load_settings
from agent.disambiguation import disambiguate
from agent.query_analyzer import analyze_query
from agent.logging_setup import get_logger, log_event
from agent.parser import parse_plan, parse_step
from agent.prompts import build_planner_prompt
from agent.reliability import (
    CircuitBreaker,
    RetryPolicy,
    error_family,
    fallback_plan,
    is_transient,
)

logger = get_logger(__name__)

#: Default ReAct budget inside one plan step (spec Section 3).
#: Counts *logical* calls (the planned call plus each fallback);
#: retry attempts of the same call count only toward the task
#: budget. Day 10 finding: with attempts counted per step, five
#: retries (Section 10) consumed the whole step budget and the
#: fallback chain could never spend - the two spec numbers only
#: compose if the step budget is logical. The task budget still
#: caps every attempt, so runaway protection is unchanged.
MAX_CALLS_PER_STEP = 5

#: Well-known company names -> ticker, for the rule-based planner.
#: Deliberately small and explicit: an unknown name is reported as an
#: assumption/gap, never guessed into a ticker. Full entity resolution
#: and disambiguation arrive Day 10 (spec Section 4).
KNOWN_COMPANIES: dict[str, str] = {
    "microsoft": "MSFT",
    "apple": "AAPL",
    "tesla": "TSLA",
    "nvidia": "NVDA",
    "amazon": "AMZN",
    "google": "GOOGL",
    "alphabet": "GOOGL",
    "meta": "META",
    "palantir": "PLTR",
    "netflix": "NFLX",
    "amd": "AMD",
    "intel": "INTC",
    "jpmorgan": "JPM",
    "goldman sachs": "GS",
    "bank of america": "BAC",
    "wells fargo": "WFC",
}

#: Words that look like tickers but are ordinary English / query terms.
_NOT_TICKERS = {
    "AI", "CEO", "CFO", "EPS", "GDP", "IPO", "SEC", "USA", "USD",
    "Q1", "Q2", "Q3", "Q4", "10K", "10Q", "AWS", "GCP", "API",
}

# Order matters: "Apple earnings vs consensus" is an earnings query,
# not a comparison, so earnings/risk win over the generic "vs".
_QUERY_TYPES = (
    ("earnings_analysis", ("earnings", "quarterly results", "beat", "miss", "consensus")),
    ("risk_assessment", ("risk", "risks", "threat", "downside")),
    ("investigative", ("contradict", "struggling", "why is", "investigate")),
    ("comparison", ("compare", "comparison", "versus", " vs ", " vs.", "peer")),
    ("sector", ("sector", "industry", "banks", "themes", "trend")),
)

_TEMPLATE_BY_TYPE = {
    "comparison": "comparative_analysis",
    "sector": "comparative_analysis",
    "earnings_analysis": "earnings_analysis",
    "risk_assessment": "risk_assessment",
    "company_profile": "company_profile",
}


# ----------------------------------------------------------------------
# Data model
# ----------------------------------------------------------------------

@dataclass
class PlanStep:
    """One numbered step of a research plan (spec Section 3)."""

    number: int
    description: str
    tool: str
    arguments: dict[str, Any] = field(default_factory=dict)
    expected_output: str = ""
    depends_on: list[int] = field(default_factory=list)
    status: str = "pending"  # pending | done | failed | skipped

    def to_dict(self) -> dict[str, Any]:
        return {
            "number": self.number,
            "description": self.description,
            "tool": self.tool,
            "arguments": self.arguments,
            "expected_output": self.expected_output,
            "depends_on": list(self.depends_on),
            "status": self.status,
        }


@dataclass
class Plan:
    """A complete research plan, written to the trace before execution."""

    query: str
    query_type: str
    tickers: list[str]
    steps: list[PlanStep]
    assumptions: list[str] = field(default_factory=list)
    planner: str = "rule_based"  # rule_based | llm
    #: Day 9 front end: query analysis + disambiguation dicts, and
    #: tickers that are assumed scope (not named by the user).
    analysis: dict[str, Any] = field(default_factory=dict)
    disambiguation: dict[str, Any] = field(default_factory=dict)
    assumed_tickers: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "query_type": self.query_type,
            "tickers": list(self.tickers),
            "assumed_tickers": list(self.assumed_tickers),
            "planner": self.planner,
            "assumptions": list(self.assumptions),
            "analysis": dict(self.analysis),
            "disambiguation": dict(self.disambiguation),
            "steps": [step.to_dict() for step in self.steps],
        }


@dataclass
class TraceEvent:
    """One entry in the run trace (Thought/Action/Observation/...)."""

    kind: str  # plan | thought | action | observation | revision | gap | budget | final
    message: str
    step: int | None = None
    data: dict[str, Any] = field(default_factory=dict)
    at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "step": self.step,
            "message": self.message,
            "data": self.data,
            "at": self.at,
        }


@dataclass
class ResearchResult:
    """Everything one research run produced, gaps included."""

    query: str
    plan: Plan
    status: str  # completed | completed_with_gaps | budget_exhausted
    observations: list[dict[str, Any]] = field(default_factory=list)
    trace: list[TraceEvent] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    tool_calls_used: int = 0
    report_markdown: str | None = None
    warnings: list[str] = field(default_factory=list)
    #: Steps recovered via a fallback chain (Day 8), with the
    #: original failure and the substitute used.
    recoveries: list[dict[str, Any]] = field(default_factory=list)
    #: Circuit-breaker snapshot at end of run (Day 8).
    reliability: dict[str, Any] = field(default_factory=dict)
    #: Synthesis output dict (Day 8), once evidence exists.
    synthesis: dict[str, Any] | None = None
    #: Wall-clock seconds for the run (Day 9, metric AB-5).
    latency_seconds: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "status": self.status,
            "plan": self.plan.to_dict(),
            "tool_calls_used": self.tool_calls_used,
            "observations": self.observations,
            "gaps": list(self.gaps),
            "warnings": list(self.warnings),
            "recoveries": list(self.recoveries),
            "reliability": dict(self.reliability),
            "synthesis": self.synthesis,
            "latency_seconds": self.latency_seconds,
            "report_markdown": self.report_markdown,
            "trace": [event.to_dict() for event in self.trace],
        }

    def render_text(self) -> str:
        """Human-readable trace, for demos and the trace gallery."""
        lines = [f"Query: {self.query}", f"Status: {self.status}", "", "Plan:"]
        for step in self.plan.steps:
            lines.append(
                f"  {step.number}. [{step.status}] {step.description} "
                f"({step.tool})"
            )
        if self.plan.assumptions:
            lines.append("")
            lines.append("Assumptions:")
            lines.extend(f"  - {item}" for item in self.plan.assumptions)
        lines.append("")
        lines.append("Trace:")
        for event in self.trace:
            prefix = f"  step {event.step} " if event.step else "  "
            lines.append(f"{prefix}{event.kind}: {event.message}")
        if self.gaps:
            lines.append("")
            lines.append("Data gaps (disclosed, never invented):")
            lines.extend(f"  - {gap}" for gap in self.gaps)
        lines.append("")
        lines.append(f"Tool calls used: {self.tool_calls_used}")
        return "\n".join(lines)


class Budget:
    """Tool-call budgets: per step and per research task (Section 3).

    The budget is a safety mechanism against infinite loops and runaway
    API costs, and it forces high-tier sources to be scheduled first.
    """

    def __init__(self, max_total: int = 25, max_per_step: int = MAX_CALLS_PER_STEP) -> None:
        if max_total <= 0 or max_per_step <= 0:
            raise ValueError("budgets must be positive")
        self.max_total = max_total
        self.max_per_step = max_per_step
        self.used_total = 0
        self._used_per_step: dict[int, int] = {}
        #: Calls held back for the final report step(s). Day 15
        #: finding: a seven-ticker comparison spent all 25 calls on
        #: evidence and the report step itself was skipped, so a run
        #: with full evidence produced no report at all.
        self.reserved = 0

    def can_spend(self, step_number: int, *,
                  logical: bool = True,
                  exempt: bool = False) -> tuple[bool, str]:
        """Whether one more call may run.

        ``logical=False`` marks a retry attempt of a call already
        counted against the step budget: it still spends from the
        task budget (every attempt is a real API call) but not
        from the per-step logical-call budget. ``exempt=True`` is
        the final report step spending from the reserved calls.
        """
        if self.used_total >= self.max_total:
            return False, f"task budget exhausted ({self.max_total} tool calls)"
        if not exempt and self.reserved and \
                self.used_total >= self.max_total - self.reserved:
            return False, (
                "task budget reserved for the final report step "
                f"({self.reserved} call(s) held back of "
                f"{self.max_total})")
        if logical and \
                self._used_per_step.get(step_number, 0) >= self.max_per_step:
            return False, (
                f"step {step_number} budget exhausted "
                f"({self.max_per_step} logical tool calls in one step)"
            )
        return True, ""

    def spend(self, step_number: int, *, logical: bool = True,
              exempt: bool = False) -> None:
        allowed, reason = self.can_spend(
            step_number, logical=logical, exempt=exempt)
        if not allowed:
            raise RuntimeError(reason)
        self.used_total += 1
        if logical:
            self._used_per_step[step_number] = \
                self._used_per_step.get(step_number, 0) + 1

    def remaining(self) -> int:
        return max(0, self.max_total - self.used_total)


# ----------------------------------------------------------------------
# Query understanding (rule-based; full disambiguation is Day 10)
# ----------------------------------------------------------------------

def extract_tickers(query: str) -> list[str]:
    """Explicitly mentioned tickers only (Day 9: via the analyser).

    Assumed scope entities from disambiguation are *not* returned
    here — "the banks" still extracts no ticker; the planner adds
    assumed entities separately and flags them as assumed.
    """
    return analyze_query(query).tickers


def classify_query(query: str, tickers: list[str]) -> str:
    """Coarse query type (spec Section 4), by keyword."""
    from agent.query_analyzer import classify_query as _classify
    return _classify(query, tickers)


# ----------------------------------------------------------------------
# Planners
# ----------------------------------------------------------------------

class RuleBasedPlanner:
    """Deterministic mock/demo planner (spec Section 13).

    Scheduling rules, straight from the spec: memory first (Section 5
    intake), high-tier sources before low-tier ones (Section 9.1),
    structured data before web search (Section 6 anti-patterns), and
    ``report_generator`` last, depending on every evidence step.
    Only tools present in the registry are scheduled, so a locked
    tool (dynamic unlock, Section 6) is never planned.
    """

    name = "rule_based"

    def __init__(self, registry: Any) -> None:
        self._registry = registry

    def plan(self, query: str) -> Plan:
        # Day 9 front end (spec Section 4): analyse, then
        # disambiguate, then plan against the focused scope.
        analysis = analyze_query(query)
        disambiguation = disambiguate(analysis)
        explicit = analysis.tickers
        assumed = [t for t in disambiguation.assumed_tickers
                   if t not in explicit]
        tickers = explicit + assumed
        query_type = analysis.query_type
        assumptions: list[str] = list(disambiguation.assumptions)
        if disambiguation.clarifying_questions:
            assumptions.append(
                "Clarifying questions a human requester would be "
                "asked: " + " ".join(disambiguation.clarifying_questions))
        for entity in analysis.entities:
            if entity.note:
                assumptions.append(
                    f"Entity note for {entity.ticker}: {entity.note}.")
        steps: list[PlanStep] = []

        def add(description: str, tool: str, arguments: dict[str, Any],
                expected: str) -> None:
            if tool not in self._registry:
                assumptions.append(
                    f"Tool {tool} is not currently unlocked, so step "
                    f"'{description}' was left out of the plan."
                )
                return
            steps.append(PlanStep(
                number=len(steps) + 1,
                description=description,
                tool=tool,
                arguments=arguments,
                expected_output=expected,
                depends_on=[],
            ))

        # 1. Intake: memory before external calls (spec Section 5).
        #    The focused interpretation is searched, not only the
        #    raw vague wording.
        memory_query = (disambiguation.interpretation
                        if disambiguation.needed else query)
        add("Check long-term memory for prior research on this query",
            "vector_db_search", {"query": memory_query, "top_k": 5},
            "Relevant stored findings, or an honest empty result")

        if tickers:
            for ticker in tickers:
                label = (f"{ticker} (assumed scope)"
                         if ticker in assumed else ticker)
                add(f"Company profile for {label}",
                    "company_profile", {"ticker": ticker},
                    "Sector, industry, market cap, executives, description")
                add(f"Financial statements for {label}",
                    "financial_data_api",
                    {"ticker": ticker, "statement_type": "income_statement",
                     "period": "annual", "years": 3},
                    "Three years of income-statement data (Tier 2)")
                filing = "10-K"
                add(f"Latest {filing} filing for {label} (Tier 1 evidence)",
                    "sec_filing_search",
                    {"ticker": ticker, "filing_type": filing},
                    "Audited filing text, date and accession number")
            if query_type in ("comparison", "sector") or len(tickers) > 1:
                add(f"Peer comparison anchored on {tickers[0]}",
                    "peer_comparison", {"ticker": tickers[0], "num_peers": 5},
                    "Peer matrix with rankings")
            if query_type == "earnings_analysis":
                assumptions.append(
                    "Earnings quarter/year were not specified in the query; "
                    "recent earnings coverage is gathered via news sentiment "
                    "and web search instead of guessing a quarter for the "
                    "transcript tool."
                )
            # Query transformation (spec Section 8, stage 1): news and
            # search tools get a focused query, not the whole research
            # sentence - "Create a comprehensive profile of Microsoft
            # Corporation" matches no headlines at all (found live on
            # Day 5), while "MSFT stock" does.
            focus = " ".join(tickers)
            add("Recent news sentiment",
                "news_sentiment",
                {"query": f"{focus} stock", "lookback_days": 30},
                "Sentiment of recent coverage (Tier 4, context only)")
            add("Recent developments via web search",
                "web_search",
                {"query": f"{focus} latest developments analyst outlook",
                 "num_results": 5},
                "Current news/analysis links (Tier 4, never for numbers "
                "a filing or statement answers)")
        else:
            add("Recent news sentiment on the theme",
                "news_sentiment", {"query": query, "lookback_days": 30},
                "Sentiment of recent coverage (Tier 4)")
            add("Web search on the theme",
                "web_search", {"query": query, "num_results": 5},
                "Current coverage links (Tier 4)")

        # Last: assemble the report from whatever evidence arrived.
        template = _TEMPLATE_BY_TYPE.get(query_type, "full_research_report")
        evidence_steps = [step.number for step in steps]
        add("Assemble the research report from gathered evidence",
            "report_generator",
            {"template": template, "sections": [], "sources": []},
            "Markdown report with citations and a data-gaps section")
        if steps and steps[-1].tool == "report_generator":
            steps[-1].depends_on = evidence_steps

        return Plan(query=query, query_type=query_type, tickers=tickers,
                    steps=steps, assumptions=assumptions, planner=self.name,
                    analysis=analysis.to_dict(),
                    disambiguation=disambiguation.to_dict(),
                    assumed_tickers=assumed)


class LLMPlanner:
    """Planner backed by a reasoning engine callable ``str -> str``.

    The prompt comes from ``agent/prompts.py``; the reply is read by
    ``agent/parser.py``. Steps naming tools that are not unlocked are
    dropped with a recorded assumption — the model cannot plan a call
    the registry would refuse.
    """

    name = "llm"

    def __init__(self, registry: Any, llm_client: Callable[[str], str]) -> None:
        self._registry = registry
        self._llm_client = llm_client

    def plan(self, query: str) -> Plan:
        reply = self._llm_client(build_planner_prompt(query, self._registry))
        parsed = parse_plan(reply)
        if not parsed.ok:
            raise ValueError(
                "planner output could not be parsed: " + "; ".join(parsed.errors)
            )
        assumptions = list(parsed.assumptions)
        steps: list[PlanStep] = []
        for raw in parsed.steps:
            if raw["tool"] not in self._registry:
                assumptions.append(
                    f"Planner proposed locked/unknown tool {raw['tool']}; "
                    "that step was dropped."
                )
                continue
            steps.append(PlanStep(
                number=len(steps) + 1,
                description=raw["description"],
                tool=raw["tool"],
                arguments=raw["arguments"],
                expected_output=raw["expected_output"],
                depends_on=[n for n in raw["depends_on"] if 1 <= n <= len(parsed.steps)],
            ))
        if not steps:
            raise ValueError("planner proposed no usable steps")
        analysis = analyze_query(query)
        disambiguation = disambiguate(analysis)
        tickers = analysis.tickers + [
            t for t in disambiguation.assumed_tickers
            if t not in analysis.tickers]
        return Plan(query=query, query_type=analysis.query_type,
                    tickers=tickers, steps=steps, assumptions=assumptions,
                    planner=self.name, analysis=analysis.to_dict(),
                    disambiguation=disambiguation.to_dict(),
                    assumed_tickers=list(disambiguation.assumed_tickers))


# ----------------------------------------------------------------------
# Executor / agent
# ----------------------------------------------------------------------

class ResearchAgent:
    """Plan-and-Execute agent over a tool registry.

    Parameters mirror the Day 3 settings: the task budget comes from
    ``settings.max_tool_calls`` and mock/live mode from
    ``settings.effective_mode``. In live mode without an ``llm_client``
    the agent degrades to the rule-based planner and records a warning
    — it never pretends an LLM planned the run.
    """

    def __init__(
        self,
        registry: Any,
        settings: Settings | None = None,
        llm_client: Callable[[str], str] | None = None,
        max_calls_per_step: int = MAX_CALLS_PER_STEP,
        retry_policy: RetryPolicy | None = None,
        circuit_breaker: CircuitBreaker | None = None,
    ) -> None:
        self._registry = registry
        self._settings = settings or load_settings(env={}, dotenv_path=None)
        self._llm_client = llm_client
        self._max_calls_per_step = max_calls_per_step
        # Day 8 reliability: injectable so tests control time/jitter.
        self._retry_policy = retry_policy or RetryPolicy()
        self._circuit_breaker = circuit_breaker or CircuitBreaker()

    # -- planning -------------------------------------------------------

    def _make_plan(self, query: str, warnings: list[str]) -> Plan:
        if self._settings.mock_mode:
            return RuleBasedPlanner(self._registry).plan(query)
        if self._llm_client is None:
            warnings.append(
                "Live mode requested and an LLM key is configured, but no "
                "LLM client is wired yet (provider integration is a later "
                "day); the deterministic rule-based planner was used."
            )
            return RuleBasedPlanner(self._registry).plan(query)
        try:
            return LLMPlanner(self._registry, self._llm_client).plan(query)
        except Exception as exc:  # planner failure must not kill the run
            warnings.append(
                f"LLM planner failed ({type(exc).__name__}: {exc}); "
                "fell back to the deterministic rule-based planner."
            )
            return RuleBasedPlanner(self._registry).plan(query)

    # -- execution --------------------------------------------------------

    def run(self, query: str) -> ResearchResult:
        query = (query or "").strip()
        if not query:
            raise ValueError("research query must not be empty")

        started = time.monotonic()
        warnings: list[str] = list(self._settings.warnings)
        plan = self._make_plan(query, warnings)
        budget = Budget(max_total=self._settings.max_tool_calls,
                        max_per_step=self._max_calls_per_step)
        result = ResearchResult(query=query, plan=plan, status="completed",
                                warnings=warnings)
        trace = result.trace

        if plan.analysis:
            trace.append(TraceEvent(
                "analysis",
                f"query type={plan.analysis.get('query_type')}, "
                f"ambiguity={plan.analysis.get('ambiguity_score')}, "
                f"temporal={plan.analysis.get('temporal_sensitivity')}"
                + (f", assumed scope={plan.assumed_tickers} "
                   "(stated assumptions, not user-named)"
                   if plan.assumed_tickers else ""),
                data={"analysis": plan.analysis,
                      "disambiguation": plan.disambiguation},
            ))
        trace.append(TraceEvent(
            "plan",
            f"{len(plan.steps)} steps planned by {plan.planner} planner "
            f"(type={plan.query_type}, tickers={plan.tickers or 'none'}, "
            f"budget={budget.max_total} calls)",
            data={"plan": plan.to_dict()},
        ))
        log_event(logger, "plan_created", steps=len(plan.steps),
                  planner=plan.planner, query_type=plan.query_type)

        seen_calls: set[str] = set()
        # Signatures of every planned call, so a fallback never
        # duplicates evidence a later step will gather anyway.
        planned_signatures = {
            f"{step.tool}:{json.dumps(step.arguments, sort_keys=True, default=str)}"
            for step in plan.steps
        }
        for index, step in enumerate(plan.steps):
            # Day 15: hold back one call per remaining report step
            # so evidence gathering can never starve the report.
            budget.reserved = sum(
                1 for later in plan.steps[index:]
                if later.tool == "report_generator")
            self._execute_step(step, result, budget, seen_calls,
                               planned_signatures)

        if result.synthesis is None:
            # No report step ran (e.g. an LLM plan without one):
            # synthesis still runs over whatever evidence arrived.
            self._synthesise(result)
        result.reliability = {
            "circuit_breaker": self._circuit_breaker.snapshot(),
            "recoveries": len(result.recoveries),
        }
        result.tool_calls_used = budget.used_total
        if any("budget exhausted" in gap for gap in result.gaps) \
                and not result.report_markdown:
            # Budget ran out before a report could be assembled.
            # If the report was delivered (Day 15 reserve), skipped
            # evidence steps are disclosed gaps, not a failed run.
            result.status = "budget_exhausted"
        elif result.gaps:
            result.status = "completed_with_gaps"
        trace.append(TraceEvent(
            "final",
            f"run {result.status}: {budget.used_total} tool calls, "
            f"{len(result.observations)} observations, "
            f"{len(result.recoveries)} fallback recoveries, "
            f"{len(result.gaps)} disclosed gaps",
        ))
        result.latency_seconds = time.monotonic() - started
        log_event(logger, "run_finished", status=result.status,
                  tool_calls=budget.used_total, gaps=len(result.gaps))
        return result

    # -- Day 8: dispatch with retries, fallbacks, circuit breaker ------

    def _execute_step(self, step: PlanStep, result: ResearchResult,
                      budget: Budget, seen_calls: set[str],
                      planned_signatures: set[str]) -> None:
        trace = result.trace

        # Dependencies: a step whose evidence base failed still runs
        # (graceful degradation) except the report, which assembles
        # whatever arrived — but the shortfall is put on the record.
        failed_deps = [
            n for n in step.depends_on
            if result.plan.steps[n - 1].status in ("failed", "skipped")
        ] if step.depends_on else []
        if failed_deps:
            trace.append(TraceEvent(
                "revision",
                f"step {step.number} proceeds with reduced evidence: "
                f"dependencies {failed_deps} did not succeed",
                step=step.number,
            ))

        arguments = dict(step.arguments)
        if step.tool == "report_generator":
            arguments = self._report_arguments(step, result)

        # The decision-maker is the plan itself (mock) or an LLM plan
        # step — formatted as Thought/Action text and parsed back,
        # exactly as an LLM decision would be, so the parser is
        # exercised on every run.
        thought = (
            f"Step {step.number}: {step.description}. "
            f"Expected: {step.expected_output or 'evidence for the report'}."
        )
        decision_text = (
            f"Thought: {thought}\n"
            f"Action: {json.dumps({'tool': step.tool, 'arguments': arguments})}"
        )
        decision = parse_step(decision_text)
        trace.append(TraceEvent("thought", decision.thought or thought,
                                step=step.number))
        if not decision.ok or decision.action is None:
            step.status = "failed"
            gap = (f"Step {step.number} ({step.tool}) could not be "
                   f"formed: {'; '.join(decision.errors)}")
            result.gaps.append(gap)
            trace.append(TraceEvent("gap", gap, step=step.number))
            return

        call = decision.action
        outcome = self._dispatch(step, call.tool, call.arguments, result,
                                 budget, seen_calls, planned_signatures,
                                 primary=True)
        if outcome is None:
            return  # loop/budget guard already recorded; status set
        envelope, recovered_via = outcome

        if envelope["error"] is None:
            step.status = "done"
            if recovered_via:
                # Recovered, but degraded: the planned evidence is
                # still missing, so the gap stays on the record.
                gap = (f"Step {step.number} ({call.tool}) did not "
                       f"succeed as planned; evidence recovered via "
                       f"fallback {recovered_via}. Substitute evidence "
                       "is lower-confidence and labelled as such.")
                result.gaps.append(gap)
                trace.append(TraceEvent("gap", gap, step=step.number))
            if call.tool == "report_generator" and isinstance(
                    envelope["data"], dict):
                result.report_markdown = envelope["data"].get("markdown")
            # Day 13 (XOM successor registrant): a financial call can
            # succeed yet return zero statement rows (no 10-K under
            # the current registrant yet). That empty payload must
            # reach the report's data-gaps section and the run
            # status, not pass as silent success.
            if call.tool == "financial_data_api" and not envelope.get(
                    "mock") and isinstance(envelope["data"], dict) \
                    and not envelope["data"].get("statements"):
                data = envelope["data"]
                gap = (
                    f"Step {step.number} (financial_data_api) returned "
                    f"no {data.get('period', 'annual')} "
                    f"{data.get('statement_type', 'statement')} rows "
                    f"for {data.get('ticker', 'the company')} "
                    f"(registrant {data.get('company_name', 'unknown')}, "
                    f"CIK {data.get('cik', 'unknown')}); quantitative "
                    "findings for it are a disclosed gap, not "
                    "evidence - no figures were borrowed from a "
                    "predecessor registrant or another company.")
                result.gaps.append(gap)
                trace.append(TraceEvent("gap", gap, step=step.number))
            return

        step.status = "failed"
        error = envelope["error"]
        gap = (f"Step {step.number} ({call.tool}) failed: "
               f"{error['code']} - {error['message']} "
               f"({error_family(envelope)}; retries/fallbacks "
               "exhausted or unavailable)")
        result.gaps.append(gap)
        trace.append(TraceEvent("gap", gap, step=step.number,
                                data={"error": error}))
        log_event(logger, "step_failed", step=step.number,
                  tool=call.tool, code=error["code"])

    def _dispatch(self, step: PlanStep, tool: str,
                  arguments: dict[str, Any], result: ResearchResult,
                  budget: Budget, seen_calls: set[str],
                  planned_signatures: set[str], *, primary: bool,
                  allow_fallbacks: bool = True
                  ) -> tuple[dict[str, Any], str | None] | None:
        """Call one tool with retry/breaker/fallback discipline.

        Returns ``(envelope, recovered_via)``; ``recovered_via`` names
        the fallback tool when the primary call failed but a
        substitute succeeded. Returns ``None`` only when a guard
        (loop/budget) stopped the primary call before it ran, with
        the step status and gap already recorded.
        """
        trace = result.trace
        signature = (f"{tool}:"
                      f"{json.dumps(arguments, sort_keys=True, default=str)}")
        if signature in seen_calls:
            if primary:
                step.status = "skipped"
                gap = (f"Step {step.number} ({tool}) skipped: identical "
                       "call already made in this run (loop guard).")
                result.gaps.append(gap)
                trace.append(TraceEvent("gap", gap, step=step.number))
            return None

        last_envelope: dict[str, Any] | None = None
        if not self._circuit_breaker.allow(tool):
            trace.append(TraceEvent(
                "circuit",
                f"circuit breaker open for {tool}; not routing the "
                "call, going straight to fallbacks",
                step=step.number, data={"tool": tool}))
            last_envelope = {
                "tool": tool, "source": "circuit breaker (Day 8)",
                "reliability_tier": 5, "data": None, "cached": False,
                "mock": False,
                "error": {"code": "circuit_open",
                          "message": f"{tool} failed repeatedly; "
                                     "breaker open for cooling-off",
                          "details": None},
            }
        else:
            attempts = 0
            while attempts < self._retry_policy.max_attempts:
                attempts += 1
                allowed, reason = budget.can_spend(
                    step.number, logical=(attempts == 1),
                    exempt=(tool == "report_generator"))
                if not allowed:
                    if primary and attempts == 1 and last_envelope is None:
                        step.status = "skipped"
                        gap = (f"Step {step.number} ({tool}) skipped: "
                               f"{reason}.")
                        result.gaps.append(gap)
                        trace.append(TraceEvent("budget", gap,
                                                step=step.number))
                        return None
                    trace.append(TraceEvent(
                        "budget",
                        f"step {step.number} ({tool}): {reason}; "
                        "stopping retries/fallbacks",
                        step=step.number))
                    break
                budget.spend(step.number, logical=(attempts == 1),
                             exempt=(tool == "report_generator"))
                seen_calls.add(signature)
                trace.append(TraceEvent(
                    "action",
                    f"{tool}({json.dumps(arguments, default=str)})"
                    + (f" [retry {attempts - 1}]" if attempts > 1 else ""),
                    step=step.number,
                    data={"tool": tool, "arguments": arguments,
                          "attempt": attempts},
                ))
                envelope = self._registry.call(tool, arguments)
                result.observations.append(envelope)
                last_envelope = envelope
                if envelope["error"] is None:
                    self._circuit_breaker.record_success(tool)
                    if attempts > 1:
                        # Day 15 finding: a call that failed then
                        # succeeded on retry left an errored
                        # observation with no recovery on record, so
                        # the failure looked undisclosed. Record it
                        # with the same shape as a fallback recovery.
                        result.recoveries.append({
                            "step": step.number, "failed_tool": tool,
                            "fallback_tool": f"{tool} (retry)",
                            "reason": (f"transient failure recovered "
                                       f"on attempt {attempts} of "
                                       f"{self._retry_policy.max_attempts}"),
                            "confidence_note": "same tool, same tier",
                            "original_error": next(
                                (o["error"] for o in reversed(
                                    result.observations[:-1])
                                 if o["tool"] == tool and o.get("error")),
                                None),
                        })
                        log_event(logger, "retry_recovered",
                                  step=step.number, tool=tool,
                                  attempt=attempts)
                    mock_note = (" [MOCK - do not cite]"
                                 if envelope.get("mock") else "")
                    trace.append(TraceEvent(
                        "observation",
                        f"{tool} ok: source={envelope['source']}, "
                        f"tier={envelope['reliability_tier']}, "
                        f"cached={envelope['cached']}{mock_note}",
                        step=step.number,
                        data={"tool": tool,
                              "mock": bool(envelope.get("mock"))},
                    ))
                    return envelope, None
                state = self._circuit_breaker.record_failure(tool)
                error = envelope["error"]
                trace.append(TraceEvent(
                    "observation",
                    f"{tool} failed (attempt {attempts}): "
                    f"{error['code']} - {error['message']} "
                    f"[{error_family(envelope)}; breaker {state}]",
                    step=step.number, data={"error": error}))
                if state == "open" and \
                        attempts < self._retry_policy.max_attempts:
                    # Day 10 finding: without this stop, the retry
                    # loop kept hammering a tool whose breaker had
                    # already opened, burning the task budget before
                    # later steps (including the report) could run.
                    # An open breaker means "known dead": go straight
                    # to fallbacks, which is its whole purpose.
                    trace.append(TraceEvent(
                        "circuit",
                        f"circuit breaker opened for {tool} after "
                        f"{attempts} failed attempt(s); stopping "
                        "retries, going straight to fallbacks",
                        step=step.number, data={"tool": tool}))
                    break
                if is_transient(envelope) and \
                        attempts < self._retry_policy.max_attempts:
                    delay = self._retry_policy.wait_before_retry(attempts)
                    trace.append(TraceEvent(
                        "retry",
                        f"transient failure; retrying {tool} after "
                        f"{delay:.2f}s backoff (attempt "
                        f"{attempts + 1} of "
                        f"{self._retry_policy.max_attempts})",
                        step=step.number,
                        data={"tool": tool, "delay_seconds": delay}))
                    continue
                break

        # Primary call failed (or breaker open): fallback chain.
        if allow_fallbacks and last_envelope is not None:
            for fallback in fallback_plan(tool, arguments):
                fb_signature = (
                    f"{fallback.tool}:"
                    f"{json.dumps(fallback.arguments, sort_keys=True, default=str)}")
                if fallback.tool not in self._registry:
                    trace.append(TraceEvent(
                        "fallback",
                        f"fallback {fallback.tool} not unlocked; "
                        "skipping", step=step.number))
                    continue
                if fb_signature in seen_calls or \
                        fb_signature in planned_signatures:
                    trace.append(TraceEvent(
                        "fallback",
                        f"fallback {fallback.tool} duplicates a call "
                        "already made or planned; skipping",
                        step=step.number))
                    continue
                trace.append(TraceEvent(
                    "fallback",
                    f"trying fallback {fallback.tool} for {tool}: "
                    f"{fallback.reason} ({fallback.confidence_note})",
                    step=step.number,
                    data={"from_tool": tool, "to_tool": fallback.tool}))
                outcome = self._dispatch(
                    step, fallback.tool, fallback.arguments, result,
                    budget, seen_calls, planned_signatures,
                    primary=False, allow_fallbacks=False)
                if outcome is not None and outcome[0]["error"] is None:
                    result.recoveries.append({
                        "step": step.number, "failed_tool": tool,
                        "fallback_tool": fallback.tool,
                        "reason": fallback.reason,
                        "confidence_note": fallback.confidence_note,
                        "original_error": last_envelope["error"],
                    })
                    log_event(logger, "fallback_recovered",
                              step=step.number, tool=tool,
                              fallback=fallback.tool)
                    return outcome[0], (f"{fallback.tool} "
                                        f"({fallback.confidence_note})")
        if last_envelope is None:  # budget stopped a fallback-only path
            return None
        return last_envelope, None

    # -- Day 8: synthesis + report assembly ------------------------------

    def _synthesise(self, result: ResearchResult) -> Any:
        """Run synthesis over observations; store the dict on result.

        Day 11 testing finding: a comparison run gathered both
        companies' evidence but synthesis ran for the first ticker
        only, so the second company silently vanished from the
        report. Multi-ticker plans now synthesise each named company
        separately (never pooled - each narrative spine stays one
        company's series) and merge the findings, each labelled with
        its ticker. Sentiment/fact-check envelopes name the primary
        company, so they are not reused for the others; their
        alignment gap is stated instead of borrowed.
        """
        from synthesis.engine import SynthesisEngine, SynthesisResult

        tickers = list(dict.fromkeys(result.plan.tickers))
        engine = SynthesisEngine()
        if len(tickers) <= 1:
            synthesis = engine.synthesise(
                result.observations,
                ticker=tickers[0] if tickers else None)
        else:
            synthesis = SynthesisResult(ticker=tickers[0])
            seen_resolutions: set[tuple] = set()
            for index, ticker in enumerate(tickers):
                envelopes = result.observations if index == 0 else [
                    e for e in result.observations
                    if e["tool"] not in ("news_sentiment", "fact_checker")]
                part = engine.synthesise(envelopes, ticker=ticker)
                for finding in part.findings:
                    if ticker not in finding.text:
                        finding.text = f"{ticker}: {finding.text}"
                    synthesis.findings.append(finding)
                for resolution in part.resolutions:
                    key = (resolution.ticker, resolution.metric,
                           resolution.status, resolution.explanation)
                    if key not in seen_resolutions:
                        seen_resolutions.add(key)
                        synthesis.resolutions.append(resolution)
                for calc in part.calculations:
                    if ticker not in calc["description"]:
                        calc = {**calc, "description":
                                f"{ticker} {calc['description']}"}
                    synthesis.calculations.append(calc)
                for gap in part.gaps:
                    labelled = f"{ticker}: {gap}"
                    if labelled not in synthesis.gaps:
                        synthesis.gaps.append(labelled)
                synthesis.excluded_mock_tools.extend(
                    part.excluded_mock_tools)
                synthesis.failed_tools.extend(part.failed_tools)
                if index == 0:
                    synthesis.alignment = part.alignment
        result.synthesis = synthesis.to_dict()
        if len(tickers) > 1:
            result.synthesis["tickers"] = tickers
        result.trace.append(TraceEvent(
            "synthesis",
            f"{len(synthesis.findings)} findings, "
            f"{len(synthesis.resolutions)} conflict resolution(s), "
            f"{len(synthesis.calculations)} original calculation(s), "
            f"alignment={synthesis.alignment}",
            data={"cross_source_points": synthesis.cross_source_points}))
        return synthesis

    def _report_arguments(self, step: PlanStep,
                          result: ResearchResult) -> dict[str, Any]:
        """Build report sections from observations gathered so far.

        Day 8: sections now carry synthesis (themed findings,
        conflict resolutions, original calculations) over the live
        evidence, plus provenance, gaps and assumptions. Mock
        evidence is labelled and excluded from synthesis, never
        laundered into findings (spec Sections 9 and 10).
        """
        sections: list[str] = []
        sources: list[str] = []
        if result.plan.disambiguation.get("needed"):
            from agent.disambiguation import Disambiguation
            from agent.query_analyzer import Entity
            raw = result.plan.disambiguation
            sections.append(Disambiguation(
                original_query=raw.get("original_query", result.query),
                interpretation=raw.get("interpretation", ""),
                assumed_entities=[Entity(**e) for e in
                                  raw.get("assumed_entities", [])],
                assumptions=raw.get("assumptions", []),
                clarifying_questions=raw.get("clarifying_questions", []),
                alternatives_considered=raw.get(
                    "alternatives_considered", []),
                scope=raw.get("scope", {}),
                confidence=raw.get("confidence", 0.0),
                needed=True).render_markdown())
        if result.plan.assumptions:
            sections.append(
                "## Assumptions\n" + "\n".join(
                    f"- {item}" for item in result.plan.assumptions)
            )
        evidence_lines = []
        for envelope in result.observations:
            label = "MOCK, do not cite" if envelope.get("mock") else "live"
            if envelope["error"] is None:
                # Name the company the evidence is about (Day 11:
                # comparison reports listed tools without tickers,
                # so gathered evidence could not be traced per
                # company from the report alone).
                data = envelope.get("data") or {}
                subject = (f" ({data['ticker']})"
                           if isinstance(data, dict)
                           and data.get("ticker") else "")
                evidence_lines.append(
                    f"- {envelope['tool']}{subject}: "
                    f"{envelope['source']} "
                    f"(tier {envelope['reliability_tier']}, {label}, "
                    f"retrieved {envelope['retrieved_at']})"
                )
                sources.append(
                    f"{envelope['tool']} - {envelope['source']} "
                    f"(tier {envelope['reliability_tier']}, {label})"
                )
            else:
                evidence_lines.append(
                    f"- {envelope['tool']}: FAILED "
                    f"({envelope['error']['code']})"
                )
        sections.append(
            "## Evidence gathered\n"
            + ("\n".join(evidence_lines) or "- (no evidence gathered)")
        )
        synthesis = self._synthesise(result)
        sections.append(synthesis.render_markdown())
        if result.recoveries:
            sections.append(
                "## Error recovery (methodology)\n" + "\n".join(
                    f"- Step {r['step']}: {r['failed_tool']} failed "
                    f"({(r['original_error'] or {}).get('code')}); "
                    f"recovered via {r['fallback_tool']} — "
                    f"{r['reason']} ({r['confidence_note']})."
                    for r in result.recoveries))
        if result.gaps:
            sections.append(
                "## Data gaps\n" + "\n".join(f"- {gap}" for gap in result.gaps)
            )
        sections.append(
            "## Disclaimer\nResearch exercise only - not investment advice."
        )
        return {
            "template": step.arguments.get("template", "full_research_report"),
            "sections": sections,
            "sources": sources,
        }
