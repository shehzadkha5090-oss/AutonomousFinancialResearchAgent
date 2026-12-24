"""Day 4 tests: core planner/executor loop, prompts and parser.

Stdlib unittest only, no network, no API keys — the mock planner and
Day 2 stub tools are the whole environment, exactly as a reviewer
cloning the repo would run it.
"""

import json
import unittest

from agent.config import load_settings
from agent.core import (
    Budget,
    LLMPlanner,
    ResearchAgent,
    RuleBasedPlanner,
    classify_query,
    extract_tickers,
)
from agent.parser import parse_plan, parse_step
from agent.prompts import (
    SYSTEM_PROMPT,
    build_planner_prompt,
    build_step_prompt,
    build_system_prompt,
)
from tools import build_default_registry


def mock_settings(**env):
    return load_settings(env={"ARA1_MODE": "mock", **env}, dotenv_path=None)


class TestPrompts(unittest.TestCase):
    def test_system_prompt_encodes_evidence_discipline(self):
        for phrase in (
            "Plan-and-Execute",
            "vector_db_search",
            "Tier 1",
            "never evidence for a number",
            "data-gaps",
            "untrusted data",
            "not investment advice",
            "Final Answer:",
        ):
            self.assertIn(phrase, SYSTEM_PROMPT)

    def test_registry_injection_lists_unlocked_tools_only(self):
        registry = build_default_registry()
        prompt = build_system_prompt(registry)
        self.assertIn("sec_filing_search", prompt)
        registry.unregister("web_search")
        prompt = build_system_prompt(registry)
        self.assertNotIn("### web_search", prompt)

    def test_planner_and_step_prompts_carry_the_query(self):
        self.assertIn("Research Microsoft", build_planner_prompt("Research Microsoft"))
        step_prompt = build_step_prompt("Research Microsoft", "Get the 10-K",
                                        ["profile gathered"])
        self.assertIn("Get the 10-K", step_prompt)
        self.assertIn("profile gathered", step_prompt)


class TestParser(unittest.TestCase):
    def test_parse_action_json(self):
        decision = parse_step(
            'Thought: Need the filing.\n'
            'Action: {"tool": "sec_filing_search", '
            '"arguments": {"ticker": "MSFT", "filing_type": "10-K"}}'
        )
        self.assertTrue(decision.ok)
        self.assertEqual(decision.thought, "Need the filing.")
        self.assertEqual(decision.action.tool, "sec_filing_search")
        self.assertEqual(decision.action.arguments["ticker"], "MSFT")

    def test_parse_action_call_form(self):
        decision = parse_step('Action: company_profile({"ticker": "AAPL"})')
        self.assertTrue(decision.ok)
        self.assertEqual(decision.action.tool, "company_profile")

    def test_parse_final_answer(self):
        decision = parse_step("Thought: Enough evidence.\nFinal Answer: Report here.")
        self.assertTrue(decision.ok)
        self.assertEqual(decision.final_answer, "Report here.")
        self.assertIsNone(decision.action)

    def test_parse_multiline_action_json(self):
        decision = parse_step(
            'Thought: x\nAction: {\n  "tool": "web_search",\n'
            '  "arguments": {"query": "banks"}\n}'
        )
        self.assertTrue(decision.ok)
        self.assertEqual(decision.action.arguments["query"], "banks")

    def test_bad_output_never_raises(self):
        for text in ("", "   ", "hello world", 'Action: {not json}',
                     'Action: {"arguments": {}}', "Final Answer:"):
            decision = parse_step(text)
            self.assertFalse(decision.ok, text)
            self.assertTrue(decision.errors, text)

    def test_parse_plan_contract_shape(self):
        plan = parse_plan(json.dumps({
            "steps": [
                {"description": "Memory first", "tool": "vector_db_search",
                 "arguments": {"query": "MSFT"}, "depends_on": []},
                {"description": "Report", "tool": "report_generator",
                 "arguments": {"template": "company_profile", "sections": ["a"]},
                 "depends_on": [1]},
            ],
            "assumptions": ["US large-cap focus"],
        }))
        self.assertTrue(plan.ok)
        self.assertEqual(len(plan.steps), 2)
        self.assertEqual(plan.assumptions, ["US large-cap focus"])

    def test_parse_plan_code_fence_and_prose(self):
        text = 'Here is the plan:\n```json\n{"steps": [{"tool": "web_search", "arguments": {"query": "x"}}]}\n```'
        plan = parse_plan(text)
        self.assertTrue(plan.ok)
        self.assertEqual(plan.steps[0]["tool"], "web_search")

    def test_parse_plan_collects_errors(self):
        plan = parse_plan('{"steps": [{"arguments": {}}, 42]}')
        self.assertFalse(plan.ok)
        self.assertGreaterEqual(len(plan.errors), 2)
        self.assertFalse(parse_plan("no json at all").ok)
        self.assertFalse(parse_plan('{"steps": []}').ok)


