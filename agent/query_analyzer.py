"""Query analysis (Day 9, spec Section 4).

Every query is classified *before* planning: type, entities resolved
to canonical tickers, complexity, an ambiguity score with the reasons
behind it, missing parameters, and temporal sensitivity. The planner
then plans against the analysis instead of re-guessing from the raw
sentence, and the disambiguation module (``agent/disambiguation.py``)
decides what to assume when the score is high.

Honesty rules, same as the rest of ARA-1:

* Only companies in the explicit lexicon below (or bare uppercase
  tickers in the query) resolve to a ticker. An unknown company name
  is reported as unresolved, never guessed into a symbol.
* Ambiguity is scored from stated signals (no entity, vague scope
  words, missing period/geography/focus, unresolved pronouns, short
  query, share-class/common-word entities) and every point of score
  carries a human-readable reason, so a reviewer can disagree with a
  specific signal instead of trusting a black-box number.
* ``Google`` resolves to GOOGL with the GOOG share-class ambiguity
  noted on the entity, exactly as spec Section 4 asks.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

#: Company name (lowercase mention) -> (canonical name, ticker, note).
#: Deliberately small and explicit; extend by editing this table.
ENTITY_LEXICON: dict[str, tuple[str, str, str]] = {
    "microsoft": ("Microsoft Corporation", "MSFT", ""),
    "apple": ("Apple Inc.", "AAPL",
              "'apple' is also a common word; treated as the company "
              "because the query is a financial-research request"),
    "tesla": ("Tesla, Inc.", "TSLA", ""),
    "nvidia": ("NVIDIA Corporation", "NVDA", ""),
    "amazon": ("Amazon.com, Inc.", "AMZN",
               "AWS is a segment of Amazon, not a listed company"),
    "aws": ("Amazon Web Services (Amazon segment)", "AMZN",
            "segment, not a listed company; parent AMZN used and labelled"),
    "google": ("Alphabet Inc. (Google)", "GOOGL",
               "GOOGL chosen; GOOG is the other listed share class"),
    "alphabet": ("Alphabet Inc.", "GOOGL",
                 "GOOGL chosen; GOOG is the other listed share class"),
    "azure": ("Microsoft Azure (Microsoft segment)", "MSFT",
              "segment, not a listed company; parent MSFT used and labelled"),
    "google cloud": ("Google Cloud (Alphabet segment)", "GOOGL",
                     "segment, not a listed company; parent GOOGL used"),
    "gcp": ("Google Cloud Platform (Alphabet segment)", "GOOGL",
            "segment, not a listed company; parent GOOGL used"),
    "meta": ("Meta Platforms, Inc.", "META",
             "'meta' is also a common word; treated as the company"),
    "palantir": ("Palantir Technologies Inc.", "PLTR", ""),
    "netflix": ("Netflix, Inc.", "NFLX", ""),
    "amd": ("Advanced Micro Devices, Inc.", "AMD", ""),
    "intel": ("Intel Corporation", "INTC", ""),
    "jpmorgan": ("JPMorgan Chase & Co.", "JPM", ""),
    "jpmorgan chase": ("JPMorgan Chase & Co.", "JPM", ""),
    "goldman sachs": ("The Goldman Sachs Group, Inc.", "GS", ""),
    "bank of america": ("Bank of America Corporation", "BAC", ""),
    "wells fargo": ("Wells Fargo & Company", "WFC", ""),
    "citigroup": ("Citigroup Inc.", "C", ""),
    "citibank": ("Citibank (Citigroup)", "C", "subsidiary; parent C used"),
    "morgan stanley": ("Morgan Stanley", "MS", ""),
}

#: Words that look like tickers but are ordinary English / query terms.
NOT_TICKERS = {
    "AI", "CEO", "CFO", "EPS", "GDP", "IPO", "SEC", "USA", "USD",
    "Q1", "Q2", "Q3", "Q4", "10K", "10Q", "AWS", "GCP", "API",
    # Geography, not companies (Day 14: "US retail" resolved to a
    # ticker "US" and suppressed disambiguation entirely).
    "US", "UK", "EU",
}

#: Single letters that are ordinary English (pronoun "I", article
#: "A") far more often than tickers. They count as tickers only in
#: explicit parenthesised form - "Agilent (A)" - never bare
#: (Day 14: "Should I invest in it?" resolved to ticker "I").
_ENGLISH_SINGLE_LETTERS = {"I", "A"}

# Order matters: "Apple earnings vs consensus" is an earnings query,
# not a comparison, so earnings/risk win over the generic "vs".
_QUERY_TYPES = (
    ("earnings_analysis",
     ("earnings", "quarterly results", "beat", "miss", "consensus")),
    ("risk_assessment", ("risk", "risks", "threat", "downside")),
    ("investigative",
     ("contradict", "struggling", "why is", "investigate")),
    ("full_investment_report",
     ("investment report", "full report", "should i invest",
      "buy or sell", "investment case")),
    ("comparison", ("compare", "comparison", "versus", " vs ", " vs.",
                    "peer")),
    ("sector", ("sector", "industry", "banks", "themes", "trend",
                "researched companies", "across companies")),
)

_VAGUE_TERMS = ("happening", "things", "stuff", "going on", "the banks",
                "the market", "companies", "some", "anything")
_RECENT_TERMS = ("latest", "recent", "today", "now", "happening",
                 "current", "this week", "this quarter")
_PERIOD_TERMS = ("quarter", "q1", "q2", "q3", "q4", "year", "annual",
                 "2023", "2024", "2025", "2026", "2027", "last year",
                 "year to date", "ytd")
_GEOGRAPHY_TERMS = ("us ", "u.s.", "usa", "america", "europe", "uk",
                    "britain", "pakistan", "india", "china", "global",
                    "worldwide")
_FOCUS_TERMS = ("earnings", "revenue", "growth", "margin", "credit",
                "risk", "valuation", "profit", "cash", "debt",
                "dividend", "share price", "stock")
_PRONOUNS = ("it", "they", "them", "its", "their")

#: Ambiguity at/above this needs explicit disambiguation assumptions.
AMBIGUITY_THRESHOLD = 0.4


@dataclass
class Entity:
    """One company resolved from the query (or assumed, if flagged)."""

    name: str
    ticker: str
    mention: str = ""
    assumed: bool = False
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "ticker": self.ticker,
                "mention": self.mention, "assumed": self.assumed,
                "note": self.note}


@dataclass
class QueryAnalysis:
    """The analyser's verdict on one query, reasons included."""

    query: str
    query_type: str
    entities: list[Entity] = field(default_factory=list)
    ambiguity_score: float = 0.0
    ambiguity_reasons: list[str] = field(default_factory=list)
    missing_parameters: list[str] = field(default_factory=list)
    temporal_sensitivity: str = "low"  # low | medium | high
    date_interpretation: str = ""
    complexity: str = "low"  # low | medium | high

    @property
    def tickers(self) -> list[str]:
        """Explicitly mentioned tickers only (assumed ones excluded)."""
        return [e.ticker for e in self.entities if not e.assumed]

    @property
    def is_ambiguous(self) -> bool:
        return self.ambiguity_score >= AMBIGUITY_THRESHOLD

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "query_type": self.query_type,
            "entities": [e.to_dict() for e in self.entities],
            "tickers": self.tickers,
            "ambiguity_score": round(self.ambiguity_score, 3),
            "ambiguity_reasons": list(self.ambiguity_reasons),
            "missing_parameters": list(self.missing_parameters),
            "temporal_sensitivity": self.temporal_sensitivity,
            "date_interpretation": self.date_interpretation,
            "complexity": self.complexity,
            "is_ambiguous": self.is_ambiguous,
        }


