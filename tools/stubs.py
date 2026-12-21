"""Stub handlers for the twelve tools (Day 2) and the default registry.

Real API wiring lands on Day 5 (EDGAR, yfinance, web, sentiment) and
Day 7 (earnings, profile, peers, calculator, fact-checker, report).
Until then every handler returns clearly-labelled mock data in the shape
the real tool will return (spec Section 6, Output column), so the agent
loop, synthesis and tests can be built against the real contract today.

Mock discipline: no network, no API keys, no invented "real" numbers.
Every payload carries ``"mock": True`` and a ``note`` saying so, and the
registry envelope also sets ``mock: True`` - a stub result can never be
mistaken for evidence in a report.
"""

from __future__ import annotations

import hashlib
from typing import Any

from tools.schemas import load_schemas
from tools.tool_registry import Handler, ToolDefinition, ToolRegistry

_NOTE = "MOCK DATA (Day 2 stub) - real source wiring is Day 5/7. Do not cite."


def _mock(payload: dict[str, Any]) -> dict[str, Any]:
    return {"mock": True, "note": _NOTE, **payload}


def sec_filing_search(args: dict[str, Any]) -> dict[str, Any]:
    ticker, filing_type = args["ticker"].upper(), args["filing_type"]
    return _mock({
        "ticker": ticker,
        "filing_type": filing_type,
        "year": args.get("year"),
        "filing_date": None,
        "accession_number": None,
        "text": f"[MOCK {filing_type} filing text for {ticker} would appear here.]",
    })


def web_search(args: dict[str, Any]) -> dict[str, Any]:
    count = args.get("num_results", 5)
    return _mock({
        "query": args["query"],
        "date_range": args.get("date_range", "all"),
        "results": [
            {"url": None, "title": f"[MOCK result {i + 1}]", "snippet": "[MOCK snippet]"}
            for i in range(count)
        ],
    })


def earnings_transcript(args: dict[str, Any]) -> dict[str, Any]:
    return _mock({
        "ticker": args["ticker"].upper(),
        "quarter": args["quarter"],
        "year": args["year"],
        "transcript": "[MOCK transcript with speaker labels would appear here.]",
        "speakers": [],
    })


def financial_data_api(args: dict[str, Any]) -> dict[str, Any]:
    years = args.get("years", 3)
    return _mock({
        "ticker": args["ticker"].upper(),
        "statement_type": args["statement_type"],
        "period": args.get("period", "annual"),
        "years": years,
        # Shape only: real line items arrive with yfinance on Day 5.
        "statements": [{"period_end": None, "line_items": {}} for _ in range(years)],
    })


def news_sentiment(args: dict[str, Any]) -> dict[str, Any]:
    return _mock({
        "query": args["query"],
        "num_articles": args.get("num_articles", 20),
        "lookback_days": args.get("lookback_days", 30),
        "articles": [],
        "overall_sentiment": None,  # "positive" | "neutral" | "negative" when real
        "sentiment_score": None,  # -1.0 .. 1.0 when real
    })


def vector_db_search(args: dict[str, Any]) -> dict[str, Any]:
    return _mock({
        "query": args["query"],
        "top_k": args.get("top_k", 5),
        "filter": args.get("filter", {}),
        "chunks": [],  # {"content", "similarity_score", "metadata"} when real (Day 6)
    })


def vector_db_store(args: dict[str, Any]) -> dict[str, Any]:
    # Deterministic fake ID from the content, so the shape is testable.
    digest = hashlib.sha256(args["content"].encode("utf-8")).hexdigest()[:16]
    return _mock({
        "stored": False,  # honest: nothing is persisted by the stub
        "document_id": f"mock-{digest}",
        "metadata": args.get("metadata", {}),
    })


def company_profile(args: dict[str, Any]) -> dict[str, Any]:
    return _mock({
        "ticker": args["ticker"].upper(),
        "name": None,
        "sector": None,
        "industry": None,
        "market_cap": None,
        "executives": [],
        "description": "[MOCK company description would appear here.]",
    })


