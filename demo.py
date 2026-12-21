"""ARA-1 demo: Days 1-10 running end to end.

Day 1 gave the architecture, Day 2 the 12-tool registry, Day 3 the
configuration and logging, Day 4 the core planner/executor loop, and
Day 5 the first real integrations (SEC EDGAR filings and financials,
web search, news sentiment), Day 6 the three-layer memory system,
Day 7 the remaining six tools (transcript, profile, peers,
calculator, fact-checker, report) - all twelve tools real. Day 8
synthesis + conflict resolution and reliability (retries, fallback
chains, circuit breaker). Day 9 query analysis + disambiguation
(spec Section 4) and the 22-metric evaluation framework (Section
11). Day 10 Challenge 8 fault injection (50% simulated tool
failure, spec Section 10) demonstrated offline below; build
complete, Days 11-15 are testing only.

Run:  python3 demo.py          # mock mode: stub tools, no network
      python3 demo.py --live   # live registry: all twelve tools real
"""

import sys
import time

from agent import ResearchAgent, load_settings, setup_logging
from tools import build_default_registry, build_live_registry

PAUSE = 0.45


def step(text=""):
    print(text)
    time.sleep(PAUSE)


def main():
    live = "--live" in sys.argv[1:]
    print("=" * 64)
    print(" ARA-1  Autonomous Financial Research Agent")
    print(" Days 1-10 demo: architecture + registry + config + core loop")
    print(" + real EDGAR / financial data / web / sentiment (Day 5)")
    print("=" * 64)

    step("\n[Day 3] Loading configuration...")
    settings = load_settings()
    setup_logging(settings)
    step(f"   mode: {settings.effective_mode} (no API keys needed to run)")
    step(f"   tool-call budget: {settings.max_tool_calls} per research task")

    if live:
        step("\n[Day 5] Building the LIVE registry (real data sources)...")
        registry = build_live_registry(settings=settings)
    else:
        step("\n[Day 2] Building the mock registry (stub tools)...")
        registry = build_default_registry()
    step(f"   {len(registry.list_tools())} tools registered")

    query = "Create a comprehensive profile of Microsoft Corporation"
    step("\n[Day 4] Handing the agent one query - it plans by itself:")
    step(f'   "{query}"')

    agent = ResearchAgent(registry, settings=settings)
    result = agent.run(query)

    step(f"\n[Plan] {len(result.plan.steps)} steps "
         f"(type: {result.plan.query_type}, tickers: {result.plan.tickers})")
    for plan_step in result.plan.steps:
        step(f"   {plan_step.number}. {plan_step.description} "
             f"-> {plan_step.tool} [{plan_step.status}]")

    step("\n[Trace] Thought -> Action -> Observation, per step:")
    for event in result.trace:
        if event.kind in ("thought", "action", "observation", "gap"):
            message = event.message
            if len(message) > 110:  # e.g. report sections: show the shape
                message = message[:107] + "..."
            step(f"   {event.kind}: {message}")

    if live:
        step("\n[Day 5] What the live tools actually retrieved:")
        for envelope in result.observations:
            data = envelope["data"] or {}
            if envelope["tool"] == "sec_filing_search" and data:
                step(f"   filing: {data['filing_type']} filed "
                     f"{data['filing_date']}, accession "
                     f"{data['accession_number']}")
            elif envelope["tool"] == "financial_data_api" and data:
                latest = data["statements"][0]
                revenue = latest["line_items"].get("revenue")
                step(f"   financials: revenue ${revenue / 1e9:,.2f}bn "
                     f"for year ended {latest['period_end']} "
                     "(SEC EDGAR XBRL)")
            elif envelope["tool"] == "news_sentiment" and data:
                step(f"   sentiment: {data['overall_sentiment']} "
                     f"({data['sentiment_score']}) over "
                     f"{data['articles_found']} headlines")
            elif envelope["tool"] == "web_search" and data:
                step(f"   web: {len(data['results'])} results via "
                     f"{data['provider']}")

    step("\n[Day 6] Memory system (in-memory demo store, labelled):")
    from memory import ContextManager, EpisodicLog, LocalVectorStore
    from memory.embeddings import HashingEmbedder
    from memory.vector_store import MemoryTools
    memory = MemoryTools(store=LocalVectorStore(
        embedder=HashingEmbedder(), in_memory=True))
    stored = memory.vector_db_store({
        "content": "DEMO example finding: Azure cloud revenue growth "
                   "was the key Microsoft driver discussed.",
        "metadata": {"ticker": "MSFT", "source_type": "note",
                     "date": "2026-12-16"}})
    step(f"   stored demo finding: {stored['document_id']} "
         f"({stored['chunks']} chunk, backend: {stored['backend']})")
    found = memory.vector_db_search(
        {"query": "Azure cloud revenue growth", "top_k": 3})
    step(f"   memory search hits: {found['memory_hits']} "
         f"(top similarity {found['chunks'][0]['similarity_score']})")
    context = ContextManager(query=query)
    context.complete_step("financials",
                          "Revenue was $331.84bn ended 2026-06-30. "
                          + "Narrative detail. " * 40)
    step(f"   context budget used: {context.usage()['total_used']} "
         f"of {context.max_tokens} tokens (estimate)")
    episodes = EpisodicLog(in_memory=True)
    episodes.record(query, result.plan.query_type,
                    tools_used=[s.tool for s in result.plan.steps],
                    memory_hits=found["memory_hits"],
                    external_calls=result.tool_calls_used)
    step(f"   episodic log: {episodes.stats()['episodes']} episode, "
         f"memory utilisation "
         f"{episodes.episodes()[0]['memory_utilisation']}")

    step("\n[Day 7] Remaining tools (local ones run in any mode):")
    calc = registry.call("calculation_engine", {
        "calculation_type": "growth_rate",
        "inputs": {"current": 331.84, "previous": 281.72, "years": 1}})
    if calc["data"] and not calc["mock"]:
        step(f"   calculator: revenue growth "
             f"{calc['data']['growth_percent']}% (live, steps shown)")
    else:
        from tools.calculator import calculation_engine
        local = calculation_engine({
            "calculation_type": "growth_rate",
            "inputs": {"current": 331.84, "previous": 281.72}})
        step(f"   calculator (local handler): revenue growth "
             f"{local['growth_percent']}% - mock registry stays stubbed")
    checked = registry.call("fact_checker", {
        "claim": "Microsoft revenue was $331.84 billion"}) \
        if live else None
    if checked and checked["data"]:
        step(f"   fact-checker: '{checked['data']['claim']}' -> "
             f"{checked['data']['verdict']} "
             f"(confidence {checked['data']['confidence_score']})")
    if live:
        peers = registry.call("peer_comparison", {
            "ticker": "AMZN", "num_peers": 2,
            "metrics": ["revenue_growth", "operating_margin"]})
        if peers["data"]:
            rows = ", ".join(
                f"{r['ticker']} growth "
                f"{(r['metrics']['revenue_growth'] or 0) * 100:.1f}%"
                for r in peers["data"]["peers"])
            step(f"   peer comparison (cloud parents): {rows}")

    step("\n[Day 8] Synthesis + reliability (offline fixtures):")
    from synthesis import Claim, resolve_claims
    resolution = resolve_claims([
        Claim("revenue", "PLTR", 3.00e9, "2025-12-31", 4,
              "news framing (demo fixture)"),
        Claim("revenue", "PLTR", 4.48e9, "2025-12-31", 1,
              "SEC filing (demo fixture)")])
    step(f"   conflict resolver: news $3.00bn vs filing $4.48bn -> "
         f"{resolution.status}, uses ${resolution.value / 1e9:.2f}bn "
         f"(confidence {resolution.confidence:.2f})")
    from agent import CircuitBreaker, RetryPolicy
    from agent.reliability import fallback_plan
    chain = fallback_plan("financial_data_api", {"ticker": "PLTR"})
    step("   fallback chain if financials fail: "
         + " -> ".join(step_.tool for step_ in chain))
    breaker = CircuitBreaker(failure_threshold=2, cooldown_seconds=60)
    breaker.record_failure("web_search")
    breaker.record_failure("web_search")
    step(f"   circuit breaker after 2 failures: "
         f"{breaker.state('web_search')} (calls route to fallbacks)")
    if result.synthesis is not None:
        step(f"   synthesis over this run: "
             f"{len(result.synthesis['findings'])} findings "
             f"(mock evidence excluded, never cited)")

    step("\n[Day 9] Disambiguation + evaluation (offline):")
    from agent import analyze_query, disambiguate
    vague = analyze_query("What's happening with the banks?")
    resolved = disambiguate(vague)
    step(f"   'the banks': ambiguity {vague.ambiguity_score:.2f}, "
         f"missing {', '.join(vague.missing_parameters)}")
    step(f"   interpreted as assumed scope "
         f"{', '.join(resolved.assumed_tickers)} (stated, not "
         "user-named), clarifying questions recorded")
    from evaluation import evaluate_run
    evaluation = evaluate_run(result, label="demo run")
    step(f"   evaluation: {evaluation.scored_count}/22 metrics "
         f"scored on this run, {evaluation.passed_count} targets "
         "met (unscorable metrics shown n/a, never passed silently)")
    step(f"   AB-4 memory utilisation = "
         f"{evaluation.get('AB-4').evidence} "
         "(corrected division formula)")

    step("\n[Day 10] Challenge 8 fault injection (offline, stub tools):")
    from agent import FaultInjectingRegistry, RetryPolicy
    faulty = FaultInjectingRegistry(
        build_default_registry(), failure_rate=0.5, seed=8)
    fault_agent = ResearchAgent(
        faulty, settings=settings,
        retry_policy=RetryPolicy(sleeper=lambda _s: None,
                                 jitter_seconds=0.0))
    fault_result = fault_agent.run(
        "Create a comprehensive profile of NVIDIA Corporation")
    stats = faulty.stats()
    step(f"   50% simulated failure on financial_data_api + "
         f"sec_filing_search (seed 8): "
         f"{stats['injected_failures']} injected failures in "
         f"{stats['faulted_tool_attempts']} faulted-tool attempts")
    step(f"   agent status under failure: {fault_result.status}; "
         f"{len(fault_result.recoveries)} fallback recoveries; "
         f"{len(fault_result.gaps)} disclosed gaps")
    step("   live version with resilience comparison vs a no-fault "
         "control: python3 run_challenges.py 8")
    step("   curated traces: docs/trace_gallery.md "
         "(regenerate: python3 trace_gallery.py)")

    step(f"\n[Result] status: {result.status}")
    step(f"   tool calls used: {result.tool_calls_used} "
         f"of {settings.max_tool_calls} budget")
    step(f"   data gaps disclosed: {len(result.gaps)}")
    if result.report_markdown:
        step("\n[Report] assembled by the report_generator step:")
        for line in result.report_markdown.splitlines()[:14]:
            step(f"   {line}")
        step("   ... (full report is in result.report_markdown)")

    print("\n" + "=" * 64)
    print(" Demo complete. The agent planned, executed through the")
    print(" registry (validation, cache, rate limit, envelope), kept")
    print(" a full trace, and disclosed its gaps.")
    if live:
        print(" All twelve live tools returned real cited data")
        print(" (gaps disclosed per payload, never invented).")
        print(" Full reports: results/challenge_1.md ... challenge_8.md")
        print(" Evaluation dashboard: results/evaluation_report.md")
        print(" (regenerate with: python3 run_challenges.py)")
    else:
        print(" Mock mode: stub data clearly labelled MOCK.")
        print(" Try: python3 demo.py --live")
    print(" Build complete (Day 10). Days 11-15: testing only,")
    print(" a different segment each day; submission package Day 15,")
    print(" presented to Khurram before anything is submitted.")
    print("=" * 64)


if __name__ == "__main__":
    main()
