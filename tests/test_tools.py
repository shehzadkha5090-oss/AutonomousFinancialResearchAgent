"""Day 2 tests: twelve schemas, validation, envelope, cache, rate limit.

Written with ``unittest`` so they run with no installs
(``python -m unittest discover -s tests -t .`` from the project root)
and also under pytest once ``requirements.txt`` is installed.
"""

from __future__ import annotations

import unittest

from tools import ToolDefinition, ToolRegistry, build_default_registry
from tools.schemas import TOOL_NAMES, load_schemas

ENVELOPE_KEYS = {
    "tool", "source", "retrieved_at", "reliability_tier",
    "data", "error", "cached", "mock",
}

# One valid argument set per tool, used for the dispatch sweep.
VALID_ARGS: dict[str, dict] = {
    "sec_filing_search": {"ticker": "MSFT", "filing_type": "10-K", "year": 2025},
    "web_search": {"query": "Microsoft cloud growth", "num_results": 3, "date_range": "month"},
    "earnings_transcript": {"ticker": "AAPL", "quarter": "Q4", "year": 2025},
    "financial_data_api": {"ticker": "MSFT", "statement_type": "income_statement",
                           "period": "annual", "years": 3},
    "news_sentiment": {"query": "Tesla", "num_articles": 10, "lookback_days": 14},
    "vector_db_search": {"query": "Microsoft Azure margins", "top_k": 5,
                         "filter": {"ticker": "MSFT", "source_type": "filing"}},
    "vector_db_store": {"content": "Azure grew strongly in FY2025.",
                        "metadata": {"ticker": "MSFT", "date": "2026-12-11",
                                     "source_type": "note"}},
    "company_profile": {"ticker": "MSFT"},
    "peer_comparison": {"ticker": "MSFT", "num_peers": 4,
                        "metrics": ["revenue_growth", "operating_margin"]},
    "report_generator": {"template": "company_profile",
                         "sections": ["## Overview\nMicrosoft is..."],
                         "sources": ["SEC EDGAR 10-K 2025"]},
    "fact_checker": {"claim": "Microsoft revenue grew in FY2025.",
                     "sources": ["SEC EDGAR 10-K 2025"]},
    "calculation_engine": {"calculation_type": "growth_rate",
                           "inputs": {"current": 120.0, "previous": 100.0}},
}


class TestSchemas(unittest.TestCase):
    def test_all_twelve_schemas_load(self) -> None:
        schemas = load_schemas()
        self.assertEqual(list(schemas), list(TOOL_NAMES))
        self.assertEqual(len(schemas), 12)

    def test_each_schema_has_openai_function_shape(self) -> None:
        for name, schema in load_schemas().items():
            with self.subTest(tool=name):
                self.assertEqual(schema["name"], name)
                # Description must tell the planner when NOT to use it.
                self.assertIn("Do NOT", schema["description"])
                params = schema["parameters"]
                self.assertEqual(params["type"], "object")
                self.assertIs(params["additionalProperties"], False)
                self.assertTrue(params["required"])
                for required in params["required"]:
                    self.assertIn(required, params["properties"])


