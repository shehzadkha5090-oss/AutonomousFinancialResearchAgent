"""Day 10 tests: Challenge 8 fault injection and degradation.

No network: a fake registry returns live-shaped fixture payloads, so
the fault wrapper, the resilient extra-evidence calls and the whole
Challenge 8 assembly can be checked exactly at 0%, 50% and 100%
simulated failure. Retry policies inject a no-op sleeper.
"""

import unittest

from agent import ResearchAgent, RetryPolicy, load_settings
from agent.fault_injection import CHALLENGE_8_TOOLS, FaultInjectingRegistry
from agent.reliability import error_family, is_transient
from tools import build_default_registry

import run_challenges as rc

FAST = RetryPolicy(sleeper=lambda _seconds: None, jitter_seconds=0.0)


def envelope(tool, data, tier=1, source="fixture source"):
    return {"tool": tool, "source": source,
            "retrieved_at": "2026-12-20T00:00:00+00:00",
            "reliability_tier": tier, "data": data, "error": None,
            "cached": False, "mock": False}


def statements(items_list):
    return [{"period_end": end, "form": "10-K", "filed": "2026-03-01",
             "line_items": items}
            for end, items in items_list]


class FakeRegistry:
    """Live-shaped fixture payloads for every tool Challenge 8 calls."""

    TOOLS = ("vector_db_search", "vector_db_store", "company_profile",
             "financial_data_api", "sec_filing_search",
             "peer_comparison", "news_sentiment", "web_search",
             "earnings_transcript", "fact_checker",
             "calculation_engine", "report_generator")

    def __init__(self):
        self.calls = []

    def __contains__(self, name):
        return name in self.TOOLS

    def __len__(self):
        return len(self.TOOLS)

    def list_tools(self):
        return list(self.TOOLS)

    def describe_tools(self):
        return [{"name": name} for name in self.TOOLS]

    def get_schema(self, name):
        return {"type": "object"} if name in self.TOOLS else None

    def validate(self, name, arguments):
        return []

    def clear_cache(self):
        pass

    def call(self, name, arguments=None, **_kwargs):
        arguments = arguments or {}
        self.calls.append((name, dict(arguments)))
        handler = getattr(self, f"_tool_{name}")
        return handler(arguments)

    # -- fixture handlers ----------------------------------------------
    def _tool_vector_db_search(self, args):
        return envelope("vector_db_search",
                        {"chunks": [], "memory_hits": 0}, tier=3)

    def _tool_vector_db_store(self, args):
        return envelope("vector_db_store",
                        {"document_id": "doc-1", "chunks": 1}, tier=3)

    def _tool_company_profile(self, args):
        return envelope("company_profile", {
            "ticker": "NVDA", "name": "NVIDIA Corporation",
            "industry": "Semiconductors", "sic": "3674",
            "exchanges": ["Nasdaq"], "headquarters": "Santa Clara, CA",
            "price": 180.0, "price_date": "2026-12-19",
            "price_source": "fixture quote",
            "market_cap": 4_400_000_000_000,
            "description": "Fixture business description.",
            "description_source": "fixture 10-K Item 1",
            "gaps": []}, tier=2)

    def _tool_financial_data_api(self, args):
        kind = args.get("statement_type")
        if kind == "income_statement":
            data = statements([
                ("2026-01-25", {"revenue": 215_900_000_000,
                                "gross_profit": 153_000_000_000,
                                "research_and_development": 18_000_000_000,
                                "operating_income": 130_000_000_000,
                                "net_income": 120_000_000_000,
                                "eps_diluted": 4.90}),
                ("2025-01-26", {"revenue": 130_500_000_000,
                                "gross_profit": 97_900_000_000,
                                "operating_income": 81_400_000_000,
                                "net_income": 72_900_000_000,
                                "eps_diluted": 2.94}),
                ("2024-01-28", {"revenue": 79_800_000_000,
                                "gross_profit": 56_100_000_000,
                                "operating_income": 33_000_000_000,
                                "net_income": 29_800_000_000,
                                "eps_diluted": 1.19}),
            ])
        elif kind == "balance_sheet":
            data = statements([("2026-01-25", {
                "cash_and_equivalents": 62_000_000_000,
                "current_assets": 100_000_000_000,
                "total_assets": 160_000_000_000,
                "current_liabilities": 28_000_000_000,
                "total_liabilities": 45_000_000_000,
                "long_term_debt": 8_500_000_000,
                "stockholders_equity": 115_000_000_000})])
        elif kind == "cash_flow":
            data = statements([("2026-01-25", {
                "operating_cash_flow": 102_000_000_000,
                "capital_expenditure": 6_000_000_000,
                "investing_cash_flow": -20_000_000_000,
                "financing_cash_flow": -45_000_000_000,
                "dividends_paid": -1_000_000_000})])
        elif kind == "ratios":
            data = [{"period_end": "2026-01-25",
                     "line_items": {"revenue_growth": 0.654,
                                    "gross_margin": 0.709,
                                    "operating_margin": 0.602,
                                    "net_margin": 0.556,
                                    "current_ratio": 3.57,
                                    "debt_to_equity": 0.39,
                                    "return_on_equity": 1.04,
                                    "return_on_assets": 0.75},
                     "inputs": {"revenue": 215_900_000_000,
                                "gross_profit": 153_000_000_000}}]
        else:  # pragma: no cover - defensive
            data = []
        return envelope("financial_data_api", {
            "ticker": args.get("ticker", "NVDA"),
            "statement_type": kind, "statements": data,
            "source_url": "https://data.sec.gov/fixture",
            "concepts_used": {"revenue": "Revenues"}, "gaps": []})

    def _tool_sec_filing_search(self, args):
        return envelope("sec_filing_search", {
            "ticker": "NVDA", "filing_type": "10-K",
            "filing_date": "2026-03-01", "report_date": "2026-01-25",
            "accession_number": "0001045810-26-000001",
            "source_url": "https://www.sec.gov/fixture",
            "text": "Fixture filing text.",
            "sections": {"risk_factors": {"text": (
                "Our revenue depends on a small number of large "
                "customers and demand can fall quickly if capital "
                "spending slows across the industry.\n\n"
                "Supply constraints for advanced packaging could "
                "limit production and delay deliveries to customers "
                "in coming quarters.\n\n"
                "Export controls and other government regulation "
                "may restrict sales of our products in certain "
                "markets and reduce revenue.\n\n"
                "Competition from large technology companies "
                "developing their own accelerators could reduce "
                "our market share over time.")}}})

    def _tool_peer_comparison(self, args):
        rows = []
        for ticker, growth in (("NVDA", 0.654), ("AMD", 0.30),
                               ("AVGO", 0.40), ("INTC", 0.02),
                               ("QCOM", 0.10)):
            rows.append({"ticker": ticker, "name": ticker,
                         "is_anchor": ticker == "NVDA",
                         "period_end": "2026-01-25",
                         "metrics": {"revenue_growth": growth,
                                     "gross_margin": 0.6,
                                     "operating_margin": 0.4,
                                     "net_margin": 0.35,
                                     "pe_ratio": 35.0,
                                     "market_cap": 1_000_000_000_000,
                                     "debt_to_equity": 0.4,
                                     "roe": 0.8, "eps": 4.9}})
        metrics = ["revenue_growth", "gross_margin",
                   "operating_margin", "net_margin", "pe_ratio",
                   "market_cap", "debt_to_equity", "roe", "eps"]
        return envelope("peer_comparison", {
            "ticker": "NVDA", "peers": rows, "metrics": metrics,
            "metric_labels": {m: m for m in metrics},
            "rankings": {"revenue_growth": [
                {"ticker": r["ticker"],
                 "value": r["metrics"]["revenue_growth"]}
                for r in rows]},
            "note": "Fixture peer note.", "gaps": []}, tier=2)

    def _tool_news_sentiment(self, args):
        return envelope("news_sentiment", {
            "overall_sentiment": "positive", "sentiment_score": 0.42,
            "articles_found": 10, "lookback_days": 30,
            "scoring_method": "fixture lexicon", "articles": []},
            tier=4)

    def _tool_web_search(self, args):
        return envelope("web_search", {
            "provider": "fixture", "results": [
                {"title": "Fixture headline",
                 "url": "https://example.com/nvda",
                 "snippet": "Fixture snippet."}]}, tier=4)

    def _tool_earnings_transcript(self, args):
        return envelope("earnings_transcript",
                        {"ticker": "NVDA", "transcript": None,
                         "gaps": ["no transcript in fixture"]}, tier=3)

    def _tool_fact_checker(self, args):
        return envelope("fact_checker", {
            "claim": args.get("claim"), "verdict": "supported",
            "confidence_score": 0.95}, tier=1)

    def _tool_calculation_engine(self, args):
        inputs = args.get("inputs", {})
        result = inputs["numerator"] / inputs["denominator"]
        return envelope("calculation_engine",
                        {"result": result, "steps": ["fixture"]},
                        tier=1)

    def _tool_report_generator(self, args):
        from tools.report import report_generator
        return envelope("report_generator",
                        report_generator(args), tier=1)


