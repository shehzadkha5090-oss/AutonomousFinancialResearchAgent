"""Day 9 tests: disambiguation + evaluation framework (spec 4, 11).

No network: analyser/disambiguation are deterministic, metrics are
computed over hand-built run artefacts and a mock agent run.
"""

import unittest

from agent import ResearchAgent, analyze_query, disambiguate, load_settings
from evaluation import benchmark_coverage, evaluate_run, render_dashboard
from tools import build_default_registry


def mock_settings():
    return load_settings(env={}, dotenv_path=None)


class TestQueryAnalyzer(unittest.TestCase):
    def test_precise_query_is_not_ambiguous(self):
        analysis = analyze_query(
            "Create a comprehensive profile of Microsoft Corporation")
        self.assertEqual(analysis.query_type, "company_profile")
        self.assertEqual(analysis.tickers, ["MSFT"])
        self.assertFalse(analysis.is_ambiguous)
        self.assertEqual(analysis.temporal_sensitivity, "low")

    def test_banks_query_is_highly_ambiguous_with_reasons(self):
        analysis = analyze_query("What's happening with the banks?")
        self.assertEqual(analysis.query_type, "sector")
        self.assertEqual(analysis.tickers, [])
        self.assertTrue(analysis.is_ambiguous)
        self.assertGreaterEqual(analysis.ambiguity_score, 0.8)
        self.assertTrue(analysis.ambiguity_reasons)
        self.assertIn("time period", analysis.missing_parameters)
        self.assertEqual(analysis.temporal_sensitivity, "high")

    def test_google_share_class_ambiguity_noted(self):
        analysis = analyze_query("Compare Amazon, Microsoft and Google")
        self.assertEqual(analysis.tickers, ["AMZN", "MSFT", "GOOGL"])
        google = [e for e in analysis.entities if e.ticker == "GOOGL"][0]
        self.assertIn("GOOG", google.note)

    def test_segment_resolves_to_parent_and_is_labelled(self):
        analysis = analyze_query("Compare AWS and Azure growth")
        self.assertEqual(analysis.tickers, ["AMZN", "MSFT"])
        self.assertTrue(all("segment" in e.note
                            for e in analysis.entities))

    def test_unknown_company_is_not_guessed(self):
        analysis = analyze_query("Profile Zorblax Industries please")
        self.assertEqual(analysis.tickers, [])


class TestDisambiguation(unittest.TestCase):
    def test_banks_focused_scope_with_stated_assumptions(self):
        result = disambiguate(analyze_query(
            "What's happening with the banks?"))
        self.assertTrue(result.needed)
        self.assertEqual(result.assumed_tickers,
                         ["JPM", "BAC", "WFC", "C"])
        self.assertTrue(all(e.assumed
                            for e in result.assumed_entities))
        self.assertTrue(any("not named in the query" in a
                            for a in result.assumptions))
        self.assertTrue(result.clarifying_questions)
        self.assertTrue(result.alternatives_considered)
        markdown = result.render_markdown()
        self.assertIn("Clarifying questions", markdown)
        self.assertIn("JPM", markdown)

    def test_precise_query_needs_no_disambiguation(self):
        result = disambiguate(analyze_query("Profile Microsoft"))
        self.assertFalse(result.needed)
        self.assertEqual(result.assumed_tickers, [])

    def test_unresolvable_query_invents_no_segment(self):
        result = disambiguate(analyze_query(
            "What is going on with things lately?"))
        self.assertTrue(result.needed)
        self.assertEqual(result.assumed_tickers, [])
        self.assertTrue(any("none is invented" in a
                            or "could not be focused" in a
                            for a in result.assumptions
                            + [result.interpretation]))

    def test_planner_flags_assumed_scope(self):
        from agent import RuleBasedPlanner
        plan = RuleBasedPlanner(build_default_registry()).plan(
            "What's happening with the banks?")
        self.assertEqual(plan.assumed_tickers, ["JPM", "BAC", "WFC", "C"])
        self.assertEqual(plan.analysis["query_type"], "sector")
        self.assertTrue(plan.disambiguation["needed"])
        descriptions = " ".join(s.description for s in plan.steps)
        self.assertIn("assumed scope", descriptions)
        self.assertEqual(plan.steps[0].tool, "vector_db_search")
        self.assertEqual(plan.steps[-1].tool, "report_generator")


def _envelope(tool, data, tier=1, error=None, mock=False):
    return {"tool": tool, "source": f"{tool} source",
            "reliability_tier": tier, "data": data, "error": error,
            "mock": mock, "cached": False,
            "retrieved_at": "2026-12-19T00:00:00Z"}


def _fake_result():
    return {
        "query": "Profile Microsoft",
        "plan": {
            "query_type": "company_profile", "tickers": ["MSFT"],
            "assumed_tickers": [], "assumptions": [],
            "steps": [
                {"number": 1, "tool": "vector_db_search",
                 "description": "memory", "expected_output": "hits",
                 "status": "done"},
                {"number": 2, "tool": "financial_data_api",
                 "description": "financials",
                 "expected_output": "statements", "status": "done"},
                {"number": 3, "tool": "report_generator",
                 "description": "report", "expected_output": "md",
                 "status": "done"},
            ],
        },
        "observations": [
            _envelope("vector_db_search",
                      {"memory_hits": 3, "chunks": []}, tier=2),
            _envelope("financial_data_api", {
                "ticker": "MSFT", "statements": [
                    {"period_end": "2026-06-30",
                     "line_items": {"revenue": 331.84e9}},
                    {"period_end": "2025-06-30",
                     "line_items": {"revenue": 281.72e9}},
                    {"period_end": "2024-06-30",
                     "line_items": {"revenue": 245.12e9}},
                ]}),
            _envelope("fact_checker",
                      {"claim": "x", "verdict": "supported",
                       "confidence_score": 0.9}),
            _envelope("report_generator",
                      {"completeness": 1.0, "covered_sections": [],
                       "missing_sections": []}, tier=2),
        ],
        "synthesis": {
            "findings": [{"theme": "Growth", "sources": ["a", "b"]}],
            "resolutions": [{"status": "resolved"}],
            "calculations": [{"description": "growth"}] * 3,
            "cross_source_points": 2,
        },
        "recoveries": [],
        "gaps": [],
        "latency_seconds": 42.0,
    }


