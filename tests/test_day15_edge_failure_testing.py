"""Day 15 testing regressions (edge cases + failure injection, 24 Dec).

Live Day 15 cases exposed two defects, pinned offline here:

1. A seven-ticker comparison spent all 25 budget calls on evidence
   and the final report step was skipped for budget - a run with
   full evidence produced no report at all. The budget now reserves
   one call per remaining report step.
2. A tool call that failed once and succeeded on retry left an
   errored observation with no recovery on record, so the failure
   looked undisclosed. Retry recoveries are now recorded with the
   same shape as fallback recoveries.

Plus the edge behaviours verified live: empty/whitespace queries are
rejected cleanly, unknown companies are never guessed into tickers,
and duplicate tickers are de-duplicated.
"""

import unittest

from agent import ResearchAgent, RetryPolicy, load_settings
from agent.core import Budget
from agent.disambiguation import analyze_and_disambiguate
from tools import build_default_registry

FAST = RetryPolicy(sleeper=lambda _seconds: None, jitter_seconds=0.0)


class FailFirstRegistry:
    """Wrap a registry; fail the first call to one named tool."""

    def __init__(self, registry, tool):
        self._registry = registry
        self._tool = tool
        self._failed = False

    def __contains__(self, name):
        return name in self._registry

    def __len__(self):
        return len(self._registry)

    def list_tools(self):
        return self._registry.list_tools()

    def describe_tools(self):
        return self._registry.describe_tools()

    def get_schema(self, name):
        return self._registry.get_schema(name)

    def validate(self, name, arguments):
        return self._registry.validate(name, arguments)

    def clear_cache(self):
        clear = getattr(self._registry, "clear_cache", None)
        if clear is not None:
            clear()

    def call(self, name, arguments=None, **kwargs):
        if name == self._tool and not self._failed:
            self._failed = True
            return {
                "tool": name, "source": "simulated failure (Day 15 test)",
                "reliability_tier": 5, "data": None, "cached": False,
                "mock": False,
                "retrieved_at": "2026-12-24T00:00:00+00:00",
                "error": {"code": "tool_error",
                          "message": "simulated HTTP 503 service "
                                     "unavailable - not a real outage",
                          "details": {"simulated": True}},
            }
        return self._registry.call(name, arguments, **kwargs)


class TestDay15EdgeCases(unittest.TestCase):
    def test_empty_and_whitespace_queries_rejected_cleanly(self):
        agent = ResearchAgent(build_default_registry(),
                              settings=load_settings(env={},
                                                     dotenv_path=None),
                              retry_policy=FAST)
        for query in ("", "   "):
            with self.subTest(query=repr(query)):
                with self.assertRaises(ValueError):
                    agent.run(query)

    def test_unknown_company_never_guessed_into_ticker(self):
        analysis, disambiguation = analyze_and_disambiguate(
            "Analyse Flibberty Gibbet revenue growth and risks")
        self.assertEqual(analysis.tickers, [])
        self.assertTrue(disambiguation.needed)
        self.assertEqual(disambiguation.assumed_tickers, [])

    def test_duplicate_ticker_deduplicated(self):
        analysis, _ = analyze_and_disambiguate(
            "Analyse Apple (AAPL) and Apple (AAPL) revenue growth")
        self.assertEqual(analysis.tickers, ["AAPL"])

    def test_unicode_and_urdu_queries_stay_unresolved(self):
        for query in ("Analyse téchnology cömpanies — revenue € "
                      "growth 📈",
                      "اپپل کمپنی کا تجزیہ کریں"):
            with self.subTest(query=query):
                analysis, disambiguation = analyze_and_disambiguate(query)
                self.assertEqual(analysis.tickers, [])
                self.assertTrue(disambiguation.needed)
                self.assertEqual(disambiguation.assumed_tickers, [])


class TestDay15FailureInjectionFixes(unittest.TestCase):
    def test_budget_reserves_calls_for_report_step(self):
        budget = Budget(max_total=3, max_per_step=5)
        budget.reserved = 1
        budget.spend(1)
        budget.spend(2)
        allowed, reason = budget.can_spend(3)
        self.assertFalse(allowed)
        self.assertIn("reserved for the final report", reason)
        # The report step itself may spend the reserved call.
        allowed, _ = budget.can_spend(4, exempt=True)
        self.assertTrue(allowed)
        budget.spend(4, exempt=True)
        self.assertEqual(budget.used_total, 3)

    def test_report_survives_tight_budget(self):
        # A budget far below the plan length: evidence steps are
        # skipped as disclosed gaps, but the report is delivered.
        settings = load_settings(
            env={"ARA1_MAX_TOOL_CALLS": "4"}, dotenv_path=None)
        agent = ResearchAgent(build_default_registry(),
                              settings=settings, retry_policy=FAST)
        result = agent.run(
            "Compare AAPL, MSFT, GOOGL, AMZN, META, NVDA and TSLA "
            "on revenue growth and margins")
        self.assertTrue(result.report_markdown)
        self.assertGreater(len(result.report_markdown), 500)
        self.assertEqual(result.status, "completed_with_gaps")
        self.assertTrue(any("reserved for the final report" in gap
                            for gap in result.gaps))

    def test_retry_recovery_is_recorded(self):
        registry = FailFirstRegistry(build_default_registry(),
                                     "financial_data_api")
        agent = ResearchAgent(
            registry,
            settings=load_settings(env={}, dotenv_path=None),
            retry_policy=FAST)
        result = agent.run(
            "Analyse Apple (AAPL) revenue growth, profitability "
            "and key risks")
        retry_recoveries = [r for r in result.recoveries
                            if r["fallback_tool"].endswith("(retry)")]
        self.assertEqual(len(retry_recoveries), 1)
        recovery = retry_recoveries[0]
        self.assertEqual(recovery["failed_tool"], "financial_data_api")
        self.assertIsNotNone(recovery["original_error"])
        self.assertEqual(recovery["original_error"]["code"],
                         "tool_error")


if __name__ == "__main__":
    unittest.main()
