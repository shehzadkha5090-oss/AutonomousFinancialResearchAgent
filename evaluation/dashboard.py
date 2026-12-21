"""Evaluation dashboard (Day 9, spec Section 11).

Renders several scored runs side by side: category scores, overall,
and the full 22-metric table with ``n/a`` where a metric could not
be computed from that run's artefacts. ``n/a`` is shown, never
hidden — a dashboard that silently drops unscored metrics would
flatter the agent.
"""

from __future__ import annotations

from evaluation.metrics import EvaluationReport

_CATEGORIES = ("FA", "CO", "AD", "CS", "AB")
_CATEGORY_NAMES = {
    "FA": "Factual accuracy", "CO": "Completeness",
    "AD": "Analytical depth", "CS": "Coherence/structure",
    "AB": "Agent behaviour",
}


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def render_dashboard(reports: list[EvaluationReport],
                     title: str = "Evaluation dashboard") -> str:
    """Markdown dashboard comparing scored runs."""
    lines = [f"# {title}", ""]
    if not reports:
        lines.append("No scored runs yet.")
        return "\n".join(lines) + "\n"

    lines += ["## Category scores (0-1, scored metrics only)", "",
              "| Run | " + " | ".join(
                  f"{c} {_CATEGORY_NAMES[c]}" for c in _CATEGORIES)
              + " | Overall | Scored | Targets met |",
              "|---|" + "---|" * (len(_CATEGORIES) + 3)]
    for report in reports:
        scores = report.category_scores()
        lines.append(
            f"| {report.label} | "
            + " | ".join(_fmt(scores[c]) for c in _CATEGORIES)
            + f" | {_fmt(report.overall)} | "
              f"{report.scored_count}/22 | {report.passed_count} |")

    lines += ["", "## All 22 metrics by run", "",
              "| ID | Metric | Target | "
              + " | ".join(r.label for r in reports) + " |",
              "|---|---|---|" + "---|" * len(reports)]
    for index, metric in enumerate(reports[0].metrics):
        cells = []
        for report in reports:
            item = report.metrics[index]
            if item.value is None:
                cells.append("n/a")
            else:
                mark = ("pass" if item.passed else
                        "below" if item.passed is False else "")
                cells.append(f"{item.value:.3g} ({mark})")
        lines.append(f"| {metric.metric_id} | {metric.name} | "
                     f"{metric.target} | " + " | ".join(cells) + " |")

    lines += ["", "Reading this dashboard:", "",
              "- `n/a` means the metric could not be computed from "
              "that run's artefacts (for example no tool error "
              "occurred, so error recovery was not exercised). It "
              "is excluded from averages, never counted as a pass.",
              "- CS-1..4, AB-3 and the exact forms of FA-1/FA-5 are "
              "labelled automated proxies; the deciding assessment "
              "is a rubric judge pass plus human reading "
              "(spec Section 11).",
              "- AB-4 uses the corrected formula "
              "memory_hits / total_external_api_calls "
              "(ERROR_LOG Error 1).",
              "- Overall is the mean of the five category means, "
              "so each category weighs equally regardless of how "
              "many of its metrics were scorable.", ""]
    for report in reports:
        lines += [report.render_markdown(), ""]
    return "\n".join(lines) + "\n"