_REPORT = """# Company Profile

## Executive summary

MSFT revenue was $331.84bn for the year ended 2026-06-30.

## Company overview

Microsoft (MSFT) overview.

## Financial performance

Revenue $331.84bn in 2026-06-30, $281.72bn in 2025-06-30 and
$245.12bn in 2024-06-30.

## Risks

Financial operational regulatory competitive risks.

## Outlook and conclusion

Outlook: what would change the picture is a scenario to watch.

## Data gaps

- Consensus unavailable.

## Sources

1. financial_data_api - SEC EDGAR XBRL (tier 1)
2. fact_checker - EDGAR check (tier 1)

Research exercise only - not investment advice.
"""


class TestEvaluationMetrics(unittest.TestCase):
    def setUp(self):
        self.report = evaluate_run(_fake_result(), label="fake",
                                   report_markdown=_REPORT)

    def test_all_22_metrics_present_in_order(self):
        ids = [m.metric_id for m in self.report.metrics]
        self.assertEqual(len(ids), 22)
        self.assertEqual(ids[0], "FA-1")
        self.assertEqual(ids[-1], "AB-5")
        self.assertEqual(
            [i.split("-")[0] for i in ids],
            ["FA"] * 5 + ["CO"] * 4 + ["AD"] * 4 + ["CS"] * 4
            + ["AB"] * 5)

    def test_ab4_uses_corrected_division_formula(self):
        # 3 memory hits / 2 external calls (financials + fact-check;
        # memory and report are local) = 1.5, not 3 * 2 = 6.
        self.assertAlmostEqual(self.report.get("AB-4").value, 1.5)
        self.assertIn("memory_hits / total_external_api_calls",
                      self.report.get("AB-4").method)

    def test_unexercised_recovery_is_not_scored_as_pass(self):
        metric = self.report.get("AB-2")
        self.assertIsNone(metric.value)
        self.assertIsNone(metric.passed)
        self.assertIn("not exercised", metric.evidence)

    def test_fact_check_and_temporal_metrics(self):
        self.assertEqual(self.report.get("FA-1").value, 1.0)
        self.assertEqual(self.report.get("FA-3").value, 1.0)
        self.assertEqual(self.report.get("CO-3").value, 3.0)

    def test_category_and_overall_scores(self):
        scores = self.report.category_scores()
        self.assertEqual(set(scores), {"FA", "CO", "AD", "CS", "AB"})
        self.assertIsNotNone(self.report.overall)
        self.assertGreater(self.report.scored_count, 15)

    def test_dashboard_shows_na_and_methods(self):
        dashboard = render_dashboard([self.report])
        self.assertIn("FA-1", dashboard)
        self.assertIn("n/a", dashboard)  # AB-2 unscored, shown
        self.assertIn("corrected formula", dashboard)

    def test_benchmark_coverage(self):
        reference = ("# Ref\n\n- Microsoft revenue growth strong\n"
                     "- Tesla valuation bubble debate\n")
        result = benchmark_coverage(_REPORT, reference)
        self.assertEqual(result["key_points"], 2)
        self.assertIsNotNone(result["coverage"])

    def test_mock_run_evaluates_without_crashing(self):
        agent = ResearchAgent(build_default_registry(),
                              settings=mock_settings())
        result = agent.run("What's happening with the banks?")
        self.assertIsNotNone(result.latency_seconds)
        evaluation = evaluate_run(result, label="mock banks")
        self.assertEqual(len(evaluation.metrics), 22)
        # Mock evidence never counts as a citation or useful call.
        self.assertEqual(evaluation.get("AB-1").value, 0.0)


class TestSynthesisMultiTicker(unittest.TestCase):
    def test_statements_filtered_to_anchor_ticker(self):
        from synthesis import SynthesisEngine
        envelopes = [
            _envelope("financial_data_api", {
                "ticker": "JPM", "statement_type": "income_statement",
                "statements": [
                    {"period_end": "2025-12-31",
                     "line_items": {"revenue": 180e9,
                                    "net_income": 50e9}},
                    {"period_end": "2024-12-31",
                     "line_items": {"revenue": 160e9,
                                    "net_income": 45e9}},
                ]}),
            _envelope("financial_data_api", {
                "ticker": "BAC", "statement_type": "income_statement",
                "statements": [
                    {"period_end": "2025-12-31",
                     "line_items": {"revenue": 100e9,
                                    "net_income": 30e9}},
                    {"period_end": "2024-12-31",
                     "line_items": {"revenue": 95e9,
                                    "net_income": 28e9}},
                ]}),
        ]
        synthesis = SynthesisEngine().synthesise(envelopes,
                                                ticker="BAC")
        text = synthesis.render_markdown()
        self.assertIn("100", text)
        self.assertNotIn("$180", text)


if __name__ == "__main__":
    unittest.main()
