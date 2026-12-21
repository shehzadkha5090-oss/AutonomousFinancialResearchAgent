"""Day 8 tests: synthesis, conflict resolution, reliability.

No network: envelopes are hand-built fixtures with known values, so
every finding, resolution and calculation can be checked exactly.
Retry/circuit tests inject fake sleepers and clocks.
"""

import json
import random
import unittest

from agent import CircuitBreaker, ResearchAgent, RetryPolicy, load_settings
from agent.reliability import error_family, fallback_plan, is_transient
from synthesis import Claim, SynthesisEngine, resolve_claims
from tools import build_default_registry
from tools.tool_registry import ToolDefinition


def envelope(tool, data, tier=1, mock=False, error=None,
             source="fixture source"):
    return {"tool": tool, "source": source,
            "retrieved_at": "2026-12-18T00:00:00+00:00",
            "reliability_tier": tier, "data": data, "error": error,
            "cached": False, "mock": mock}


def income_envelope():
    return envelope("financial_data_api", {
        "ticker": "PLTR", "statement_type": "income_statement",
        "statements": [
            {"period_end": "2025-12-31", "filed": "2026-02-01",
             "line_items": {"revenue": 4_400_000_000,
                            "gross_profit": 3_500_000_000,
                            "operating_income": 400_000_000,
                            "net_income": 1_100_000_000}},
            {"period_end": "2024-12-31", "filed": "2025-02-01",
             "line_items": {"revenue": 2_900_000_000,
                            "gross_profit": 2_300_000_000,
                            "operating_income": 310_000_000,
                            "net_income": 460_000_000}},
            {"period_end": "2023-12-31", "filed": "2024-02-01",
             "line_items": {"revenue": 2_200_000_000,
                            "operating_income": 120_000_000,
                            "net_income": 220_000_000}},
        ]}, source="SEC EDGAR XBRL (fixture)")


def sentiment_envelope(tone="negative", score=-0.4):
    return envelope("news_sentiment", {
        "overall_sentiment": tone, "sentiment_score": score,
        "articles_found": 12, "lookback_days": 30,
        "articles": []}, tier=4, source="Bing News (fixture)")


