"""Report generator (Day 7) - real templating, no invented facts.

The schema is explicit: "Use LAST, after evidence is gathered and
checked... Do NOT use it to generate facts - every section passed in
must already be sourced." So this handler's real job is assembly with
discipline:

* Each template has an expected section checklist (spec Section 11,
  completeness metrics CO-1..CO-4). Sections supplied by the caller
  are matched to the checklist by heading keywords; missing expected
  sections are listed in ``missing_sections`` and disclosed in the
  markdown as gaps - never filled with plausible prose.
* Numeric claims are counted; if sections contain numbers but no
  sources were supplied, the payload carries a warning and the
  markdown says so. Unsourced numbers must not quietly enter a report.
* Sources are rendered as a numbered citation list, de-duplicated,
  in the order supplied.
* A disclaimer and a generation note close every report.

Day 8 synthesis will write the section *content*; this tool only
formats and audits what it is given.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

#: template -> [(checklist label, heading keywords)] in report order.
TEMPLATES: dict[str, list[tuple[str, tuple[str, ...]]]] = {
    "company_profile": [
        ("Company overview", ("overview", "what", "business", "profile")),
        ("Financial performance", ("financial", "performance", "revenue")),
        ("Balance sheet and cash flow", ("balance", "cash flow")),
        ("Recent developments", ("development", "news", "recent")),
        ("Risks", ("risk",)),
        ("Outlook", ("outlook", "conclusion", "summary")),
    ],
    "earnings_analysis": [
        ("Headline results", ("headline", "results", "quarter")),
        ("Year-on-year comparison", ("year-on-year", "comparison",
                                     "versus", "vs")),
        ("Margins and profitability", ("margin", "profitab")),
        ("Management commentary", ("management", "commentary",
                                   "transcript", "guidance")),
        ("News tone", ("news", "sentiment", "tone")),
        ("Outlook", ("outlook", "conclusion", "summary")),
    ],
    "risk_assessment": [
        ("Financial risks", ("financial risk",)),
        ("Operational risks", ("operational",)),
        ("Regulatory risks", ("regulatory", "legal")),
        ("Competitive risks", ("competitive", "competition")),
        ("Mitigants and monitoring", ("mitigant", "monitor",
                                      "conclusion", "summary")),
    ],
    "comparative_analysis": [
        ("Comparison scope and methodology", ("scope", "methodology",
                                              "method")),
        ("Peer metrics matrix", ("matrix", "metrics", "peer")),
        ("Rankings", ("ranking", "rank")),
        ("Segment comparison", ("segment", "cloud", "division")),
        ("Conclusion", ("conclusion", "summary", "verdict")),
    ],
    "full_research_report": [
        ("Executive summary", ("executive summary", "summary")),
        ("Company overview", ("overview", "business", "profile")),
        ("Financial performance", ("financial", "performance")),
        ("Risks", ("risk",)),
        ("Peer comparison", ("peer", "comparison")),
        ("Outlook and conclusion", ("outlook", "conclusion")),
    ],
}

_TITLES = {
    "company_profile": "Company Profile",
    "earnings_analysis": "Earnings Analysis",
    "risk_assessment": "Risk Assessment",
    "comparative_analysis": "Comparative Analysis",
    "full_research_report": "Full Research Report",
}

_NUMBER_RE = re.compile(r"\$?\d[\d,]*(?:\.\d+)?\s*(?:%|bn|m|trillion|billion)?")


def _heading_of(section: str) -> str:
    for line in section.splitlines():
        stripped = line.strip().lstrip("#").strip()
        if stripped:
            return stripped
    return ""


def report_generator(args: dict[str, Any]) -> dict[str, Any]:
    """Real ``report_generator`` handler (local templating + audit)."""
    template = args["template"]
    sections = [str(s).strip() for s in args["sections"] if str(s).strip()]
    if not sections:
        raise ValueError("report_generator needs at least one section")
    sources: list[str] = []
    for source in args.get("sources", []) or []:
        text = str(source).strip()
        if text and text not in sources:
            sources.append(text)

    checklist = TEMPLATES.get(template, [])
    headings = [_heading_of(s).lower() for s in sections]
    covered, missing = [], []
    for label, keywords in checklist:
        if any(any(k in heading for k in keywords) for heading in headings):
            covered.append(label)
        else:
            missing.append(label)

    numeric_claims = sum(len(_NUMBER_RE.findall(s)) for s in sections)
    warnings: list[str] = []
    if numeric_claims and not sources:
        warnings.append(
            f"Sections contain {numeric_claims} numeric claim(s) but no "
            "sources were supplied - unsourced numbers must not enter "
            "a report (schema rule); add citations or remove the figures.")
    if missing:
        warnings.append(
            "Expected section(s) not supplied: " + ", ".join(missing)
            + " - disclosed as gaps below, not filled in.")

    generated = datetime.now(timezone.utc).isoformat()
    lines = [f"# {_TITLES.get(template, 'Research Report')}", "",
             f"Generated {generated} by ARA-1 (template: {template}). "
             "Every figure below comes from the cited sources; gaps are "
             "disclosed, never filled with invented data.", ""]
    for section in sections:
        lines.append(section)
        lines.append("")
    if missing:
        lines.append("## Data gaps (disclosed, never invented)")
        lines.append("")
        for label in missing:
            lines.append(f"- Expected section not supplied: {label}.")
        lines.append("")
    lines.append("## Sources")
    lines.append("")
    if sources:
        for index, source in enumerate(sources, start=1):
            lines.append(f"{index}. {source}")
    else:
        lines.append("- (no sources supplied - see warning in payload)")
    lines.append("")
    lines.append("## Disclaimer")
    lines.append("")
    lines.append("Research exercise only - not investment advice.")
    markdown = "\n".join(lines) + "\n"

    return {
        "mock": False,
        "template": template,
        "markdown": markdown,
        "sections_supplied": len(sections),
        "covered_sections": covered,
        "missing_sections": missing,
        "completeness": (len(covered) / len(checklist)) if checklist else None,
        "numeric_claims": numeric_claims,
        "sources_cited": len(sources),
        "warnings": warnings,
        "generated_at": generated,
        "note": ("Assembled locally from caller-supplied sections; "
                 "this tool generates no facts of its own."),
    }