class TestFaultInjectingRegistry(unittest.TestCase):
    def test_only_named_tools_fail_and_only_at_configured_rate(self):
        faulty = FaultInjectingRegistry(
            FakeRegistry(), failure_rate=1.0, seed=8)
        for tool in CHALLENGE_8_TOOLS:
            env = faulty.call(tool, {"ticker": "NVDA"})
            self.assertIsNotNone(env["error"])
            self.assertTrue(env["error"]["details"]["simulated"])
        # Unfaulted tools always pass through, even at rate 1.0.
        env = faulty.call("company_profile", {"ticker": "NVDA"})
        self.assertIsNone(env["error"])
        stats = faulty.stats()
        self.assertEqual(stats["injected_failures"], 2)
        self.assertEqual(stats["faulted_tool_attempts"], 2)
        self.assertEqual(stats["realised_failure_rate"], 1.0)

    def test_zero_rate_never_fails(self):
        faulty = FaultInjectingRegistry(
            FakeRegistry(), failure_rate=0.0, seed=8)
        for _ in range(20):
            env = faulty.call("financial_data_api", {"ticker": "NVDA"})
            self.assertIsNone(env["error"])
        self.assertEqual(faulty.stats()["injected_failures"], 0)

    def test_seeded_pattern_is_reproducible(self):
        def pattern():
            faulty = FaultInjectingRegistry(
                FakeRegistry(), failure_rate=0.5, seed=8)
            return [faulty.call("financial_data_api",
                                {"ticker": "NVDA"})["error"] is not None
                    for _ in range(30)]
        self.assertEqual(pattern(), pattern())
        # A 50% rate over 30 attempts fails some and passes some.
        self.assertTrue(any(pattern()))
        self.assertFalse(all(pattern()))

    def test_injected_failure_is_transient_and_labelled(self):
        faulty = FaultInjectingRegistry(
            FakeRegistry(), failure_rate=1.0, seed=8)
        env = faulty.call("sec_filing_search", {"ticker": "NVDA"})
        self.assertTrue(is_transient(env))
        self.assertEqual(error_family(env),
                         "transient_tool_execution")
        self.assertIn("simulated", env["error"]["message"])
        self.assertIn("not a real outage", env["error"]["message"])
        self.assertIsNone(env["data"])
        self.assertFalse(env["mock"])

    def test_invalid_rate_rejected(self):
        with self.assertRaises(ValueError):
            FaultInjectingRegistry(FakeRegistry(), failure_rate=1.5)

    def test_delegation_keeps_planner_view(self):
        faulty = FaultInjectingRegistry(
            FakeRegistry(), failure_rate=0.5, seed=8)
        self.assertIn("financial_data_api", faulty)
        self.assertEqual(len(faulty.list_tools()), 12)
        self.assertEqual(faulty.validate("web_search", {}), [])