class TestConflictResolver(unittest.TestCase):
    def test_agreement_within_tolerance(self):
        res = resolve_claims([
            Claim("revenue", "PLTR", 4.40e9, "2025-12-31", 1, "EDGAR"),
            Claim("revenue", "PLTR", 4.43e9, "2025-12-31", 2, "profile"),
        ])
        self.assertEqual(res.status, "agreed")
        self.assertEqual(res.value, 4.40e9)  # Tier 1 value used
        self.assertGreater(res.confidence, 0.9)

    def test_temporal_difference_is_not_a_conflict(self):
        res = resolve_claims([
            Claim("revenue", "PLTR", 4.40e9, "2025-12-31", 1, "EDGAR"),
            Claim("revenue", "PLTR", 2.90e9, "2024-12-31", 4, "news"),
        ])
        self.assertEqual(res.status, "temporal_difference")
        self.assertEqual(res.value, 4.40e9)
        self.assertIn("temporal", res.explanation)

    def test_restatement_later_filing_wins(self):
        res = resolve_claims([
            Claim("net_income", "PLTR", 1.00e9, "2025-12-31", 1,
                  "10-K", filed_at="2026-02-01"),
            Claim("net_income", "PLTR", 0.80e9, "2025-12-31", 1,
                  "10-K/A", filed_at="2026-05-01"),
        ])
        self.assertEqual(res.status, "restatement")
        self.assertEqual(res.value, 0.80e9)

    def test_tier_decides_over_news(self):
        res = resolve_claims([
            Claim("revenue", "PLTR", 3.00e9, "2025-12-31", 4, "news"),
            Claim("revenue", "PLTR", 4.40e9, "2025-12-31", 1, "EDGAR"),
        ])
        self.assertEqual(res.status, "tier_decided")
        self.assertEqual(res.value, 4.40e9)
        self.assertIn("documented", res.explanation)

    def test_triangulation_two_of_three(self):
        res = resolve_claims([
            Claim("revenue", "PLTR", 4.40e9, "2025-12-31", 2, "api-a"),
            Claim("revenue", "PLTR", 4.42e9, "2025-12-31", 2, "api-b"),
            Claim("revenue", "PLTR", 3.00e9, "2025-12-31", 4, "news"),
        ])
        self.assertEqual(res.status, "triangulated")
        self.assertEqual(res.value, 4.40e9)

    def test_tier1_dissent_blocks_triangulation(self):
        # Two Tier 4 sources cannot outvote a filing.
        res = resolve_claims([
            Claim("revenue", "PLTR", 3.00e9, "2025-12-31", 4, "news-a"),
            Claim("revenue", "PLTR", 3.02e9, "2025-12-31", 4, "news-b"),
            Claim("revenue", "PLTR", 4.40e9, "2025-12-31", 1, "EDGAR"),
        ])
        self.assertNotEqual(res.value, 3.00e9)

    def test_three_way_disagreement_presents_range(self):
        res = resolve_claims([
            Claim("revenue", "PLTR", 3.00e9, "2025-12-31", 2, "a"),
            Claim("revenue", "PLTR", 4.00e9, "2025-12-31", 2, "b"),
            Claim("revenue", "PLTR", 5.00e9, "2025-12-31", 2, "c"),
        ])
        self.assertEqual(res.status, "unresolved_range")
        self.assertIsNone(res.value)
        self.assertEqual(res.value_range, (3.00e9, 5.00e9))

    def test_mock_claims_never_decide(self):
        res = resolve_claims([
            Claim("revenue", "PLTR", 9.99e9, "2025-12-31", 1,
                  "stub", mock=True)])
        self.assertEqual(res.status, "no_claims")
        self.assertEqual(res.confidence, 0.0)

    def test_single_source_confidence_by_tier(self):
        res = resolve_claims([
            Claim("revenue", "PLTR", 4.4e9, "2025-12-31", 1, "EDGAR")])
        self.assertEqual(res.status, "single_source")
        self.assertEqual(res.confidence, 0.9)


class TestSynthesisEngine(unittest.TestCase):
    def test_growth_and_cagr_calculated_with_inputs(self):
        result = SynthesisEngine().synthesise([income_envelope()],
                                              ticker="PLTR")
        texts = " ".join(f.text for f in result.findings)
        self.assertIn("51.7%", texts)  # 4.4/2.9 - 1
        self.assertIn("compounded", texts)
        self.assertGreaterEqual(len(result.calculations), 3)
        for calc in result.calculations:
            self.assertTrue(calc["inputs"])  # inputs always shown

    def test_sentiment_fact_divergence_is_a_finding(self):
        # The Challenge 5 pattern: negative tone, growing profitable
        # filed record.
        result = SynthesisEngine().synthesise(
            [income_envelope(), sentiment_envelope()], ticker="PLTR")
        self.assertEqual(result.alignment, "divergent")
        alignment = [f for f in result.findings
                     if f.kind == "alignment"][0]
        self.assertIn("DIVERGENCE", alignment.text)
        self.assertEqual(len(alignment.sources), 2)  # cross-source

    def test_aligned_tone_and_facts(self):
        result = SynthesisEngine().synthesise(
            [income_envelope(),
             sentiment_envelope("positive", 0.5)], ticker="PLTR")
        self.assertEqual(result.alignment, "aligned")

    def test_mock_evidence_excluded_and_named(self):
        mock = envelope("financial_data_api",
                        income_envelope()["data"], mock=True)
        result = SynthesisEngine().synthesise([mock], ticker="PLTR")
        self.assertEqual(result.findings, [])
        self.assertIn("financial_data_api", result.excluded_mock_tools)
        self.assertIn("excluded from synthesis",
                      result.render_markdown())

    def test_profile_vs_statement_claim_resolved(self):
        profile = envelope("company_profile", {
            "ticker": "PLTR", "name": "Palantir Technologies",
            "metrics": {"revenue": 4.41e9},
            "metrics_period_end": "2025-12-31"},
            tier=2, source="profile (fixture)")
        result = SynthesisEngine().synthesise(
            [income_envelope(), profile], ticker="PLTR")
        revenue = [r for r in result.resolutions
                   if r.metric == "revenue"]
        self.assertTrue(revenue)
        self.assertEqual(revenue[0].status, "agreed")

    def test_no_evidence_is_a_gap_not_a_finding(self):
        result = SynthesisEngine().synthesise([], ticker="PLTR")
        self.assertEqual(result.findings, [])
        self.assertTrue(result.gaps)
        json.dumps(result.to_dict())