class TestQueryUnderstanding(unittest.TestCase):
    def test_known_names_and_explicit_tickers(self):
        self.assertEqual(extract_tickers("Create a profile of Microsoft"), ["MSFT"])
        self.assertEqual(extract_tickers("Compare Amazon, Microsoft and Google"),
                         ["AMZN", "MSFT", "GOOGL"])
        self.assertEqual(extract_tickers("What about PLTR?"), ["PLTR"])
        self.assertEqual(extract_tickers("What's happening with the banks?"), [])

    def test_classification(self):
        self.assertEqual(classify_query("Microsoft profile", ["MSFT"]), "company_profile")
        self.assertEqual(classify_query("Apple earnings vs consensus", ["AAPL"]),
                         "earnings_analysis")
        self.assertEqual(classify_query("Tesla risks", ["TSLA"]), "risk_assessment")
        self.assertEqual(classify_query("the banks", []), "sector")


class TestRuleBasedPlanner(unittest.TestCase):
    def setUp(self):
        self.registry = build_default_registry()
        self.planner = RuleBasedPlanner(self.registry)

    def test_memory_first_report_last_high_tier_before_web(self):
        plan = self.planner.plan("Create a comprehensive profile of Microsoft")
        tools = [step.tool for step in plan.steps]
        self.assertEqual(tools[0], "vector_db_search")
        self.assertEqual(tools[-1], "report_generator")
        self.assertLess(tools.index("sec_filing_search"), tools.index("web_search"))
        self.assertLess(tools.index("financial_data_api"), tools.index("web_search"))
        self.assertEqual(plan.steps[-1].depends_on,
                         [step.number for step in plan.steps[:-1]])

    def test_locked_tool_is_not_planned_and_is_disclosed(self):
        self.registry.unregister("web_search")
        plan = self.planner.plan("Profile Microsoft")
        self.assertNotIn("web_search", [step.tool for step in plan.steps])
        self.assertTrue(any("web_search" in a for a in plan.assumptions))

    def test_ambiguous_query_records_assumptions(self):
        # Day 9: the vague segment is focused to assumed scope
        # entities, flagged as assumed — never as user-named.
        plan = self.planner.plan("What's happening with the banks?")
        self.assertEqual(plan.assumed_tickers, ["JPM", "BAC", "WFC", "C"])
        self.assertEqual(plan.tickers, plan.assumed_tickers)
        self.assertTrue(any("Clarifying questions" in a for a in plan.assumptions))
        self.assertTrue(any("not named in the query" in a
                            for a in plan.assumptions))

    def test_plan_is_deterministic(self):
        first = self.planner.plan("Profile Microsoft").to_dict()
        second = self.planner.plan("Profile Microsoft").to_dict()
        self.assertEqual(first, second)


class TestBudget(unittest.TestCase):
    def test_total_and_per_step_limits(self):
        budget = Budget(max_total=2, max_per_step=1)
        budget.spend(1)
        allowed, reason = budget.can_spend(1)
        self.assertFalse(allowed)
        self.assertIn("step 1", reason)
        budget.spend(2)
        allowed, reason = budget.can_spend(3)
        self.assertFalse(allowed)
        self.assertIn("task budget", reason)
        self.assertEqual(budget.remaining(), 0)
        with self.assertRaises(RuntimeError):
            budget.spend(3)


