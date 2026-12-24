"""Day 13 testing regressions (pharma/healthcare + energy, 23 Dec).

The live Exxon Mobil vs Chevron comparison exposed a disclosure
hole, pinned offline here. XOM now resolves to a successor
registrant (ExxonMobil Holdings Corp, CIK 2115436) that has filed
only 10-Qs, so its annual income-statement payload succeeds with
zero statement rows. Two defects hid that:

1. Synthesis counted the empty payload itself as "statements
   present", so no synthesis gap was raised - and synthesis gaps
   were never rendered into the report markdown anyway.
2. The executor recorded no result gap for an empty financial
   payload, so the comparison could read as two-sided while one
   side had no quantitative evidence at all.

The fix is disclosure, not borrowing the predecessor registrant's
annual figures: empty payload -> named gap in result, report and
synthesis, run status completed_with_gaps.
"""

import unittest

from agent import ResearchAgent, load_settings
from agent.core import Plan, PlanStep, ResearchResult
from synthesis.engine import SynthesisEngine
from tools import build_default_registry


def envelope(tool, data, tier=1, source="fixture source"):
    return {"tool": tool, "source": source,
            "retrieved_at": "2026-12-23T00:00:00+00:00",
            "reliability_tier": tier, "data": data, "error": None,
            "cached": False, "mock": False}


EMPTY_XOM = envelope("financial_data_api", {
    "ticker": "XOM", "company_name": "ExxonMobil Holdings Corporation",
    "cik": 2115436, "statement_type": "income_statement",
    "period": "annual", "statements": [], "concepts_used": {},
    "gaps": ["revenue: no Revenues reported in annual filings"],
}, source="SEC EDGAR XBRL (fixture)")

CVX = envelope("financial_data_api", {
    "ticker": "CVX", "statement_type": "income_statement",
    "period": "annual",
    "statements": [
        {"period_end": "2025-12-31", "filed": "2026-02-24",
         "line_items": {"revenue": 184_432_000_000,
                        "net_income": 12_299_000_000}},
        {"period_end": "2024-12-31", "filed": "2025-02-25",
         "line_items": {"revenue": 193_414_000_000,
                        "net_income": 17_661_000_000}},
    ]}, source="SEC EDGAR XBRL (fixture)")


class TestEmptyPayloadSynthesisGap(unittest.TestCase):
    def test_empty_payload_is_a_synthesis_gap(self):
        synthesis = SynthesisEngine().synthesise(
            [EMPTY_XOM], ticker="XOM")
        self.assertTrue(any(
            "no live financial statement rows for XOM" in gap
            for gap in synthesis.gaps), synthesis.gaps)

    def test_synthesis_gaps_are_rendered(self):
        synthesis = SynthesisEngine().synthesise(
            [EMPTY_XOM, CVX], ticker="XOM")
        markdown = synthesis.render_markdown()
        self.assertIn("Synthesis gaps", markdown)
        self.assertIn("no live financial statement rows for XOM",
                      markdown)

    def test_populated_payload_raises_no_empty_gap(self):
        synthesis = SynthesisEngine().synthesise([CVX], ticker="CVX")
        self.assertFalse(any(
            "no live financial statement rows" in gap
            for gap in synthesis.gaps), synthesis.gaps)


class _StubRegistry:
    """Returns the empty XOM payload for the one planned call."""

    def __contains__(self, tool):
        return True

    def call(self, tool, arguments):
        return dict(EMPTY_XOM)


class TestEmptyPayloadResultGap(unittest.TestCase):
    def test_executor_records_named_gap(self):
        agent = ResearchAgent(
            build_default_registry(),
            settings=load_settings(env={"ARA1_MODE": "mock"},
                                   dotenv_path=None))
        agent._registry = _StubRegistry()
        step = PlanStep(
            number=1, tool="financial_data_api",
            description="Fetch XOM annual income statement",
            arguments={"ticker": "XOM",
                       "statement_type": "income_statement",
                       "period": "annual", "years": 3})
        plan = Plan(query="Analyse Exxon Mobil (XOM)",
                    query_type="risk_assessment", tickers=["XOM"],
                    steps=[step])
        result = ResearchResult(query=plan.query, plan=plan,
                                status="completed")
        from agent.core import Budget
        agent._execute_step(step, result, Budget(max_total=10,
                                                 max_per_step=3),
                            set(), set())
        self.assertEqual(step.status, "done")
        self.assertTrue(any(
            "no annual income_statement rows for XOM" in gap
            and "2115436" in gap for gap in result.gaps),
            result.gaps)


if __name__ == "__main__":
    unittest.main()