class TestReliabilityUnits(unittest.TestCase):
    def test_transient_classification(self):
        def err(code, message):
            return envelope("web_search", None,
                            error={"code": code, "message": message,
                                   "details": None})
        self.assertTrue(is_transient(err(
            "tool_error", "HttpError: GET x returned HTTP 503")))
        self.assertTrue(is_transient(err(
            "tool_error", "TimeoutError: timed out")))
        self.assertFalse(is_transient(err("tool_error", "KeyError: 'x'")))
        self.assertFalse(is_transient(err("validation_error", "bad")))
        self.assertFalse(is_transient(err("rate_limited", "slow down")))
        self.assertEqual(error_family(err("validation_error", "bad")),
                         "input_validation")

    def test_backoff_doubles_with_bounded_jitter(self):
        policy = RetryPolicy(base_delay_seconds=1.0,
                             jitter_seconds=0.5,
                             sleeper=lambda s: None,
                             _rng=random.Random(7))
        delays = [policy.delay_before_retry(n) for n in (1, 2, 3, 4)]
        for delay, base in zip(delays, (1, 2, 4, 8)):
            self.assertGreaterEqual(delay, base)
            self.assertLessEqual(delay, base + 0.5)

    def test_circuit_breaker_opens_and_half_opens(self):
        now = [1000.0]
        breaker = CircuitBreaker(failure_threshold=2,
                                 cooldown_seconds=60,
                                 clock=lambda: now[0])
        self.assertTrue(breaker.allow("web_search"))
        breaker.record_failure("web_search")
        self.assertTrue(breaker.allow("web_search"))
        breaker.record_failure("web_search")
        self.assertEqual(breaker.state("web_search"), "open")
        self.assertFalse(breaker.allow("web_search"))
        now[0] += 61
        self.assertEqual(breaker.state("web_search"), "half_open")
        self.assertTrue(breaker.allow("web_search"))   # one trial
        self.assertFalse(breaker.allow("web_search"))  # not two
        breaker.record_success("web_search")
        self.assertEqual(breaker.state("web_search"), "closed")

    def test_fallback_chains_descend_and_end_at_memory(self):
        chain = fallback_plan("financial_data_api", {"ticker": "PLTR"})
        self.assertEqual([s.tool for s in chain],
                         ["sec_filing_search", "web_search",
                          "vector_db_search"])
        for step in chain:
            self.assertTrue(step.confidence_note)
        self.assertEqual(fallback_plan("calculation_engine",
                                       {"calculation_type": "ratio"}), [])
        self.assertEqual(fallback_plan("report_generator",
                                       {"template": "x"}), [])


def mock_settings(**env):
    return load_settings(env=env, dotenv_path=None)


