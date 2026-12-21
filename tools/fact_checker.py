"""Fact checker (Day 7) - cross-reference a claim before it is cited.

Deterministic, tier-aware checking (spec Section 9):

1. Parse the claim for a company (known name or explicit ticker), a
   metric (revenue, net income, EPS, margins, growth...) and the
   claimed number(s) with their scale ($bn / $m / % / per-share).
2. **Tier 1 check first.** The metric's latest annual (and quarterly)
   filed values are pulled from EDGAR XBRL via
   ``FinancialDataClient``. A claimed figure matching a filed value
   within 2% (rounding in headlines) is *supported*; a figure for the
   same metric that matches no filed period and differs from the
   latest filed value by more than 10% is *contradicted*, with the
   filed value and period shown so a human can see if the claim was
   about a different period.
3. **Tier 4 corroboration.** Web search results are listed as
   evidence either way, but web snippets alone never upgrade a claim
   to "supported" - that is exactly the single-low-tier-source trap
   the schema warns about. Without a Tier 1 match the verdict stays
   *unverifiable* and confidence is low.

Opinions/forecasts with no checkable number return *unverifiable*
with the reason, per the schema's "do not use it for opinions".
"""

from __future__ import annotations

import re
from typing import Any

from tools.financial_data import FinancialDataClient
from tools.web_search import WebSearchClient

_KNOWN = {
    "microsoft": "MSFT", "apple": "AAPL", "tesla": "TSLA",
    "nvidia": "NVDA", "amazon": "AMZN", "google": "GOOGL",
    "alphabet": "GOOGL", "meta": "META", "palantir": "PLTR",
    "netflix": "NFLX", "amd": "AMD", "intel": "INTC",
    "jpmorgan": "JPM", "goldman sachs": "GS",
    "bank of america": "BAC", "wells fargo": "WFC",
}
_NOT_TICKERS = {"AI", "CEO", "CFO", "EPS", "GDP", "IPO", "SEC", "USA",
                "USD", "Q1", "Q2", "Q3", "Q4", "AWS", "GCP", "API"}

# metric keyword -> (income line item or ratio key, kind)
_METRICS = [
    ("revenue growth", "revenue_growth", "ratio"),
    ("gross margin", "gross_margin", "ratio"),
    ("operating margin", "operating_margin", "ratio"),
    ("net margin", "net_margin", "ratio"),
    ("net income", "net_income", "money"),
    ("operating income", "operating_income", "money"),
    ("gross profit", "gross_profit", "money"),
    ("revenue", "revenue", "money"),
    ("sales", "revenue", "money"),
    ("earnings per share", "eps_diluted", "per_share"),
    ("eps", "eps_diluted", "per_share"),
]

_NUMBER_RE = re.compile(
    r"\$?\s*(\d[\d,]*(?:\.\d+)?)\s*"
    r"(trillion|billion|bn|million|m|%|percent)?", re.I)
_SCALE = {"trillion": 1e12, "billion": 1e9, "bn": 1e9,
          "million": 1e6, "m": 1e6}


def parse_claim(claim: str) -> dict[str, Any]:
    lowered = claim.lower()
    ticker = None
    for name, symbol in _KNOWN.items():
        if name in lowered:
            ticker = symbol
            break
    if ticker is None:
        for match in re.finditer(r"\b[A-Z]{1,5}\b", claim):
            if match.group(0) not in _NOT_TICKERS:
                ticker = match.group(0)
                break
    metric = kind = None
    for keyword, key, metric_kind in _METRICS:
        if keyword in lowered:
            metric, kind = key, metric_kind
            break
    numbers = []
    for match in _NUMBER_RE.finditer(claim):
        raw = match.group(1).replace(",", "")
        try:
            value = float(raw)
        except ValueError:
            continue
        unit = (match.group(2) or "").lower()
        if unit in ("%", "percent"):
            numbers.append({"value": value / 100.0, "raw": match.group(0),
                            "kind": "percent"})
        elif unit in _SCALE:
            numbers.append({"value": value * _SCALE[unit],
                            "raw": match.group(0), "kind": "money"})
        elif value >= 1000 or "." in raw:
            numbers.append({"value": value, "raw": match.group(0),
                            "kind": "plain"})
        # bare small integers are usually years/quarters - skip them
    return {"ticker": ticker, "metric": metric, "metric_kind": kind,
            "numbers": numbers}


def _close(claimed: float, filed: float, tolerance: float) -> bool:
    if filed == 0:
        return claimed == 0
    return abs(claimed - filed) / abs(filed) <= tolerance