def _find_entities(query: str) -> list[Entity]:
    found: list[tuple[int, Entity]] = []
    lowered = query.lower()
    # Longest mention first so "google cloud" wins over "google" and
    # "jpmorgan chase" over "jpmorgan" at the same position.
    for mention in sorted(ENTITY_LEXICON, key=len, reverse=True):
        index = lowered.find(mention)
        if index == -1:
            continue
        name, ticker, note = ENTITY_LEXICON[mention]
        if any(e.ticker == ticker for _, e in found):
            continue
        found.append((index, Entity(name=name, ticker=ticker,
                                    mention=mention, note=note)))
    for match in re.finditer(r"\b[A-Z]{1,5}\b", query):
        token = match.group(0)
        if token in NOT_TICKERS:
            continue
        if token in _ENGLISH_SINGLE_LETTERS \
                and f"({token})" not in query:
            continue
        if any(e.ticker == token for _, e in found):
            continue
        found.append((match.start(), Entity(
            name=token, ticker=token, mention=token,
            note="bare ticker token in the query; taken as stated")))
    return [entity for _, entity in sorted(found, key=lambda p: p[0])]


def classify_query(query: str, tickers: list[str]) -> str:
    """Coarse query type (spec Section 4), by keyword."""
    lowered = f" {query.lower()} "
    for query_type, keywords in _QUERY_TYPES:
        if any(keyword in lowered for keyword in keywords):
            return query_type
    if len(tickers) > 1:
        return "comparison"
    if tickers:
        return "company_profile"
    return "sector"