def break_tool(registry, name, handler):
    registry.unregister(name)
    registry.register(ToolDefinition(
        name=name, description="broken fixture",
        parameters={"type": "object",
                    "properties": {"ticker": {"type": "string"},
                                   "query": {"type": "string"},
                                   "num_results": {"type": "integer"},
                                   "top_k": {"type": "integer"}},
                    "additionalProperties": True},
        handler=handler, source="broken fixture", reliability_tier=2))


class TestExecutorReliability(unittest.TestCase):
    def test_transient_failure_retried_then_succeeds(self):
        registry = build_default_registry()
        calls = {"n": 0}

        def flaky(args):
            calls["n"] += 1
            if calls["n"] < 3:
                raise RuntimeError("GET x returned HTTP 503")
            return {"ticker": args.get("ticker"), "mock": True}

        break_tool(registry, "company_profile", flaky)
        sleeps = []
        agent = ResearchAgent(
            registry, settings=mock_settings(),
            retry_policy=RetryPolicy(sleeper=sleeps.append,
                                     jitter_seconds=0.0))
        result = agent.run("Create a comprehensive profile of Microsoft")
        self.assertEqual(calls["n"], 3)
        self.assertEqual(sleeps, [1.0, 2.0])  # backoff schedule
        profile_step = [s for s in result.plan.steps
                        if s.tool == "company_profile"][0]
        self.assertEqual(profile_step.status, "done")
        self.assertTrue(any(e.kind == "retry" for e in result.trace))

    def test_permanent_failure_uses_disclosed_fallback(self):
        registry = build_default_registry()
        break_tool(registry, "company_profile",
                   lambda args: (_ for _ in ()).throw(
                       RuntimeError("boom")))
        agent = ResearchAgent(
            registry, settings=mock_settings(),
            retry_policy=RetryPolicy(sleeper=lambda s: None))
        result = agent.run("Create a comprehensive profile of Microsoft")
        self.assertEqual(len(result.recoveries), 1)
        recovery = result.recoveries[0]
        self.assertEqual(recovery["failed_tool"], "company_profile")
        # financial/sec fallbacks duplicate planned steps, so the
        # chain lands on web_search.
        self.assertEqual(recovery["fallback_tool"], "web_search")
        self.assertEqual(result.status, "completed_with_gaps")
        self.assertIn("Error recovery", result.report_markdown)
        json.dumps(result.to_dict())

    def test_circuit_breaker_stops_routing_to_dead_tool(self):
        registry = build_default_registry()
        calls = {"n": 0}

        def dead(args):
            calls["n"] += 1
            raise RuntimeError("boom")

        break_tool(registry, "web_search", dead)
        breaker = CircuitBreaker(failure_threshold=1,
                                 cooldown_seconds=3600)
        agent = ResearchAgent(
            registry, settings=mock_settings(),
            retry_policy=RetryPolicy(sleeper=lambda s: None),
            circuit_breaker=breaker)
        # First run opens the breaker (fallback: sentiment/memory).
        agent.run("Create a comprehensive profile of Microsoft")
        first_calls = calls["n"]
        self.assertGreaterEqual(first_calls, 1)
        # Second run must not call the dead tool at all.
        result = agent.run("Create a comprehensive profile of Apple")
        self.assertEqual(calls["n"], first_calls)
        self.assertTrue(any(e.kind == "circuit"
                            for e in result.trace))
        self.assertEqual(
            result.reliability["circuit_breaker"]["web_search"]["state"],
            "open")

    def test_synthesis_in_report_and_result(self):
        registry = build_default_registry()
        agent = ResearchAgent(registry, settings=mock_settings())
        result = agent.run("Create a comprehensive profile of Microsoft")
        self.assertIsNotNone(result.synthesis)
        # Mock evidence excluded: no findings laundered from stubs.
        self.assertEqual(result.synthesis["findings"], [])
        self.assertIn("Synthesis", result.report_markdown)
        self.assertIn("excluded from synthesis", result.report_markdown)
        self.assertEqual(result.status, "completed")


if __name__ == "__main__":
    unittest.main()