def peer_comparison(args: dict[str, Any]) -> dict[str, Any]:
    return _mock({
        "ticker": args["ticker"].upper(),
        "num_peers": args.get("num_peers", 5),
        "metrics": args.get("metrics", ["revenue_growth", "operating_margin", "pe_ratio"]),
        "peers": [],  # peer matrix rows with rankings when real (Day 7)
        "rankings": {},
    })


def report_generator(args: dict[str, Any]) -> dict[str, Any]:
    # The one stub that already does its real job shape-wise: it formats
    # the caller's sections. It still invents no facts of its own.
    body = "\n\n".join(args["sections"])
    sources = args.get("sources", [])
    citations = "\n".join(f"- {source}" for source in sources) or "- (no sources supplied)"
    return _mock({
        "template": args["template"],
        "markdown": f"# Research Report ({args['template']})\n\n{body}\n\n## Sources\n{citations}\n",
    })


def fact_checker(args: dict[str, Any]) -> dict[str, Any]:
    return _mock({
        "claim": args["claim"],
        "sources_checked": args.get("sources", []),
        "verdict": None,  # "supported" | "contradicted" | "unverifiable" when real
        "evidence": [],
        "confidence_score": None,  # 0.0 .. 1.0 when real
    })


def calculation_engine(args: dict[str, Any]) -> dict[str, Any]:
    return _mock({
        "calculation_type": args["calculation_type"],
        "inputs": args["inputs"],
        "result": None,
        "steps": ["[MOCK: intermediate steps would be shown here.]"],
    })


#: name -> (handler, source label, reliability tier, cacheable, rate limit/min)
#: Tiers follow spec Section 9.1. Internal/derived tools (memory, report,
#: fact-checker, calculator) get Tier 2 as a placeholder: when wired for
#: real their tier is computed from the tiers of their inputs.
_TOOL_TABLE: dict[str, tuple[Handler, str, int, bool, int]] = {
    "sec_filing_search": (sec_filing_search, "SEC EDGAR (mock)", 1, True, 60),
    "web_search": (web_search, "Web search (mock)", 4, True, 20),
    "earnings_transcript": (earnings_transcript, "Earnings transcript (mock)", 3, True, 30),
    "financial_data_api": (financial_data_api, "yfinance (mock)", 2, True, 30),
    "news_sentiment": (news_sentiment, "News sentiment, local scoring (mock)", 4, True, 30),
    "vector_db_search": (vector_db_search, "Long-term memory / Chroma (mock)", 2, True, 120),
    "vector_db_store": (vector_db_store, "Long-term memory / Chroma (mock)", 2, False, 120),
    "company_profile": (company_profile, "yfinance profile (mock)", 2, True, 30),
    "peer_comparison": (peer_comparison, "Peer metrics via yfinance (mock)", 2, True, 20),
    "report_generator": (report_generator, "Local report templating (mock)", 2, True, 60),
    "fact_checker": (fact_checker, "Cross-source fact check (mock)", 2, True, 30),
    "calculation_engine": (calculation_engine, "Local calculation (mock)", 2, True, 120),
}


def build_default_registry() -> ToolRegistry:
    """A registry with all twelve tools registered (stub handlers).

    Schemas are loaded from ``tools/schemas/*.json`` so the JSON files -
    not this module - are the single source of truth for the contract.
    """
    schemas = load_schemas()
    registry = ToolRegistry()
    for name, (handler, source, tier, cacheable, rate_limit) in _TOOL_TABLE.items():
        schema = schemas[name]
        registry.register(ToolDefinition(
            name=name,
            description=schema["description"],
            parameters=schema["parameters"],
            handler=handler,
            source=source,
            reliability_tier=tier,
            mock=True,
            cacheable=cacheable,
            rate_limit=rate_limit,
        ))
    return registry