class TestValidation(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = build_default_registry()

    def test_missing_required_rejected(self) -> None:
        envelope = self.registry.call("sec_filing_search", {"ticker": "MSFT"})
        self.assertIsNone(envelope["data"])
        self.assertEqual(envelope["error"]["code"], "validation_error")
        self.assertTrue(any("filing_type" in p for p in envelope["error"]["details"]))

    def test_wrong_type_rejected(self) -> None:
        envelope = self.registry.call(
            "earnings_transcript", {"ticker": "AAPL", "quarter": "Q4", "year": "2025"})
        self.assertEqual(envelope["error"]["code"], "validation_error")

    def test_boolean_is_not_an_integer(self) -> None:
        # Python bool subclasses int; the validator must not accept True as a year.
        envelope = self.registry.call(
            "earnings_transcript", {"ticker": "AAPL", "quarter": "Q4", "year": True})
        self.assertEqual(envelope["error"]["code"], "validation_error")

    def test_bad_enum_rejected(self) -> None:
        envelope = self.registry.call(
            "sec_filing_search", {"ticker": "MSFT", "filing_type": "10-Z"})
        self.assertEqual(envelope["error"]["code"], "validation_error")
        self.assertTrue(any("10-Z" in p for p in envelope["error"]["details"]))

    def test_bad_enum_inside_array_rejected(self) -> None:
        envelope = self.registry.call(
            "peer_comparison", {"ticker": "MSFT", "metrics": ["revenue_growth", "vibes"]})
        self.assertEqual(envelope["error"]["code"], "validation_error")

    def test_extra_property_rejected(self) -> None:
        envelope = self.registry.call(
            "company_profile", {"ticker": "MSFT", "api_key": "should-not-be-here"})
        self.assertEqual(envelope["error"]["code"], "validation_error")
        self.assertTrue(any("api_key" in p for p in envelope["error"]["details"]))

    def test_out_of_range_rejected(self) -> None:
        envelope = self.registry.call("web_search", {"query": "x", "num_results": 500})
        self.assertEqual(envelope["error"]["code"], "validation_error")

    def test_nested_object_validated(self) -> None:
        envelope = self.registry.call(
            "vector_db_search", {"query": "x", "filter": {"source_type": "rumour"}})
        self.assertEqual(envelope["error"]["code"], "validation_error")

    def test_non_numeric_calculation_input_rejected(self) -> None:
        envelope = self.registry.call(
            "calculation_engine",
            {"calculation_type": "margin", "inputs": {"revenue": "lots"}})
        self.assertEqual(envelope["error"]["code"], "validation_error")

    def test_valid_args_pass_validation(self) -> None:
        for name, args in VALID_ARGS.items():
            with self.subTest(tool=name):
                self.assertEqual(self.registry.validate(name, args), [])


class TestDispatchAndEnvelope(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = build_default_registry()

    def test_all_twelve_dispatch_with_envelope_shape(self) -> None:
        for name, args in VALID_ARGS.items():
            with self.subTest(tool=name):
                envelope = self.registry.call(name, args)
                self.assertEqual(set(envelope), ENVELOPE_KEYS)
                self.assertEqual(envelope["tool"], name)
                self.assertIsNone(envelope["error"])
                self.assertIsInstance(envelope["data"], dict)
                self.assertTrue(envelope["data"]["mock"])  # stubs label themselves
                self.assertTrue(envelope["mock"])
                self.assertFalse(envelope["cached"])
                self.assertIn(envelope["reliability_tier"], range(1, 6))
                self.assertIn("T", envelope["retrieved_at"])  # ISO-8601

    def test_reliability_tiers_match_spec(self) -> None:
        tiers = {name: self.registry.call(name, args)["reliability_tier"]
                 for name, args in VALID_ARGS.items()}
        self.assertEqual(tiers["sec_filing_search"], 1)       # audited filing
        self.assertEqual(tiers["financial_data_api"], 2)      # structured data
        self.assertEqual(tiers["earnings_transcript"], 3)     # management commentary
        self.assertEqual(tiers["web_search"], 4)              # news / commentary
        self.assertEqual(tiers["news_sentiment"], 4)

    def test_unknown_tool_returns_error_envelope_not_exception(self) -> None:
        envelope = self.registry.call("stock_price_oracle", {"ticker": "MSFT"})
        self.assertIsNone(envelope["data"])
        self.assertEqual(envelope["error"]["code"], "unknown_tool")
        self.assertEqual(len(envelope["error"]["details"]["available"]), 12)

    def test_handler_crash_becomes_error_envelope(self) -> None:
        registry = ToolRegistry()
        registry.register(ToolDefinition(
            name="boom", description="Always crashes. Do NOT use.",
            parameters={"type": "object", "properties": {}, "additionalProperties": False},
            handler=lambda args: 1 / 0, source="test", reliability_tier=5))
        envelope = registry.call("boom", {})
        self.assertEqual(envelope["error"]["code"], "tool_error")
        self.assertIn("ZeroDivisionError", envelope["error"]["message"])

    def test_describe_tools_for_planner(self) -> None:
        described = self.registry.describe_tools()
        self.assertEqual(len(described), 12)
        for entry in described:
            self.assertEqual(entry["type"], "function")
            function = entry["function"]
            self.assertEqual(set(function), {"name", "description", "parameters"})
        self.assertEqual([d["function"]["name"] for d in described], list(TOOL_NAMES))


class TestCacheRateLimitAndUnlock(unittest.TestCase):
    def _counting_registry(self, **definition_kwargs) -> tuple[ToolRegistry, list[int]]:
        calls = [0]

        def handler(args: dict) -> dict:
            calls[0] += 1
            return {"call_number": calls[0], "echo": args}

        registry = ToolRegistry(cache_ttl_seconds=60.0)
        registry.register(ToolDefinition(
            name="counter", description="Counts calls. Do NOT use in production.",
            parameters={"type": "object",
                        "properties": {"x": {"type": "integer"}},
                        "required": ["x"], "additionalProperties": False},
            handler=handler, source="test", reliability_tier=2, **definition_kwargs))
        return registry, calls

    def test_cache_hit_avoids_second_handler_call(self) -> None:
        registry, calls = self._counting_registry()
        first = registry.call("counter", {"x": 1})
        second = registry.call("counter", {"x": 1})
        self.assertEqual(calls[0], 1)
        self.assertFalse(first["cached"])
        self.assertTrue(second["cached"])
        self.assertEqual(second["data"], first["data"])
        # Different arguments are a different cache entry.
        registry.call("counter", {"x": 2})
        self.assertEqual(calls[0], 2)

    def test_cache_expires_after_ttl(self) -> None:
        now = [1000.0]
        registry, calls = self._counting_registry()
        registry._clock = lambda: now[0]  # control time
        registry.call("counter", {"x": 1})
        now[0] += 61.0  # past the 60s TTL
        registry.call("counter", {"x": 1})
        self.assertEqual(calls[0], 2)

    def test_rate_limit_refuses_with_error_envelope(self) -> None:
        registry, calls = self._counting_registry(rate_limit=2, rate_window_seconds=60.0)
        self.assertIsNone(registry.call("counter", {"x": 1})["error"])
        self.assertIsNone(registry.call("counter", {"x": 2})["error"])
        refused = registry.call("counter", {"x": 3})
        self.assertEqual(refused["error"]["code"], "rate_limited")
        self.assertEqual(calls[0], 2)  # handler never ran for the refused call
        # A cache hit is still served while rate-limited.
        self.assertTrue(registry.call("counter", {"x": 1})["cached"])

    def test_unregister_hides_tool_and_drops_cache(self) -> None:
        registry = build_default_registry()
        registry.call("company_profile", {"ticker": "MSFT"})  # populate cache
        self.assertTrue(registry.unregister("company_profile"))
        self.assertNotIn("company_profile", registry)
        self.assertNotIn("company_profile", registry.list_tools())
        self.assertEqual(len(registry.describe_tools()), 11)
        envelope = registry.call("company_profile", {"ticker": "MSFT"})
        self.assertEqual(envelope["error"]["code"], "unknown_tool")
        self.assertFalse(registry.unregister("company_profile"))  # already gone

    def test_duplicate_registration_raises(self) -> None:
        registry = build_default_registry()
        with self.assertRaises(ValueError):
            registry.register(ToolDefinition(
                name="company_profile", description="Duplicate. Do NOT use.",
                parameters={"type": "object", "properties": {}},
                handler=lambda args: {}, source="test", reliability_tier=2))

    def test_vector_db_store_is_not_cached(self) -> None:
        registry = build_default_registry()
        args = VALID_ARGS["vector_db_store"]
        first = registry.call("vector_db_store", args)
        second = registry.call("vector_db_store", args)
        self.assertFalse(first["cached"])
        self.assertFalse(second["cached"])  # writes must always execute
        self.assertEqual(first["data"]["document_id"], second["data"]["document_id"])
        self.assertFalse(first["data"]["stored"])  # stub is honest: nothing persisted


if __name__ == "__main__":
    unittest.main()