class TestResilientCall(unittest.TestCase):
    def test_retries_until_success(self):
        # Seed chosen so the first attempts fail then one succeeds;
        # whatever the pattern, five attempts at 50% must be tried
        # before any fallback is attempted.
        faulty = FaultInjectingRegistry(
            FakeRegistry(), failure_rate=0.5, seed=8)
        envelopes, recoveries, gaps = [], [], []
        data, recovered = rc.resilient_call(
            faulty, envelopes, "financial_data_api",
            {"ticker": "NVDA", "statement_type": "income_statement",
             "period": "annual", "years": 3},
            recoveries, gaps, set(), policy=FAST)
        self.assertTrue(envelopes)
        if data is not None:
            self.assertIsNone(recovered)
            self.assertEqual(envelopes[-1]["error"], None)
        else:
            self.assertIsNotNone(recovered)

    def test_total_failure_falls_back_and_labels_it(self):
        faulty = FaultInjectingRegistry(
            FakeRegistry(), failure_rate=1.0, seed=8)
        envelopes, recoveries, gaps = [], [], []
        data, recovered = rc.resilient_call(
            faulty, envelopes, "financial_data_api",
            {"ticker": "NVDA", "statement_type": "balance_sheet",
             "period": "annual", "years": 3},
            recoveries, gaps, set(), policy=FAST)
        # Primary payload is never faked from the fallback.
        self.assertIsNone(data)
        # sec_filing_search is also faulted, so recovery comes from
        # a later chain step (web search / memory) or not at all;
        # either way the shortfall is on the record.
        self.assertTrue(gaps)
        if recovered is not None:
            self.assertEqual(len(recoveries), 1)
            self.assertEqual(recoveries[0]["failed_tool"],
                             "financial_data_api")
            self.assertIn("lower-confidence", gaps[0])

    def test_fallback_never_duplicates_seen_call(self):
        faulty = FaultInjectingRegistry(
            FakeRegistry(), failure_rate=1.0, seed=8)
        import json
        seen = {
            "sec_filing_search:" + json.dumps(
                {"ticker": "NVDA", "filing_type": "10-K"},
                sort_keys=True),
            "web_search:" + json.dumps(
                {"query": "NVDA revenue net income latest annual "
                          "results", "num_results": 5},
                sort_keys=True),
            "vector_db_search:" + json.dumps(
                {"query": "NVDA financial statements revenue net "
                          "income", "top_k": 5}, sort_keys=True),
        }
        envelopes, recoveries, gaps = [], [], []
        data, recovered = rc.resilient_call(
            faulty, envelopes, "financial_data_api",
            {"ticker": "NVDA", "statement_type": "cash_flow",
             "period": "annual", "years": 3},
            recoveries, gaps, seen, policy=FAST)
        self.assertIsNone(data)
        self.assertIsNone(recovered)
        self.assertEqual(recoveries, [])
        self.assertTrue(any("disclosed" in g for g in gaps))


