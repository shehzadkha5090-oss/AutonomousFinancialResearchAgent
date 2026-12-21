"""Evaluation package (Day 9, spec Section 11).

``metrics`` computes the brief's 22 metrics per run from the run's
own artefacts; ``dashboard`` renders scored runs side by side.
Unscorable metrics are reported as not scored with the reason —
never silently passed or zeroed.
"""

from evaluation.dashboard import render_dashboard
from evaluation.metrics import (
    EvaluationReport,
    MetricResult,
    benchmark_coverage,
    evaluate_run,
)

__all__ = [
    "EvaluationReport",
    "MetricResult",
    "benchmark_coverage",
    "evaluate_run",
    "render_dashboard",
]