class FactChecker:
    """``fact_checker`` handler."""

    def __init__(self, financials: FinancialDataClient,
                 search: WebSearchClient):
        self._financials = financials
        self._search = search

    def _filed_values(self, ticker: str, metric: str,
                      kind: str) -> list[dict[str, Any]]:
        values = []
        statement_type = "ratios" if kind == "ratio" else "income_statement"
        for period in ("annual", "quarterly"):
            try:
                payload = self._financials.financial_data_api({
                    "ticker": ticker, "statement_type": statement_type,
                    "period": period, "years": 3})
            except Exception:
                continue
            for statement in payload.get("statements", []):
                value = statement.get("line_items", {}).get(metric)
                if value is not None:
                    values.append({
                        "value": value, "period": period,
                        "period_end": statement["period_end"],
                        "form": statement.get("form"),
                        "source_url": payload.get("source_url"),
                    })
        return values

    def fact_checker(self, args: dict[str, Any]) -> dict[str, Any]:
        claim = args["claim"]
        supplied_sources = list(args.get("sources", []) or [])
        parsed = parse_claim(claim)
        evidence: list[dict[str, Any]] = []
        gaps: list[str] = []
        verdict, confidence = "unverifiable", 0.2

        if not parsed["numbers"]:
            gaps.append("Claim contains no checkable number - opinions "
                        "and forecasts cannot be fact-checked "
                        "(schema rule).")
        elif not parsed["ticker"] or not parsed["metric"]:
            gaps.append(
                "Could not identify both a company and a metric in "
                "the claim, so no Tier 1 filed value can be compared. "
                f"Parsed: ticker={parsed['ticker']}, "
                f"metric={parsed['metric']}.")
        else:
            filed = self._filed_values(parsed["ticker"], parsed["metric"],
                                       parsed["metric_kind"])
            if not filed:
                gaps.append(
                    f"No filed {parsed['metric']} values found on "
                    f"EDGAR for {parsed['ticker']}.")
            for entry in filed[:6]:
                evidence.append({
                    "tier": 1, "source": "SEC EDGAR XBRL company facts",
                    "metric": parsed["metric"], "value": entry["value"],
                    "period": entry["period"],
                    "period_end": entry["period_end"],
                    "form": entry["form"], "url": entry["source_url"],
                })
            claimed_values = [n["value"] for n in parsed["numbers"]]
            match = next(
                (entry for entry in filed
                 for claimed in claimed_values
                 if _close(claimed, entry["value"], 0.02)), None)
            if match:
                verdict, confidence = "supported", 0.9
                evidence.insert(0, {
                    "tier": 1, "finding": (
                        f"Claimed figure matches filed "
                        f"{parsed['metric']} = {match['value']:,.6g} "
                        f"for period ended {match['period_end']} "
                        f"({match['period']}, Form {match['form']}) "
                        "within 2% (headline rounding)."),
                })
            elif filed:
                latest_annual = next(
                    (e for e in filed if e["period"] == "annual"),
                    filed[0])
                claimed = claimed_values[0]
                if not _close(claimed, latest_annual["value"], 0.10):
                    verdict, confidence = "contradicted", 0.75
                    evidence.insert(0, {
                        "tier": 1, "finding": (
                            f"Claimed {claimed:,.6g} matches no filed "
                            f"{parsed['metric']} period checked; latest "
                            f"annual filed value is "
                            f"{latest_annual['value']:,.6g} for period "
                            f"ended {latest_annual['period_end']}. If "
                            "the claim meant a different period, that "
                            "period must be stated before citing it."),
                    })
                else:
                    gaps.append(
                        "Claimed figure is within 10% of the latest "
                        "filed value but matches no filed period "
                        "within 2% - too loose to call supported.")

        # Tier 4 corroboration: listed, never decisive on its own.
        try:
            web = self._search.web_search(
                {"query": claim[:200], "num_results": 5})
            for result in web.get("results", [])[:5]:
                evidence.append({
                    "tier": 4, "source": result.get("title"),
                    "url": result.get("url"),
                    "snippet": result.get("snippet"),
                    "finding": ("Web snippet listed for context only; "
                                "Tier 4 alone cannot support a claim."),
                })
        except Exception as exc:
            gaps.append(f"Web corroboration unavailable: {exc}")

        return {
            "mock": False,
            "claim": claim,
            "parsed": parsed,
            "sources_checked": supplied_sources + [
                e.get("url") for e in evidence if e.get("url")],
            "verdict": verdict,
            "evidence": evidence,
            "confidence_score": confidence,
            "gaps": gaps,
            "note": ("Verdict rule: supported only on a Tier 1 EDGAR "
                     "match within 2%; contradicted when the claimed "
                     "figure matches no filed period and differs from "
                     "the latest annual value by >10%; otherwise "
                     "unverifiable. Web evidence is Tier 4 context."),
        }