class TestChallenge8Assembly(unittest.TestCase):
    def setUp(self):
        self.settings = load_settings(env={}, dotenv_path=None)

    def test_control_run_complete_report(self):
        out = rc._challenge_8_run(
            FakeRegistry(), self.settings, failure_rate=0.0,
            seed=8, retry_policy=FAST)
        markdown = out["markdown"]
        self.assertEqual(out["stats"]["injected_failures"], 0)
        for heading in ("## Executive summary", "## Company overview",
                        "## Financial performance", "## Risks",
                        "## Peer comparison",
                        "## Outlook and conclusion",
                        "## Degradation and error recovery",
                        "## Data gaps"):
            self.assertIn(heading, markdown)
        self.assertIn("$215.90bn", markdown)
        self.assertIn("supported", markdown)  # fact-check verdict

    def test_half_failure_still_produces_report(self):
        out = rc._challenge_8_run(
            FakeRegistry(), self.settings, failure_rate=0.5,
            seed=8, retry_policy=FAST)
        self.assertGreater(out["stats"]["injected_failures"], 0)
        self.assertIn("## Executive summary", out["markdown"])
        self.assertIn("## Degradation and error recovery",
                      out["markdown"])
        self.assertIn("simulated", out["markdown"].lower())

    def test_total_failure_degrades_honestly(self):
        out = rc._challenge_8_run(
            FakeRegistry(), self.settings, failure_rate=1.0,
            seed=8, retry_policy=FAST)
        markdown = out["markdown"]
        # Report still assembled; missing evidence disclosed,
        # never estimated. No fixture revenue figure may appear
        # as if retrieved (peer/fact-check paths may still cite
        # other tools, so check the income-statement claim).
        self.assertIn("## Executive summary", markdown)
        self.assertIn("## Data gaps", markdown)
        self.assertNotIn("$215.90bn", markdown)
        self.assertGreater(out["stats"]["injected_failures"], 0)

    def test_challenge_8_scores_fault_and_control(self):
        markdown = rc.challenge_8(FakeRegistry(), self.settings,
                                  retry_policy=FAST)
        self.assertIn("## Resilience comparison", markdown)
        self.assertIn("No-fault control", markdown)
        self.assertIn("## Evaluation scorecard", markdown)
        self.assertIn("AB-2", markdown)
        self.assertIn(
            "Challenge 8 (NVIDIA, 50% failure)", rc._EVALUATIONS)


