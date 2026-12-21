"""ARA-1 agent package: configuration, logging, and the core loop.

Day 3: environment/configuration in ``agent/config.py`` and structured
logging in ``agent/logging_setup.py``. Day 4: the planner/executor
core in ``agent/core.py``, the system prompt in ``agent/prompts.py``
and the output parser in ``agent/parser.py``. Day 8: retries,
fallback chains and the circuit breaker in ``agent/reliability.py``
(spec Section 10), wired into the executor. Day 9: query analysis
and disambiguation (spec Section 4) in ``agent/query_analyzer.py``
and ``agent/disambiguation.py``, run before planning. Day 10:
simulated tool failure for Challenge 8 in
``agent/fault_injection.py``.
"""

from agent.config import ConfigError, Settings, load_settings
from agent.disambiguation import Disambiguation, disambiguate
from agent.query_analyzer import Entity, QueryAnalysis, analyze_query
from agent.core import (
    Budget,
    LLMPlanner,
    Plan,
    PlanStep,
    ResearchAgent,
    ResearchResult,
    RuleBasedPlanner,
)
from agent.logging_setup import get_logger, log_event, setup_logging
from agent.parser import parse_plan, parse_step
from agent.prompts import build_planner_prompt, build_system_prompt
from agent.fault_injection import CHALLENGE_8_TOOLS, FaultInjectingRegistry
from agent.reliability import (
    CircuitBreaker,
    RetryPolicy,
    error_family,
    fallback_plan,
    is_transient,
)

__all__ = [
    "Budget",
    "CHALLENGE_8_TOOLS",
    "FaultInjectingRegistry",
    "CircuitBreaker",
    "Disambiguation",
    "Entity",
    "QueryAnalysis",
    "analyze_query",
    "disambiguate",
    "ConfigError",
    "LLMPlanner",
    "Plan",
    "PlanStep",
    "ResearchAgent",
    "ResearchResult",
    "RetryPolicy",
    "RuleBasedPlanner",
    "Settings",
    "build_planner_prompt",
    "build_system_prompt",
    "error_family",
    "fallback_plan",
    "get_logger",
    "is_transient",
    "load_settings",
    "log_event",
    "parse_plan",
    "parse_step",
    "setup_logging",
]
