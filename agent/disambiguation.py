"""Disambiguation (Day 9, spec Section 4; Challenge 6).

For an ambiguous query the brief's approach is: identify the most
likely interpretation, document the assumptions explicitly, record
the clarifying questions a human requester would have been asked, and
proceed with a *focused* analysis instead of refusing or answering
everything vaguely. Transparency about assumptions is scored in
Challenge 6, so the assumptions are part of the deliverable: they
travel in the plan, the trace and the report itself.

Rules here are deliberately narrow and readable:

* A known vague segment ("the banks", "tech companies", ...) maps to
  a small, named, assumed entity set. Assumed entities are flagged
  ``assumed=True`` everywhere downstream — they are a stated scope
  choice, never presented as companies the user named.
* Scope defaults (geography, period, focus) are stated as
  assumptions with the alternatives that were considered and set
  aside, so a reviewer can see what the answer does *not* cover.
* A precise query is not "disambiguated": the result says no
  assumptions were needed, which is itself useful evidence.
* If nothing can be resolved at all, the module still proceeds
  (memory + news + web on the raw theme) but says plainly that the
  scope could not be focused — it never invents a segment.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from agent.query_analyzer import Entity, QueryAnalysis, analyze_query

#: Vague segment wording -> (segment label, assumed entities, focus).
#: Entity sets are small on purpose: a focused answer about four named
#: banks beats a vague answer about "banks in general".
SEGMENT_SCOPES: dict[str, tuple[str, list[tuple[str, str]], str]] = {
    "banks": (
        "large US banks (money-centre banks)",
        [("JPMorgan Chase & Co.", "JPM"),
         ("Bank of America Corporation", "BAC"),
         ("Wells Fargo & Company", "WFC"),
         ("Citigroup Inc.", "C")],
        "earnings, profitability and credit quality"),
    "tech": (
        "large US technology companies",
        [("Microsoft Corporation", "MSFT"), ("Apple Inc.", "AAPL"),
         ("Alphabet Inc.", "GOOGL"), ("NVIDIA Corporation", "NVDA")],
        "revenue growth, margins and recent developments"),
    "technology": (
        "large US technology companies",
        [("Microsoft Corporation", "MSFT"), ("Apple Inc.", "AAPL"),
         ("Alphabet Inc.", "GOOGL"), ("NVIDIA Corporation", "NVDA")],
        "revenue growth, margins and recent developments"),
    "pharma": (
        "large pharmaceutical companies",
        [("Eli Lilly and Company", "LLY"), ("Pfizer Inc.", "PFE"),
         ("Johnson & Johnson", "JNJ"), ("Merck & Co., Inc.", "MRK")],
        "revenue growth, margins and pipeline/regulatory risk"),
    "energy": (
        "large integrated energy companies",
        [("Exxon Mobil Corporation", "XOM"),
         ("Chevron Corporation", "CVX"),
         ("ConocoPhillips", "COP")],
        "earnings, cash flow and commodity-price sensitivity"),
    "retail": (
        "large US retail companies",
        [("Walmart Inc.", "WMT"), ("Costco Wholesale Corporation", "COST"),
         ("Target Corporation", "TGT"),
         ("The Home Depot, Inc.", "HD")],
        "revenue growth, margins and consumer demand"),
}


@dataclass
class Disambiguation:
    """The chosen interpretation of a query, assumptions on the record."""

    original_query: str
    interpretation: str
    assumed_entities: list[Entity] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    clarifying_questions: list[str] = field(default_factory=list)
    alternatives_considered: list[str] = field(default_factory=list)
    scope: dict[str, str] = field(default_factory=dict)
    confidence: float = 1.0
    needed: bool = False

    @property
    def assumed_tickers(self) -> list[str]:
        return [e.ticker for e in self.assumed_entities]

    def render_markdown(self) -> str:
        lines = ["## Interpretation, scope and assumptions (disambiguation)", ""]
        if not self.needed:
            lines.append(
                "The query named its subject precisely, so no "
                "disambiguation assumptions were needed.")
            return "\n".join(lines)
        lines.append(f"Original query: \"{self.original_query}\"")
        lines.append("")
        lines.append(f"**Interpreted as:** {self.interpretation}")
        lines.append("")
        lines.append("Assumptions made (stated, not hidden):")
        lines += [f"- {item}" for item in self.assumptions]
        if self.alternatives_considered:
            lines += ["", "Alternatives considered and set aside:"]
            lines += [f"- {item}" for item in self.alternatives_considered]
        if self.clarifying_questions:
            lines += ["", "Clarifying questions that would have been "
                          "asked a human requester:"]
            lines += [f"- {item}" for item in self.clarifying_questions]
        lines += ["", f"Confidence in this interpretation: "
                      f"{self.confidence:.2f}. If the intended scope "
                      "was different, the findings below cover only "
                      "the scope stated above."]
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_query": self.original_query,
            "interpretation": self.interpretation,
            "needed": self.needed,
            "assumed_entities": [e.to_dict()
                                 for e in self.assumed_entities],
            "assumptions": list(self.assumptions),
            "clarifying_questions": list(self.clarifying_questions),
            "alternatives_considered": list(self.alternatives_considered),
            "scope": dict(self.scope),
            "confidence": self.confidence,
        }


def disambiguate(analysis: QueryAnalysis) -> Disambiguation:
    """Choose and document an interpretation for an analysed query."""
    query = analysis.query
    if not analysis.is_ambiguous and analysis.entities:
        return Disambiguation(
            original_query=query,
            interpretation=query,
            assumptions=[],
            scope={"entities": ", ".join(analysis.tickers)},
            confidence=0.95, needed=False)

    lowered = query.lower()
    for keyword, (segment, entities, focus) in SEGMENT_SCOPES.items():
        # Whole-word match (optional plural/agent suffix), never a
        # substring: Day 14, "biotech companies" matched "tech" and
        # silently assumed Microsoft/Apple/Alphabet/NVIDIA.
        variants = {
            "banks": r"banks?",
            "tech": r"tech(?:nology|nologies)?",
            "technology": r"technolog(?:y|ies)",
            "pharma": r"pharma(?:ceuticals?)?",
            "energy": r"energ(?:y|ies)",
            "retail": r"retail(?:ers?|s)?",
        }
        if not re.search(rf"\b(?:{variants[keyword]})\b", lowered):
            continue
        assumed = [Entity(name=name, ticker=ticker, mention=keyword,
                          assumed=True,
                          note="assumed scope member, not named "
                               "in the query")
                   for name, ticker in entities]
        tickers = ", ".join(e.ticker for e in assumed)
        return Disambiguation(
            original_query=query,
            interpretation=(
                f"How are the {segment} ({tickers}) doing in the "
                f"most recent reported period, focusing on {focus}, "
                "with recent news coverage as context?"),
            assumed_entities=assumed,
            assumptions=[
                f"\"{keyword}\" is interpreted as {segment}: "
                f"{tickers}. These companies were not named in the "
                "query; they are the stated scope of this answer.",
                "Geography: United States (SEC filers), because the "
                "agent's Tier 1 sources are SEC filings; non-US "
                "institutions are out of scope for this run.",
                "Period: the most recent reported annual period in "
                "the filings retrieved, plus news coverage from the "
                "last 30 days. No quarter was named in the query, "
                "so no quarter is guessed.",
                f"Focus: {focus} — the standard first questions for "
                "this segment — rather than every possible topic.",
                "Assumed companies are compared on the same metrics; "
                "where a metric does not apply to this segment "
                "(for example gross margin for banks) it is reported "
                "as not applicable, not estimated.",
            ],
            clarifying_questions=[
                "Which banks/companies did you mean — large US "
                "banks, regional banks, or banks in another country?",
                "Which period: the latest quarter, the latest year, "
                "or a longer trend?",
                "What focus: earnings, credit quality/loan losses, "
                "share prices, or regulation?",
            ] if keyword == "banks" else [
                f"Which companies in this segment did you mean?",
                "Which period: the latest quarter, the latest year, "
                "or a longer trend?",
                f"What focus: {focus}, or something else?",
            ],
            alternatives_considered=[
                "All listed companies in the segment worldwide — "
                "set aside: too broad for a focused, evidence-backed "
                "answer, and outside the Tier 1 source set.",
                "Regional/smaller institutions — set aside: the "
                "unqualified wording most likely means the large, "
                "widely followed names; stated here so it can be "
                "corrected.",
                "Refusing until clarified — set aside: the brief "
                "asks for a focused analysis with stated assumptions.",
            ],
            scope={"segment": segment, "geography": "United States",
                   "period": "most recent reported annual period "
                             "+ last 30 days of coverage",
                   "focus": focus, "entities": tickers},
            confidence=0.6, needed=True)

    if analysis.entities:
        # Named company, but something else is missing (e.g. period).
        return Disambiguation(
            original_query=query,
            interpretation=query,
            assumptions=[
                "The named companies are taken as stated: "
                + ", ".join(analysis.tickers) + ".",
                "Missing parameters (" +
                (", ".join(analysis.missing_parameters) or "none") +
                ") default to the most recent reported period; no "
                "specific quarter or figure is guessed.",
            ],
            clarifying_questions=[
                "Which period should the analysis cover?",
                "Is there a specific focus (earnings, risk, "
                "valuation) beyond a general profile?",
            ],
            scope={"entities": ", ".join(analysis.tickers),
                   "period": "most recent reported period"},
            confidence=0.75, needed=True)

    return Disambiguation(
        original_query=query,
        interpretation=(
            f"A thematic scan of \"{query}\" from prior research in "
            "memory, recent news sentiment and web search. No "
            "company scope could be resolved, so none is invented."),
        assumptions=[
            "No company, ticker or known segment could be resolved "
            "from the query, so the scope could not be focused to "
            "named companies; this is disclosed rather than papered "
            "over with a guessed segment.",
            "Period: recent coverage (last 30 days) unless the "
            "query states otherwise.",
        ],
        clarifying_questions=[
            "Which companies or segment did you mean?",
            "Which period and which focus (earnings, credit "
            "quality, growth, valuation)?",
        ],
        alternatives_considered=[
            "Guessing a segment from the wording — set aside: an "
            "invented scope would make every finding answer a "
            "question nobody asked.",
        ],
        scope={"segment": "unresolved (thematic scan)",
               "period": "last 30 days of coverage"},
        confidence=0.35, needed=True)


def analyze_and_disambiguate(
        query: str) -> tuple[QueryAnalysis, Disambiguation]:
    """Convenience: analyse, then disambiguate, in one call."""
    analysis = analyze_query(query)
    return analysis, disambiguate(analysis)