class TestReliabilityBudgetFixes(unittest.TestCase):
    """Two Day 10 findings from building the trace gallery."""

    def test_fallback_reachable_after_transient_retries(self):
        # Step budget counts logical calls, so five retry attempts
        # no longer starve the fallback chain (spec Sections 3+10
        # only compose this way).
        settings = load_settings(env={}, dotenv_path=None)
        faulty = FaultInjectingRegistry(
            build_default_registry(), failure_rate=1.0,
            faulted_tools=("financial_data_api",), seed=8)
        agent = ResearchAgent(faulty, settings=settings,
                              retry_policy=FAST)
        result = agent.run(
            "Create a comprehensive profile of Microsoft Corporation")
        self.assertEqual(len(result.recoveries), 1)
        self.assertEqual(result.recoveries[0]["failed_tool"],
                         "financial_data_api")
        self.assertEqual(result.status, "completed_with_gaps")

    def test_open_breaker_stops_retries(self):
        # Once the breaker opens mid-step, retries stop and the
        # task budget survives for later steps incl. the report.
        settings = load_settings(env={}, dotenv_path=None)
        evidence = tuple(
            tool for tool in build_default_registry().list_tools()
            if tool not in ("report_generator", "calculation_engine"))
        faulty = FaultInjectingRegistry(
            build_default_registry(), failure_rate=1.0,
            faulted_tools=evidence, seed=8)
        agent = ResearchAgent(faulty, settings=settings,
                              retry_policy=FAST)
        result = agent.run(
            "Create a comprehensive profile of Microsoft Corporation")
        kinds = [event.kind for event in result.trace]
        self.assertIn("circuit", kinds)
        report_step = result.plan.steps[-1]
        self.assertEqual(report_step.tool, "report_generator")
        self.assertEqual(report_step.status, "done")
        self.assertLessEqual(result.tool_calls_used, 25)
        self.assertTrue(result.gaps)


class TestAgentUnderFaultInjection(unittest.TestCase):
    def test_agent_completes_with_gaps_at_total_failure(self):
        settings = load_settings(env={}, dotenv_path=None)
        faulty = FaultInjectingRegistry(
            build_default_registry(), failure_rate=1.0, seed=8)
        agent = ResearchAgent(faulty, settings=settings,
                              retry_policy=FAST)
        result = agent.run(
            "Create a comprehensive profile of NVIDIA Corporation")
        # Graceful degradation: run finishes, gaps disclosed,
        # report step still assembles whatever arrived.
        self.assertIn(result.status,
                      ("completed_with_gaps", "budget_exhausted"))
        self.assertTrue(result.gaps)
        kinds = [event.kind for event in result.trace]
        self.assertIn("retry", kinds)


if __name__ == "__main__":
    unittest.main()
