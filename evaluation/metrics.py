"""Evaluation framework (Day 9, spec Section 11): 22 metrics.

Five categories from the brief — factual accuracy (FA-1..5),
completeness (CO-1..4), analytical depth (AD-1..4), coherence and
structure (CS-1..4), agent behaviour (AB-1..5) — computed per run
from the run's own artefacts: plan, trace, tool envelopes, synthesis
output and report markdown.

Honesty rules for scoring, because a metric can lie as easily as a
report can:

* A metric that cannot be computed from the artefacts (no
  fact-checks were run, no tool error occurred to recover from, no
  latency was recorded) is reported as ``value=None`` — *not
  scored* — with the reason. It is never silently counted as a pass
  or a zero, and category averages exclude it.
* Metrics the spec itself says need judgement (CS-1..4, AB-3, and
  the exact forms of FA-1/FA-5) are computed here as *labelled
  automated proxies* — checklists and traceability checks over the
  artefacts — and the method string says so. A rubric judge pass
  plus human reading remains the deciding assessment.
* AB-4 uses the corrected formula from spec Section 11 /
  ERROR_LOG Error 1: ``memory_hits / total_external_api_calls``.
  The brief's printed formula (multiplication) cannot produce the
  stated ratio target and would reward ignoring memory.
* Mock envelopes never count as evidence, citations or useful calls.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

#: tool -> source type, for CO-2 diversity.
SOURCE_TYPES = {
    "sec_filing_search": "SEC filing",
    "financial_data_api": "structured financials",
    "company_profile": "company profile",
    "peer_comparison": "peer matrix",
    "earnings_transcript": "earnings transcript",
    "news_sentiment": "news sentiment",
    "web_search": "web search",
    "vector_db_search": "long-term memory",
    "vector_db_store": "long-term memory",
    "calculation_engine": "original calculation",
    "fact_checker": "fact-check",
    "report_generator": "report assembly",
}
#: Tools that make no external API call (local computation/memory).
_LOCAL_TOOLS = {"vector_db_search", "vector_db_store",
                "calculation_engine", "report_generator"}

_TEMPLATE_BY_TYPE = {
    "comparison": "comparative_analysis",
    "sector": "comparative_analysis",
    "earnings_analysis": "earnings_analysis",
    "risk_assessment": "risk_assessment",
    "company_profile": "company_profile",
}

_NUMBER_RE = re.compile(
    r"(?<![\w-])\$?(\d[\d,]*(?:\.\d+)?)\s*(bn|billion|trillion|m|%|x)?\b")
_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


@dataclass
class MetricResult:
    """One metric: value, target, verdict, method and evidence."""

    metric_id: str
    category: str
    name: str
    value: float | None
    target: str
    passed: bool | None
    method: str
    evidence: str
    score: float | None = None  # normalised 0..1 for averaging

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.metric_id, "category": self.category,
                "name": self.name, "value": self.value,
                "target": self.target, "passed": self.passed,
                "score": self.score, "method": self.method,
                "evidence": self.evidence}


@dataclass
class EvaluationReport:
    """All 22 metrics for one run, with category and overall scores."""

    label: str
    metrics: list[MetricResult] = field(default_factory=list)

    def category_scores(self) -> dict[str, float | None]:
        scores: dict[str, float | None] = {}
        for category in ("FA", "CO", "AD", "CS", "AB"):
            values = [m.score for m in self.metrics
                      if m.category == category and m.score is not None]
            scores[category] = (sum(values) / len(values)
                                if values else None)
        return scores

    @property
    def overall(self) -> float | None:
        """Mean of category means (equal weight per category)."""
        values = [v for v in self.category_scores().values()
                  if v is not None]
        return sum(values) / len(values) if values else None

    @property
    def scored_count(self) -> int:
        return sum(1 for m in self.metrics if m.value is not None)

    @property
    def passed_count(self) -> int:
        return sum(1 for m in self.metrics if m.passed)

    def get(self, metric_id: str) -> MetricResult:
        for metric in self.metrics:
            if metric.metric_id == metric_id:
                return metric
        raise KeyError(metric_id)

    def to_dict(self) -> dict[str, Any]:
        return {"label": self.label,
                "overall": self.overall,
                "category_scores": self.category_scores(),
                "scored": self.scored_count,
                "passed": self.passed_count,
                "metrics": [m.to_dict() for m in self.metrics]}

    def render_markdown(self) -> str:
        lines = [f"### {self.label}", ""]
        overall = self.overall
        lines.append(
            f"Overall (mean of category means, scored metrics only): "
            f"**{overall:.3f}**" if overall is not None else
            "Overall: not scored (no computable metrics)")
        lines.append(f"Metrics scored: {self.scored_count}/22; "
                     f"targets met: {self.passed_count}.")
        lines += ["", "| ID | Metric | Value | Target | Verdict | "
                      "Evidence |", "|---|---|---|---|---|---|"]
        for m in self.metrics:
            value = "n/a" if m.value is None else f"{m.value:.3g}"
            verdict = ("not scored" if m.passed is None
                       else "pass" if m.passed else "below target")
            lines.append(f"| {m.metric_id} | {m.name} | {value} | "
                         f"{m.target} | {verdict} | {m.evidence} |")
        lines += ["", "Methods (proxies are labelled as proxies):", ""]
        for m in self.metrics:
            lines.append(f"- {m.metric_id}: {m.method}")
        return "\n".join(lines)


# ----------------------------------------------------------------------
# Artefact extraction (accepts a ResearchResult or its dict form)
# ----------------------------------------------------------------------

def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _plan_dict(result: Any) -> dict[str, Any]:
    plan = _get(result, "plan", {}) or {}
    if isinstance(plan, dict):
        return plan
    return plan.to_dict() if hasattr(plan, "to_dict") else {}


def _numbers_in(text: str) -> list[tuple[float, str]]:
    """Numeric tokens worth traceability-checking (dates excluded)."""
    text = _DATE_RE.sub(" ", text or "")
    out = []
    for match in _NUMBER_RE.finditer(text):
        raw, suffix = match.group(1), match.group(2) or ""
        try:
            value = float(raw.replace(",", ""))
        except ValueError:
            continue
        if not suffix and 1900 <= value <= 2100 and value == int(value):
            continue  # a year, not a claim
        if not suffix and value <= 12 and value == int(value):
            continue  # counts, list numbers, section numbers
        out.append((value, suffix))
    return out


def _payload_numbers(envelopes: list[dict]) -> list[float]:
    values: list[float] = []

    def walk(node: Any) -> None:
        if isinstance(node, bool):
            return
        if isinstance(node, (int, float)):
            values.append(float(node))
        elif isinstance(node, str):
            # Numbers inside retrieved text (filing quotes,
            # headlines, snippets) are traceable to that evidence.
            for value, suffix in _numbers_in(node):
                values.append(value)
                if suffix in ("bn", "billion"):
                    values.append(value * 1e9)
                elif suffix == "%":
                    values.append(value / 100.0)
        elif isinstance(node, dict):
            for item in node.values():
                walk(item)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    for envelope in envelopes:
        if envelope.get("error") is None and not envelope.get("mock"):
            walk(envelope.get("data"))
    return values


def _traceable(value: float, suffix: str, payload: list[float]) -> bool:
    """True if a report number matches a payload number, scale-aware."""
    candidates = [value]
    if suffix in ("bn", "billion"):
        candidates += [value * 1e9]
    elif suffix == "trillion":
        candidates += [value * 1e12]
    elif suffix == "m":
        candidates += [value * 1e6]
    elif suffix == "%":
        candidates += [value / 100.0]
    for candidate in candidates:
        for known in payload:
            if known == 0:
                if candidate == 0:
                    return True
                continue
            if abs(candidate - known) / abs(known) <= 0.01:
                return True
    return False


def _section(report: str, keywords: tuple[str, ...]) -> str:
    """Markdown section whose heading contains a keyword, or ''."""
    parts = re.split(r"(?m)^(#{1,3}\s+.*)$", report or "")
    for index in range(1, len(parts) - 1, 2):
        heading = parts[index].lower()
        if any(keyword in heading for keyword in keywords):
            return parts[index] + parts[index + 1]
    return ""


# ----------------------------------------------------------------------
# The 22 metrics
# ----------------------------------------------------------------------

def evaluate_run(result: Any, *, label: str = "run",
                 report_markdown: str | None = None,
                 extra_observations: list[dict] | None = None,
                 latency_seconds: float | None = None,
                 template: str | None = None,
                 risk_universe: list[str] | None = None,
                 synthesis_override: dict | None = None,
                 ) -> EvaluationReport:
    """Score one research run on all 22 metrics (spec Section 11)."""
    plan = _plan_dict(result)
    steps = plan.get("steps", [])
    tickers = plan.get("tickers", [])
    query_type = plan.get("query_type", "")
    envelopes = list(_get(result, "observations", []) or [])
    envelopes += list(extra_observations or [])
    synthesis = synthesis_override or _get(result, "synthesis") or {}
    recoveries = list(_get(result, "recoveries", []) or [])
    report = report_markdown or _get(result, "report_markdown") or ""
    if latency_seconds is None:
        latency_seconds = _get(result, "latency_seconds")
    template = template or _TEMPLATE_BY_TYPE.get(
        query_type, "full_research_report")

    live_ok = [e for e in envelopes
               if e.get("error") is None and not e.get("mock")]
    failed = [e for e in envelopes if e.get("error") is not None]
    metrics: list[MetricResult] = []

    def add(metric_id, name, value, target, passed, method, evidence,
            score=None):
        if score is None and value is not None:
            score = max(0.0, min(1.0, value))
        metrics.append(MetricResult(
            metric_id=metric_id, category=metric_id.split("-")[0],
            name=name, value=value, target=target, passed=passed,
            method=method, evidence=evidence, score=score))

    # ---- Factual accuracy -------------------------------------------
    checks = [e["data"] for e in live_ok
              if e["tool"] == "fact_checker" and isinstance(e.get("data"), dict)]
    decided = [c for c in checks
               if c.get("verdict") in ("supported", "contradicted")]
    if decided:
        supported = sum(1 for c in decided
                        if c["verdict"] == "supported")
        value = supported / len(decided)
        add("FA-1", "Numerical accuracy rate", value, ">0.98",
            value > 0.98,
            "Proxy: fact_checker verdicts on numerical claims "
            "(supported / decided). Exact FA-1 needs every claim "
            "checked against its authoritative source.",
            f"{supported}/{len(decided)} fact-checked claims supported "
            f"({len(checks)} checks run)")
    else:
        add("FA-1", "Numerical accuracy rate", None, ">0.98", None,
            "Proxy: fact_checker verdicts; none decided in this run.",
            "no decided fact-checks in this run — not scored")

    sources_section = _section(report, ("sources",))
    source_lines = [line for line in sources_section.splitlines()
                    if re.match(r"\s*\d+\.\s+", line)]
    if source_lines:
        tools_cited = {e["tool"] for e in live_ok}
        matched = sum(1 for line in source_lines
                      if any(tool in line for tool in tools_cited))
        value = matched / len(source_lines)
        add("FA-2", "Citation accuracy", value, "1.00", value == 1.0,
            "Proxy: numbered source lines that name a tool which "
            "actually returned live evidence in this run. Whether "
            "each citation supports its sentence needs reading.",
            f"{matched}/{len(source_lines)} cited sources trace to a "
            "live envelope")
    else:
        add("FA-2", "Citation accuracy", None, "1.00", None,
            "Proxy over the numbered Sources list.",
            "no numbered Sources list in the report — not scored")

    period_ends = set()
    for envelope in live_ok:
        data = envelope.get("data") or {}
        for statement in data.get("statements", []) or []:
            if statement.get("period_end"):
                period_ends.add(statement["period_end"])
    if period_ends and report:
        present = sum(1 for end in period_ends if end in report)
        value = present / len(period_ends)
        add("FA-3", "Temporal accuracy", value, "1.00", value == 1.0,
            "Proxy: retrieved statement period-ends that are stated "
            "in the report, so figures carry their period.",
            f"{present}/{len(period_ends)} period-ends stated")
    else:
        add("FA-3", "Temporal accuracy", None, "1.00", None,
            "Proxy over retrieved statement period-ends.",
            "no dated statements retrieved — not scored")

    if tickers and report:
        present = [t for t in tickers if t in report]
        value = len(present) / len(tickers)
        add("FA-4", "Entity accuracy", value, "1.00", value == 1.0,
            "Proxy: planned tickers named in the report. Assumed "
            "scope entities are labelled as assumed in the report, "
            "not counted as user-named.",
            f"{len(present)}/{len(tickers)} tickers named "
            f"({', '.join(tickers)})")
    else:
        add("FA-4", "Entity accuracy", None, "1.00", None,
            "Proxy over planned tickers.",
            "no tickers in plan or no report — not scored")

    report_numbers = _numbers_in(report)
    payload_numbers = _payload_numbers(envelopes)
    # Run-artefact numbers stated in the report (ambiguity score,
    # interpretation confidence, plan/tool-call counts) trace to
    # the plan, not to a tool payload.
    analysis = plan.get("analysis") or {}
    disambiguation = plan.get("disambiguation") or {}
    for artefact in (analysis.get("ambiguity_score"),
                     disambiguation.get("confidence"),
                     len(steps), len(envelopes),
                     _get(result, "tool_calls_used")):
        if isinstance(artefact, (int, float)):
            payload_numbers.append(float(artefact))
    for reason in analysis.get("ambiguity_reasons", []) or []:
        payload_numbers += [v for v, _ in _numbers_in(reason)]
    # Synthesis calculations are derived from payloads with inputs
    # shown; their results count as traceable.
    for calc in synthesis.get("calculations", []) or []:
        for key in ("result", "value"):
            if isinstance(calc.get(key), (int, float)):
                payload_numbers.append(float(calc[key]))
        for key in ("result", "inputs", "description"):
            if isinstance(calc.get(key), str):
                payload_numbers += [v for v, _ in
                                    _numbers_in(calc[key])]
    if report_numbers and payload_numbers:
        untraced = [(v, s) for v, s in report_numbers
                    if not _traceable(v, s, payload_numbers)]
        rate = len(untraced) / len(report_numbers)
        add("FA-5", "Hallucination rate (untraceable numbers)", rate,
            "<0.02", rate < 0.02,
            "Proxy: report numeric tokens (years/counts excluded) "
            "with no scale-aware match in retrieved payloads "
            "(including numbers inside retrieved text) or "
            "synthesis calculations, over all such tokens. This "
            "catches numbers absent from the evidence entirely; "
            "it cannot catch a real number attributed to the "
            "wrong company or period — a human pass decides.",
            f"{len(untraced)}/{len(report_numbers)} numeric tokens "
            "untraceable by this check",
            score=1.0 - rate)
    else:
        add("FA-5", "Hallucination rate (untraceable numbers)", None,
            "<0.02", None,
            "Proxy: numeric-token traceability vs payloads.",
            "no report numbers or no payload numbers — not scored")

    # ---- Completeness -------------------------------------------------
    report_envs = [e["data"] for e in live_ok
                   if e["tool"] == "report_generator"
                   and isinstance(e.get("data"), dict)]
    report_env = report_envs[-1] if report_envs else None
    if report_env and report_env.get("completeness") is not None:
        value = float(report_env["completeness"])
        add("CO-1", "Section coverage", value, "1.00", value == 1.0,
            "report_generator checklist coverage for the template.",
            f"covered {report_env.get('covered_sections')}; "
            f"missing {report_env.get('missing_sections')}")
    elif report:
        from tools.report import TEMPLATES
        checklist = TEMPLATES.get(template, [])
        headings = " ".join(re.findall(r"(?m)^#{1,3}\s+(.*)$",
                                       report)).lower()
        covered = [label_ for label_, keywords in checklist
                   if any(k in headings for k in keywords)]
        value = len(covered) / len(checklist) if checklist else None
        add("CO-1", "Section coverage", value, "1.00",
            value == 1.0 if value is not None else None,
            f"Template checklist ({template}) matched against "
            "report headings.",
            f"{len(covered)}/{len(checklist)} expected sections")
    else:
        add("CO-1", "Section coverage", None, "1.00", None,
            "Template checklist coverage.", "no report — not scored")

    source_types = {SOURCE_TYPES.get(e["tool"], e["tool"])
                    for e in live_ok}
    add("CO-2", "Data-source diversity", float(len(source_types)),
        ">=4 types", len(source_types) >= 4,
        "Distinct source types among successful live envelopes.",
        ", ".join(sorted(source_types)) or "none",
        score=min(len(source_types) / 4, 1.0))

    years = {end[:4] for end in period_ends}
    if years:
        add("CO-3", "Temporal coverage", float(len(years)),
            ">=3 years", len(years) >= 3,
            "Distinct statement period years retrieved.",
            f"years: {', '.join(sorted(years))}",
            score=min(len(years) / 3, 1.0))
    else:
        add("CO-3", "Temporal coverage", None, ">=3 years", None,
            "Distinct statement period years retrieved.",
            "no dated statements — not scored")

    if risk_universe:
        hits = [r for r in risk_universe
                if r.lower() in report.lower()]
        value = len(hits) / len(risk_universe)
        add("CO-4", "Risk-factor coverage", value, ">=0.80",
            value >= 0.80,
            "Share of the supplied material-risk universe (from "
            "the 10-K) named in the report.",
            f"{len(hits)}/{len(risk_universe)} risks covered")
    elif _section(report, ("risk",)):
        themes = ("financial", "operational", "regulatory",
                  "competitive")
        lowered_report = report.lower()
        start = lowered_report.find("risk")
        end = lowered_report.find("## outlook", start)
        risk_text = lowered_report[start:end if end != -1 else None]
        hits = [t for t in themes if t in risk_text]
        value = len(hits) / len(themes)
        add("CO-4", "Risk-factor coverage", value, ">=0.80",
            value >= 0.80,
            "Proxy (no 10-K risk universe supplied): the four "
            "brief risk themes named in the risk section. Exact "
            "CO-4 needs the filing's material-risk list.",
            f"themes present: {', '.join(hits) or 'none'}")
    else:
        add("CO-4", "Risk-factor coverage", None, ">=0.80", None,
            "Risk themes / supplied risk universe.",
            "no risk section in report — not scored")

    # ---- Analytical depth ---------------------------------------------
    findings = synthesis.get("findings", []) or []
    words = len(report.split())
    if findings and words:
        pages = max(words / 500.0, 0.1)
        value = len(findings) / pages
        add("AD-1", "Insight density (findings/page)", value, ">=3",
            value >= 3,
            "Synthesis findings per ~500-word page. Whether each "
            "finding is non-obvious needs reading.",
            f"{len(findings)} findings over {words} words",
            score=min(value / 3, 1.0))
    else:
        add("AD-1", "Insight density (findings/page)", None, ">=3",
            None, "Synthesis findings per page.",
            "no synthesis findings or no report — not scored")

    cross = synthesis.get("cross_source_points",
                          synthesis.get("cross_source_synthesis_points"))
    if cross is None and findings:
        cross = sum(1 for f in findings
                    if len(f.get("sources", []) or []) >= 2)
    if cross is not None:
        add("AD-2", "Cross-source synthesis instances", float(cross),
            ">=5", cross >= 5,
            "Synthesis cross-source points (findings drawing on "
            "two or more source types).",
            f"{cross} cross-source points",
            score=min(cross / 5, 1.0))
    else:
        add("AD-2", "Cross-source synthesis instances", None, ">=5",
            None, "Synthesis cross-source points.",
            "no synthesis output — not scored")

    calculations = len(synthesis.get("calculations", []) or [])
    calculations += sum(1 for e in live_ok
                        if e["tool"] == "calculation_engine")
    if synthesis or calculations:
        add("AD-3", "Quantitative reasoning (original calculations)",
            float(calculations), ">=10", calculations >= 10,
            "Synthesis calculations (inputs shown) plus "
            "calculation_engine calls.",
            f"{calculations} original calculations",
            score=min(calculations / 10, 1.0))
    else:
        add("AD-3", "Quantitative reasoning (original calculations)",
            None, ">=10", None, "Count of original calculations.",
            "no synthesis output — not scored")

    outlook = _section(report, ("outlook", "conclusion"))
    forward_markers = ("scenario", "what would change", "watch",
                       "going forward", "outlook")
    forward = sum(1 for marker in forward_markers
                  if marker in report.lower())
    if report:
        add("AD-4", "Forward-looking analysis sections",
            float(forward), ">=2", forward >= 2,
            "Proxy: forward-looking markers (outlook/scenario/"
            "what-would-change/watch) in the report; labelling as "
            "analysis rather than fact needs reading.",
            f"markers present: {forward}; outlook section "
            f"{'present' if outlook else 'absent'}",
            score=min(forward / 2, 1.0))
    else:
        add("AD-4", "Forward-looking analysis sections", None,
            ">=2", None, "Forward-looking markers.",
            "no report — not scored")

    # ---- Coherence and structure (labelled proxies) -------------------
    if report:
        headings = re.findall(r"(?m)^(#{1,3}\s+.*)$", report)
        lowered = report.lower()
        flow_checks = {
            "executive summary early": (
                "executive summary" in lowered[:len(report) // 3]
                or "interpretation" in lowered[:len(report) // 3]),
            "conclusion/outlook present": bool(outlook),
            "sources near the end": (
                "## sources" in lowered
                and lowered.rfind("## sources") > len(report) * 0.6),
            "gaps disclosed": "data gaps" in lowered
                or "assumptions" in lowered,
        }
        value = sum(flow_checks.values()) / len(flow_checks)
        add("CS-1", "Logical flow", value, "rubric pass",
            value >= 0.75,
            "Proxy checklist (summary early, conclusion present, "
            "sources at end, gaps disclosed). The deciding CS-1 "
            "assessment is a rubric judge pass plus reading.",
            "; ".join(f"{k}: {'yes' if v else 'no'}"
                      for k, v in flow_checks.items()))

        resolutions = synthesis.get("resolutions", []) or []
        unresolved = sum(1 for r in resolutions
                         if r.get("status") == "unresolved")
        if synthesis:
            denominator = max(len(resolutions), 1)
            value = 1.0 - unresolved / denominator
            add("CS-2", "Internal consistency", value,
                "zero self-contradictions", unresolved == 0,
                "Proxy: unresolved conflict resolutions over all "
                "resolutions. Prose self-contradiction needs "
                "reading.",
                f"{unresolved} unresolved of {len(resolutions)} "
                "resolutions")
        else:
            add("CS-2", "Internal consistency", None,
                "zero self-contradictions", None,
                "Proxy over conflict resolutions.",
                "no synthesis output — not scored")

        summary = _section(report, ("executive summary",))
        summary_numbers = _numbers_in(summary)
        if summary_numbers:
            body_numbers = {(v, s) for v, s in
                            _numbers_in(report.replace(summary, "", 1))}
            faithful = sum(1 for item in summary_numbers
                           if item in body_numbers
                           or _traceable(item[0], item[1],
                                         payload_numbers))
            value = faithful / len(summary_numbers)
            add("CS-3", "Executive-summary fidelity", value,
                "summary supported by body", value >= 0.8,
                "Proxy: summary numbers that also appear in the "
                "body or trace to payloads.",
                f"{faithful}/{len(summary_numbers)} summary "
                "numbers supported")
        else:
            add("CS-3", "Executive-summary fidelity", None,
                "summary supported by body", None,
                "Proxy over summary numbers.",
                "no executive summary with numbers — not scored")

        format_checks = {
            "title heading": bool(re.search(r"(?m)^#\s+", report)),
            "at least 3 section headings": len(
                [h for h in headings if h.startswith("## ")]) >= 3,
            "sources section": "## sources" in lowered,
            "disclaimer": "not investment advice" in lowered,
        }
        value = sum(format_checks.values()) / len(format_checks)
        add("CS-4", "Professional formatting", value,
            "template-conformant", value >= 0.75,
            "Proxy checklist (title, sections, sources, "
            "disclaimer). Visual quality needs reading.",
            "; ".join(f"{k}: {'yes' if v else 'no'}"
                      for k, v in format_checks.items()))
    else:
        for metric_id, name in (("CS-1", "Logical flow"),
                                ("CS-2", "Internal consistency"),
                                ("CS-3", "Executive-summary fidelity"),
                                ("CS-4", "Professional formatting")):
            add(metric_id, name, None, "rubric pass", None,
                "Labelled proxy checklist.", "no report — not scored")

    # ---- Agent behaviour ----------------------------------------------
    total_calls = len(envelopes)
    if total_calls:
        cited_tools = {e["tool"] for e in live_ok
                       if e["tool"] in report}
        useful = sum(1 for e in live_ok
                     if not report or e["tool"] in cited_tools)
        value = useful / total_calls
        add("AB-1", "Tool efficiency (useful/total calls)", value,
            ">=0.70", value >= 0.70,
            "Successful live calls whose tool is cited in the "
            "report, over all calls (retries and failures count "
            "against efficiency).",
            f"{useful} useful of {total_calls} calls "
            f"({len(failed)} failed)")
    else:
        add("AB-1", "Tool efficiency (useful/total calls)", None,
            ">=0.70", None, "Useful over total calls.",
            "no tool calls recorded — not scored")

    failed_steps = sum(1 for s in steps if s.get("status") == "failed")
    error_events = len(recoveries) + failed_steps
    if not error_events and failed:
        add("AB-2", "Error-recovery rate", 0.0, ">=0.90", False,
            "Fallback recoveries over error events.",
            f"{len(failed)} failed calls, none recovered")
    elif error_events:
        value = len(recoveries) / error_events
        add("AB-2", "Error-recovery rate", value, ">=0.90",
            value >= 0.90,
            "Fallback recoveries over recoveries plus steps that "
            "failed outright.",
            f"{len(recoveries)} recovered, {failed_steps} failed")
    else:
        add("AB-2", "Error-recovery rate", None, ">=0.90", None,
            "Recoveries over error events.",
            "no tool errors in this run — recovery not exercised, "
            "not scored as a pass")

    if steps:
        tools_planned = [s.get("tool") for s in steps]
        plan_checks = {
            "memory checked first": bool(tools_planned)
                and tools_planned[0] == "vector_db_search",
            "report planned last": bool(tools_planned)
                and tools_planned[-1] == "report_generator",
            "every step states expected output": all(
                s.get("expected_output") for s in steps),
            "assumptions stated when scope assumed": bool(
                plan.get("assumptions"))
                or not plan.get("assumed_tickers"),
            "high-tier before web": (
                "web_search" not in tools_planned
                or "sec_filing_search" not in tools_planned
                or tools_planned.index("sec_filing_search")
                < tools_planned.index("web_search")),
        }
        value = sum(plan_checks.values()) / len(plan_checks)
        add("AB-3", "Planning quality", value, "rubric pass",
            value >= 0.8,
            "Proxy checklist over the logged plan (memory first, "
            "report last, expected outputs, assumptions, tier "
            "order). Deciding assessment is rubric + reading.",
            "; ".join(f"{k}: {'yes' if v else 'no'}"
                      for k, v in plan_checks.items()))
    else:
        add("AB-3", "Planning quality", None, "rubric pass", None,
            "Proxy checklist over the logged plan.",
            "no plan recorded — not scored")

    memory_hits = sum(
        (e.get("data") or {}).get("memory_hits", 0)
        for e in live_ok if e["tool"] == "vector_db_search")
    external_calls = sum(1 for e in envelopes
                         if e["tool"] not in _LOCAL_TOOLS)
    if external_calls:
        value = memory_hits / external_calls
        add("AB-4", "Memory utilisation", value, ">=0.30",
            value >= 0.30,
            "Corrected formula (spec Section 11, ERROR_LOG "
            "Error 1): memory_hits / total_external_api_calls. "
            "Local tools (memory, calculator, report) are not "
            "external calls.",
            f"{memory_hits} memory hits / {external_calls} "
            "external calls")
    else:
        add("AB-4", "Memory utilisation", None, ">=0.30", None,
            "memory_hits / total_external_api_calls (corrected).",
            "no external calls — not scored")

    if latency_seconds is not None:
        value = float(latency_seconds)
        add("AB-5", "Latency (seconds)", value, "<300",
            value < 300,
            "Wall-clock seconds for the agent run as recorded by "
            "the runner (live network time included).",
            f"{value:.1f}s",
            score=1.0 if value <= 300 else 300.0 / value)
    else:
        add("AB-5", "Latency (seconds)", None, "<300", None,
            "Recorded wall-clock run time.",
            "latency not recorded for this run — not scored")

    return EvaluationReport(label=label, metrics=metrics)


def benchmark_coverage(report: str, reference: str) -> dict[str, Any]:
    """Key-point coverage of a report vs a reference summary.

    Reference bullets (``- `` lines) are the key points; a point is
    covered when at least half its content words appear in the
    report. This is a recall proxy for benchmark comparison, not a
    correctness judgement.
    """
    points = [line[2:].strip() for line in reference.splitlines()
              if line.strip().startswith("- ")]
    lowered = (report or "").lower()
    covered = []
    for point in points:
        words = [w for w in re.findall(r"[a-z0-9.]+", point.lower())
                 if len(w) > 3]
        if not words:
            continue
        hits = sum(1 for w in set(words) if w in lowered)
        if hits / len(set(words)) >= 0.5:
            covered.append(point)
    return {"key_points": len(points), "covered": len(covered),
            "coverage": (len(covered) / len(points)) if points else None,
            "covered_points": covered,
            "method": "reference-bullet content-word recall >=50% "
                      "(proxy, not a correctness judgement)"}