def analyze_query(query: str) -> QueryAnalysis:
    """Classify one query and score how ambiguous it is, with reasons."""
    query = (query or "").strip()
    entities = _find_entities(query)
    tickers = [e.ticker for e in entities]
    query_type = classify_query(query, tickers)
    lowered = f" {query.lower()} "

    score = 0.0
    reasons: list[str] = []
    missing: list[str] = []

    def add(points: float, reason: str) -> None:
        nonlocal score
        score += points
        reasons.append(f"+{points:.2f} {reason}")

    if not entities:
        add(0.35, "no company or ticker could be resolved from the query")
        missing.append("entities/segment")
    vague = [t for t in _VAGUE_TERMS if t in lowered]
    if vague:
        add(0.15, f"vague scope wording: {', '.join(repr(v) for v in vague)}")
    if not any(t in lowered for t in _PERIOD_TERMS):
        if query_type in ("sector", "earnings_analysis", "investigative"):
            add(0.15, "no time period stated")
            missing.append("time period")
    if query_type == "sector" and not any(
            t in lowered for t in _GEOGRAPHY_TERMS):
        add(0.10, "no geography stated for a sector question")
        missing.append("geography")
    if query_type == "sector" and not any(
            t in lowered for t in _FOCUS_TERMS):
        add(0.15, "no analytical focus stated (earnings, credit, "
                  "growth, valuation, ...)")
        missing.append("analytical focus")
    # Word boundaries, not padded substrings: "invest in it?" ends
    # the pronoun with punctuation (Day 14).
    if not entities and any(
            re.search(rf"\b{p}\b", lowered) for p in _PRONOUNS):
        add(0.20, "pronoun with no named antecedent")
    if len(query.split()) <= 5:
        add(0.10, "very short query (five words or fewer)")
    noted = [e for e in entities if e.note]
    if noted:
        add(0.05, "entity resolution carried a note: "
                  + "; ".join(f"{e.ticker} ({e.note})" for e in noted))

    if any(t in lowered for t in _RECENT_TERMS):
        temporal = "high"
        date_note = ("present-tense/recent wording: interpreted as the "
                     "most recent reported period and recent coverage "
                     "as of the run date")
    elif query_type == "earnings_analysis":
        temporal = "medium"
        date_note = ("earnings question: interpreted as the most "
                     "recent reported quarter unless a period is named")
    else:
        temporal = "low"
        date_note = ("no recency wording: interpreted over the most "
                     "recent annual filings available at run time")

    if len(entities) >= 3 or query_type in ("sector",
                                            "full_investment_report"):
        complexity = "high"
    elif len(entities) == 2 or query_type in ("comparison",
                                              "investigative"):
        complexity = "medium"
    else:
        complexity = "low"

    return QueryAnalysis(
        query=query, query_type=query_type, entities=entities,
        ambiguity_score=min(1.0, score), ambiguity_reasons=reasons,
        missing_parameters=missing, temporal_sensitivity=temporal,
        date_interpretation=date_note, complexity=complexity)