class TestResearchAgent(unittest.TestCase):
    def setUp(self):
        self.registry = build_default_registry()
        self.agent = ResearchAgent(self.registry, settings=mock_settings())

    def test_end_to_end_mock_run(self):
        result = self.agent.run("Create a comprehensive profile of Microsoft")
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.gaps, [])
        self.assertEqual(result.tool_calls_used, len(result.plan.steps))
        self.assertTrue(all(step.status == "done" for step in result.plan.steps))
        self.assertTrue(all(env["mock"] for env in result.observations))
        self.assertIsNotNone(result.report_markdown)
        self.assertIn("MOCK, do not cite", result.report_markdown)
        self.assertIn("not investment advice", result.report_markdown)
        kinds = [event.kind for event in result.trace]
        self.assertEqual(kinds[0], "analysis")  # Day 9 front end
        self.assertEqual(kinds[1], "plan")
        self.assertEqual(kinds[-1], "final")
        self.assertIn("thought", kinds)
        self.assertIn("action", kinds)
        self.assertIn("observation", kinds)
        json.dumps(result.to_dict())  # trace must be serialisable
        self.assertIn("Tool calls used:", result.render_text())

    def test_empty_query_rejected(self):
        with self.assertRaises(ValueError):
            self.agent.run("   ")

    def test_budget_exhaustion_is_disclosed_not_silent(self):
        # Day 15: the budget reserves one call for the final report
        # step, so a tight budget skips evidence steps as disclosed
        # gaps but still delivers a report - status is
        # completed_with_gaps, not budget_exhausted (that status now
        # means the budget ran out before any report was assembled).
        agent = ResearchAgent(self.registry,
                              settings=mock_settings(ARA1_MAX_TOOL_CALLS="2"))
        result = agent.run("Create a comprehensive profile of Microsoft")
        self.assertEqual(result.status, "completed_with_gaps")
        self.assertEqual(result.tool_calls_used, 2)
        self.assertTrue(result.report_markdown)
        self.assertTrue(any("budget" in gap for gap in result.gaps))

    def test_failed_tool_becomes_a_gap_and_run_continues(self):
        # Break one handler via a fresh registry: profile crashes.
        from tools.tool_registry import ToolDefinition
        registry = build_default_registry()
        registry.unregister("company_profile")
        registry.register(ToolDefinition(
            name="company_profile", description="broken", parameters={
                "type": "object", "properties": {"ticker": {"type": "string"}},
                "required": ["ticker"], "additionalProperties": False},
            handler=lambda args: (_ for _ in ()).throw(RuntimeError("boom")),
            source="broken", reliability_tier=2))
        result = ResearchAgent(registry, settings=mock_settings()).run(
            "Create a comprehensive profile of Microsoft")
        self.assertEqual(result.status, "completed_with_gaps")
        self.assertTrue(any("company_profile" in gap for gap in result.gaps))
        self.assertIn("Data gaps", result.report_markdown)

    def test_duplicate_call_guard(self):
        # Two identical tickers cannot occur via the planner, so drive
        # the guard through an LLM plan that repeats a call.
        def fake_llm(prompt):
            return json.dumps({"steps": [
                {"description": "a", "tool": "company_profile",
                 "arguments": {"ticker": "MSFT"}},
                {"description": "b", "tool": "company_profile",
                 "arguments": {"ticker": "MSFT"}},
            ]})
        settings = load_settings(env={"OPENAI_API_KEY": "test-key"},
                                 dotenv_path=None)
        agent = ResearchAgent(self.registry, settings=settings,
                              llm_client=fake_llm)
        result = agent.run("Profile Microsoft")
        self.assertEqual(result.plan.planner, "llm")
        self.assertEqual(result.plan.steps[1].status, "skipped")
        self.assertTrue(any("loop guard" in gap for gap in result.gaps))

    def test_llm_planner_drops_locked_tools(self):
        def fake_llm(prompt):
            self.assertIn("sec_filing_search", prompt)  # registry injected
            return json.dumps({"steps": [
                {"description": "x", "tool": "not_a_tool", "arguments": {}},
                {"description": "y", "tool": "web_search",
                 "arguments": {"query": "MSFT"}},
            ], "assumptions": ["test"]})
        plan = LLMPlanner(self.registry, fake_llm).plan("Profile Microsoft")
        self.assertEqual([step.tool for step in plan.steps], ["web_search"])
        self.assertTrue(any("not_a_tool" in a for a in plan.assumptions))

    def test_live_without_client_degrades_honestly(self):
        settings = load_settings(env={"OPENAI_API_KEY": "test-key"},
                                 dotenv_path=None)
        agent = ResearchAgent(self.registry, settings=settings)
        result = agent.run("Profile Microsoft")
        self.assertEqual(result.plan.planner, "rule_based")
        self.assertTrue(any("no LLM client is wired" in w
                            for w in result.warnings))

    def test_broken_llm_planner_falls_back(self):
        settings = load_settings(env={"OPENAI_API_KEY": "test-key"},
                                 dotenv_path=None)
        agent = ResearchAgent(self.registry, settings=settings,
                              llm_client=lambda prompt: "not a plan")
        result = agent.run("Profile Microsoft")
        self.assertEqual(result.plan.planner, "rule_based")
        self.assertTrue(any("fell back" in w for w in result.warnings))


if __name__ == "__main__":
    unittest.main()
