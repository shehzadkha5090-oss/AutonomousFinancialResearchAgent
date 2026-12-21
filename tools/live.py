"""The live registry (Days 5-7): all twelve tools real.

``build_default_registry()`` (Day 2) stays all-stub forever: it is
the deterministic, network-free registry the test-suite and the mock
demo run against. This builder is its live counterpart - the four
Day 5 integrations (EDGAR filings, EDGAR XBRL financials, web search,
news sentiment), the two Day 6 memory tools, and since Day 7 the
remaining six (transcript, company profile, peer comparison,
calculator, fact-checker, report generator), all registered as real
tools with ``mock=False``. Individual payloads still disclose their
own gaps (e.g. a transcript that no free source carries, executives
without yfinance), so a report assembled from this registry mixes
live evidence and disclosed gaps, and can never confuse the two.

Settings come from Day 3 config: the SEC User-Agent, the request
timeout, and any Tavily/Brave keys the user configured. With no keys
at all the live registry still works - EDGAR needs none, web search
degrades to Bing parsing, sentiment scores locally.
"""

from __future__ import annotations

from typing import Any

from tools.calculator import calculation_engine
from tools.edgar import EdgarClient
from tools.fact_checker import FactChecker
from tools.profile import ProfileClient
from tools.report import report_generator
from tools.transcript import TranscriptClient
from tools.financial_data import FinancialDataClient
from tools.http_client import HttpClient, PostTransport, Transport
from tools.schemas import load_schemas
from tools.sentiment import NewsSentimentClient
from tools.stubs import _TOOL_TABLE
from tools.tool_registry import ToolDefinition, ToolRegistry
from tools.web_search import WebSearchClient

#: All twelve tools wired to real handlers (Days 5-7 complete).
LIVE_TOOLS = ("sec_filing_search", "financial_data_api",
              "web_search", "news_sentiment",
              "vector_db_search", "vector_db_store",
              "earnings_transcript", "company_profile",
              "peer_comparison", "calculation_engine",
              "fact_checker", "report_generator")


def build_live_registry(settings: Any | None = None,
                        transport: Transport | None = None,
                        post_transport: PostTransport | None = None,
                        memory_store: Any | None = None,
                        memory_dir: Any | None = None,
                        ) -> ToolRegistry:
    """Registry with all twelve real tools (Days 5-7).

    ``transport``/``post_transport`` are injectable for tests; live
    runs leave them ``None`` and get the urllib defaults. Memory is
    lazy: the vector store is only built (and disk only touched) on
    the first memory call; tests inject an in-memory store.
    """
    if settings is None:
        from agent.config import load_settings

        settings = load_settings()
    http = HttpClient(
        transport=transport,
        post_transport=post_transport,
        user_agent=settings.sec_edgar_user_agent,
        timeout=settings.request_timeout_seconds,
    )
    edgar = EdgarClient(http)
    financials = FinancialDataClient(http, edgar)
    search = WebSearchClient(
        http,
        tavily_api_key=getattr(settings, "tavily_api_key", ""),
        brave_search_api_key=getattr(settings, "brave_search_api_key", ""),
    )
    sentiment = NewsSentimentClient(http)
    profile = ProfileClient(http, edgar, financials)
    transcript = TranscriptClient(http, edgar, search)
    fact_checker = FactChecker(financials, search)
    from memory.vector_store import MemoryTools

    memory = MemoryTools(store=memory_store, persist_dir=memory_dir)

    real_handlers = {
        # name -> (handler, source label, tier)
        "sec_filing_search": (edgar.sec_filing_search,
                              "SEC EDGAR (live)", 1),
        # EDGAR XBRL is the filed source itself: Tier 1, upgraded
        # from the stub's Tier 2 placeholder (see financial_data.py).
        "financial_data_api": (financials.financial_data_api,
                               "SEC EDGAR XBRL company facts (live)", 1),
        "web_search": (search.web_search,
                       f"Web search via {search.provider} (live)", 4),
        "news_sentiment": (sentiment.news_sentiment,
                           "Bing News headlines, local scoring (live)", 4),
        # Day 6: real long-term memory. Backend/embedder are named in
        # every payload (Chroma+MiniLM when installed, labelled local
        # fallback otherwise), so tier stays the internal-tool Tier 2.
        "vector_db_search": (memory.vector_db_search,
                             "Long-term memory vector store (live)", 2),
        "vector_db_store": (memory.vector_db_store,
                            "Long-term memory vector store (live)", 2),
        # Day 7: the remaining six. Tiers: transcript is Tier 3
        # (management words via third party / 8-K fallback disclosed
        # in payload); profile/peers mix Tier 1 EDGAR identity and
        # XBRL metrics with a Stooq price, so Tier 2 overall;
        # calculator/report are local computation over cited inputs;
        # fact-checker verdicts rest on Tier 1 matches.
        "earnings_transcript": (transcript.earnings_transcript,
                                "Earnings transcript via web search, "
                                "EDGAR 8-K fallback (live)", 3),
        "company_profile": (profile.company_profile,
                            "SEC EDGAR profile + Stooq price (live)", 2),
        "peer_comparison": (profile.peer_comparison,
                            "Peer metrics via EDGAR XBRL + Stooq (live)", 2),
        "calculation_engine": (calculation_engine,
                               "Local calculation (live)", 2),
        "fact_checker": (fact_checker.fact_checker,
                         "Cross-source fact check, EDGAR-first (live)", 2),
        "report_generator": (report_generator,
                             "Local report templating (live)", 2),
    }

    schemas = load_schemas()
    registry = ToolRegistry(cache_ttl_seconds=settings.cache_ttl_seconds)
    for name, (stub_handler, stub_source, tier, cacheable,
               rate_limit) in _TOOL_TABLE.items():
        schema = schemas[name]
        if name in real_handlers:
            handler, source, live_tier = real_handlers[name]
            registry.register(ToolDefinition(
                name=name, description=schema["description"],
                parameters=schema["parameters"], handler=handler,
                source=source, reliability_tier=live_tier, mock=False,
                cacheable=cacheable, rate_limit=rate_limit))
        else:
            registry.register(ToolDefinition(
                name=name, description=schema["description"],
                parameters=schema["parameters"], handler=stub_handler,
                source=stub_source, reliability_tier=tier, mock=True,
                cacheable=cacheable, rate_limit=rate_limit))
    return registry
