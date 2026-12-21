"""Multi-source synthesis package (Day 8, spec Section 9).

``engine`` threads evidence into themed findings, checks sentiment
against facts, and derives original calculations with inputs shown.
``conflict_resolver`` applies the six-step conflict protocol
(temporal check, restatement, tier, triangulation, documentation)
under the corrected source-reliability hierarchy.
"""

from synthesis.conflict_resolver import (
    AGREEMENT_TOLERANCE,
    TIER_LABELS,
    TIER_WEIGHTS,
    Claim,
    Resolution,
    resolve_claims,
)
from synthesis.engine import Finding, SynthesisEngine, SynthesisResult

__all__ = [
    "AGREEMENT_TOLERANCE",
    "TIER_LABELS",
    "TIER_WEIGHTS",
    "Claim",
    "Finding",
    "Resolution",
    "SynthesisEngine",
    "SynthesisResult",
    "resolve_claims",
]
