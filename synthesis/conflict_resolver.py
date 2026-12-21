"""Conflict resolution between sources (Day 8, spec Section 9.2).

When two sources give different values for the same data point, the
resolver applies the brief's protocol in order:

1. **Identify** the conflict precisely: same metric, same company,
   same period? A claim is a :class:`Claim` — metric, ticker, value,
   period end, tier, source, filed date.
2. **Temporal differences.** Different period ends are not a
   conflict; they are different facts. Dates are normalised before
   any judgement.
3. **Restatements.** Same period, both Tier 1, different values:
   the later-filed figure supersedes the earlier one, and the
   report says so.
4. **Tier assessment.** If the conflict survives steps 2–3, the
   higher-tier (lower-numbered) source wins. Tier 4/5 material can
   never outvote a filing.
5. **Quantitative triangulation.** For important numbers, a third
   independent source is sought: two of three agreeing (within
   tolerance) gives high confidence; three disagreeing means the
   report presents the range and explains likely reasons.
6. **Document.** Every resolution returns a :class:`Resolution`
   with the protocol step that decided it and a human-readable
   explanation for the methodology section. A conflict resolved
   silently is indistinguishable from one never noticed.

Agreement tolerance is 2% relative (the fact-checker's Tier 1 match
band, Day 7), configurable per call. Nothing here averages two
disagreeing numbers into a third, invented one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: Relative difference within which two values count as agreeing.
AGREEMENT_TOLERANCE = 0.02

#: Corrected source-reliability hierarchy (spec Section 9.1; the
#: brief's reversed Tier 4/5 ordering is logged in ERROR_LOG.md).
TIER_LABELS = {
    1: "SEC filing (legally mandated, audited)",
    2: "structured financial data / local computation on cited inputs",
    3: "earnings call transcript (management commentary)",
    4: "major news / web coverage",
    5: "social media / anonymous forums (signal only, never evidence)",
}

#: Confidence weight per tier, used by the synthesis engine. This is
#: configuration, not hidden logic: change it here and every report
#: that cites a confidence score changes audibly with it.
TIER_WEIGHTS = {1: 1.0, 2: 0.85, 3: 0.7, 4: 0.45, 5: 0.15}


@dataclass
class Claim:
    """One sourced value for one metric of one company."""

    metric: str
    ticker: str
    value: float
    period_end: str | None = None  # ISO date, e.g. "2025-12-31"
    tier: int = 4
    source: str = ""
    filed_at: str | None = None  # ISO date the source was filed/published
    mock: bool = False

    def describe(self) -> str:
        period = f" for period ended {self.period_end}" if self.period_end else ""
        filed = f", filed {self.filed_at}" if self.filed_at else ""
        mock = " [MOCK - do not cite]" if self.mock else ""
        return (f"{self.ticker} {self.metric} = {self.value:,.4g}{period} "
                f"(tier {self.tier}: {self.source or 'unnamed source'}"
                f"{filed}){mock}")


@dataclass
class Resolution:
    """Outcome of resolving a set of claims about one data point."""

    metric: str
    ticker: str
    status: str  # agreed | temporal_difference | restatement |
    #              tier_decided | triangulated | unresolved_range |
    #              single_source | no_claims
    value: float | None  # chosen value, None when unresolved/none
    period_end: str | None
    confidence: float  # 0..1, from tier weight and agreement
    explanation: str
    claims: list[Claim] = field(default_factory=list)
    value_range: tuple[float, float] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric": self.metric, "ticker": self.ticker,
            "status": self.status, "value": self.value,
            "period_end": self.period_end,
            "confidence": round(self.confidence, 3),
            "explanation": self.explanation,
            "value_range": list(self.value_range) if self.value_range else None,
            "claims": [claim.describe() for claim in self.claims],
        }


def _agree(a: float, b: float, tolerance: float) -> bool:
    scale = max(abs(a), abs(b))
    if scale == 0:
        return a == b
    return abs(a - b) / scale <= tolerance


def _confidence(claim: Claim, agreeing_sources: int) -> float:
    """Tier weight, lifted slightly by independent agreement.

    A lone Tier 1 figure is 0.9 (filings can still be restated);
    agreement from a second independent source closes most of the
    remaining gap. Mock claims earn no confidence at all.
    """
    if claim.mock:
        return 0.0
    base = TIER_WEIGHTS.get(claim.tier, 0.3)
    if claim.tier == 1 and agreeing_sources < 2:
        base = 0.9
    bonus = 0.05 * max(0, agreeing_sources - 1)
    return min(0.95, base + bonus)  # never certain


def resolve_claims(claims: list[Claim],
                   tolerance: float = AGREEMENT_TOLERANCE) -> Resolution:
    """Resolve competing claims about one metric (protocol steps 1–6)."""
    if not claims:
        return Resolution("", "", "no_claims", None, None, 0.0,
                          "No sourced claims were gathered for this "
                          "data point; it is a disclosed gap.")
    metric, ticker = claims[0].metric, claims[0].ticker
    # Mock evidence never decides anything (Day 4 honesty rule).
    real = [c for c in claims if not c.mock]
    if not real:
        return Resolution(
            metric, ticker, "no_claims", None, None, 0.0,
            "Only mock claims exist for this data point; mock data "
            "is never cited, so this is a disclosed gap.",
            claims=list(claims))
    claims = real

    if len(claims) == 1:
        claim = claims[0]
        return Resolution(
            metric, ticker, "single_source", claim.value,
            claim.period_end, _confidence(claim, 1),
            f"Single source: {claim.describe()}. No independent "
            "confirmation was gathered, so confidence rests on the "
            f"tier alone ({TIER_LABELS.get(claim.tier, 'unknown tier')}).",
            claims=list(claims))

    # Step 2: temporal differences. Group by period; the most recent
    # period is the current fact, older ones are history, not rivals.
    periods = sorted({c.period_end for c in claims if c.period_end})
    if len(periods) > 1:
        latest = periods[-1]
        current = [c for c in claims if c.period_end == latest]
        older = [c for c in claims if c.period_end != latest]
        inner = resolve_claims(current, tolerance)
        inner.status = ("temporal_difference"
                        if inner.status in ("agreed", "single_source")
                        else inner.status)
        inner.explanation = (
            "Apparent conflict is temporal: "
            + "; ".join(c.describe() for c in older)
            + f" describe earlier period(s), while the current "
              f"period ended {latest}. Different periods are "
              "different facts, not a disagreement. "
            + inner.explanation)
        inner.claims = list(claims)
        return inner

    period_end = periods[0] if periods else None

    # Agreement: every claim within tolerance of the best-tier claim.
    ranked = sorted(claims, key=lambda c: (c.tier, c.filed_at or ""))
    best = ranked[0]
    if all(_agree(best.value, c.value, tolerance) for c in claims):
        return Resolution(
            metric, ticker, "agreed", best.value, period_end,
            _confidence(best, len(claims)),
            f"{len(claims)} source(s) agree within "
            f"{tolerance:.0%}: " + "; ".join(c.describe() for c in claims)
            + f". The tier {best.tier} value is used.",
            claims=list(claims))

    # Step 3: restatement — same period, Tier 1 disagreement, the
    # later filing supersedes.
    tier1 = [c for c in claims if c.tier == 1 and c.filed_at]
    if len(tier1) >= 2 and not all(
            _agree(tier1[0].value, c.value, tolerance) for c in tier1):
        newest = max(tier1, key=lambda c: c.filed_at or "")
        superseded = [c for c in tier1 if c is not newest]
        return Resolution(
            metric, ticker, "restatement", newest.value, period_end,
            _confidence(newest, 1),
            "Tier 1 sources disagree for the same period, which "
            "indicates a restatement: "
            + "; ".join(c.describe() for c in superseded)
            + f" superseded by the later filing: {newest.describe()}. "
              "The newer filing wins and the superseded figure is "
              "not used.",
            claims=list(claims))

    # Step 5 (before plain tier rule when a third source exists):
    # triangulation — a value corroborated by an independent source
    # beats an uncorroborated one, unless a Tier 1 claim stands
    # against both (filings outvote coverage).
    if len(claims) >= 3:
        for candidate in ranked:
            supporters = [c for c in claims
                          if _agree(candidate.value, c.value, tolerance)]
            if len(supporters) >= 2:
                dissenters = [c for c in claims if c not in supporters]
                if any(c.tier == 1 for c in dissenters) and candidate.tier > 1:
                    break  # fall through to the tier rule
                return Resolution(
                    metric, ticker, "triangulated", candidate.value,
                    period_end,
                    _confidence(candidate, len(supporters)),
                    f"Triangulation: {len(supporters)} of "
                    f"{len(claims)} independent sources agree within "
                    f"{tolerance:.0%} on {candidate.value:,.4g} ("
                    + "; ".join(c.describe() for c in supporters)
                    + "); dissenting: "
                    + "; ".join(c.describe() for c in dissenters)
                    + ". The corroborated value is used; the dissent "
                      "is documented, not hidden.",
                    claims=list(claims))
        values = [c.value for c in claims]
        return Resolution(
            metric, ticker, "unresolved_range", None, period_end,
            0.3,
            f"{len(claims)} sources disagree beyond {tolerance:.0%} "
            "with no corroborated pair and no tier/restatement rule "
            "to settle it: "
            + "; ".join(c.describe() for c in claims)
            + f". The report presents the range "
              f"{min(values):,.4g}–{max(values):,.4g} and does not "
              "pick or average a value.",
            claims=list(claims),
            value_range=(min(values), max(values)))

    # Step 4: tier assessment — two claims, higher tier wins.
    winner, loser = ranked[0], ranked[1]
    if winner.tier == loser.tier:
        values = [winner.value, loser.value]
        return Resolution(
            metric, ticker, "unresolved_range", None, period_end, 0.3,
            "Two same-tier sources disagree and no third source was "
            "gathered to triangulate: "
            + "; ".join(c.describe() for c in claims)
            + f". The report presents the range "
              f"{min(values):,.4g}–{max(values):,.4g}.",
            claims=list(claims),
            value_range=(min(values), max(values)))
    return Resolution(
        metric, ticker, "tier_decided", winner.value, period_end,
        _confidence(winner, 1),
        f"Conflict for the same period: {loser.describe()} vs "
        f"{winner.describe()}. Same metric, same period, no "
        "restatement pattern, so the higher-reliability tier wins "
        f"(tier {winner.tier}: {TIER_LABELS.get(winner.tier, '')} "
        f"over tier {loser.tier}: {TIER_LABELS.get(loser.tier, '')}). "
        "The losing figure is documented here, not silently dropped.",
        claims=list(claims))
