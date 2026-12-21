"""Days 11-15 segment testing (Khurram's compressed schedule).

Each testing day runs the real agent (live registry, mock planner - no
API key) on several real problems from one segment, checks the result
mechanically (status, steps, citations, figures traceable to the
retrieved payloads, growth arithmetic, gaps disclosed), and writes
``results/testing_day<N>.md``. Fixes only during testing days - this
harness adds no agent features.

Usage:  python3 run_testing.py 11 [title-substring]
        (with a filter, only matching cases re-run - e.g. to verify
        a fix - and the report goes to results/testing_day<N>_rerun.md)
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

from agent import ResearchAgent, load_settings
from tools import build_live_registry

RESULTS_DIR = Path(__file__).parent / "results"

CASES: dict[int, dict] = {
    11: {
        "segment": "Technology companies",
        "cases": [
            ("Alphabet risk and profitability",
             "Analyse Alphabet (GOOGL) revenue growth, profitability "
             "and key risks", ["GOOGL"]),
            ("Meta earnings",
             "Analyse Meta Platforms (META) latest earnings, revenue "
             "growth and profitability", ["META"]),
            ("AMD vs Intel comparison",
             "Compare AMD (AMD) and Intel (INTC) on revenue growth, "
             "margins and competitive position", ["AMD", "INTC"]),
            ("Salesforce profile",
             "Give a company profile of Salesforce (CRM) with its "
             "financial performance and outlook", ["CRM"]),
            ("Shopify (foreign filer edge case)",
             "Analyse Shopify (SHOP) revenue growth, profitability "
             "and key risks", ["SHOP"]),
        ],
    },
}


def money_bn(value: float) -> str:
    return f"${abs(value) / 1e9:,.2f}bn"


def check_case(result, expected_tickers: list[str]) -> list[tuple[str, bool, str]]:
    """Mechanical checks; (name, passed, detail). No judgement calls."""
    checks: list[tuple[str, bool, str]] = []
    report = result.report_markdown or ""

    checks.append((
        "run completed (not budget-exhausted / crashed)",
        result.status in ("completed", "completed_with_gaps"),
        f"status={result.status}"))
    failed_steps = [s for s in result.plan.steps if s.status != "done"]
    checks.append((
        "every plan step done, or failure disclosed as a gap",
        not failed_steps or bool(result.gaps),
        f"{len(result.plan.steps) - len(failed_steps)}/"
        f"{len(result.plan.steps)} steps done; gaps={len(result.gaps)}"))
    checks.append((
        "report generated and substantive (>500 chars)",
        len(report) > 500, f"{len(report)} chars"))
    missing = [t for t in expected_tickers if t not in report]
    checks.append((
        "report names every expected ticker",
        not missing, f"missing={missing or 'none'}"))
    checks.append((
        "report cites sources by reliability tier",
        "tier" in report.lower(), "tier mentions present"
        if "tier" in report.lower() else "no tier citation found"))
    mock_obs = [o for o in result.observations if o.get("mock")]
    checks.append((
        "no mock payload used as evidence",
        not mock_obs, f"mock observations={len(mock_obs)}"))
    errored = [o for o in result.observations if o.get("error")]
    checks.append((
        "tool errors, if any, are disclosed (gaps or recoveries)",
        not errored or bool(result.gaps or result.recoveries),
        f"errored tools={[o['tool'] for o in errored] or 'none'}; "
        f"recoveries={len(result.recoveries)}"))

    # Figures traceable: latest annual revenue from the Tier 1 payload
    # must appear, formatted, in the report; YoY growth recomputed
    # from the statements must match a percentage in the report.
    for obs in result.observations:
        if obs["tool"] != "financial_data_api" or obs.get("error"):
            continue
        statements = (obs.get("data") or {}).get("statements") or []
        annual = [s for s in statements
                  if (s.get("line_items") or {}).get("revenue") is not None]
        annual.sort(key=lambda s: s.get("period_end") or "", reverse=True)
        if not annual:
            checks.append(("financial payload carries revenue figures",
                           False, "no statement with revenue"))
            continue
        latest = annual[0]
        revenue = latest["line_items"]["revenue"]
        checks.append((
            f"latest revenue ({money_bn(revenue)}, period ended "
            f"{latest.get('period_end')}) appears in report",
            money_bn(revenue) in report,
            "found" if money_bn(revenue) in report else "NOT in report"))
        if len(annual) > 1:
            prior = annual[1]["line_items"]["revenue"]
            growth = (revenue / prior - 1) * 100
            checks.append((
                f"recomputed YoY revenue growth {growth:.1f}% appears "
                "in report",
                f"{growth:.1f}%" in report,
                "found" if f"{growth:.1f}%" in report
                else "NOT in report"))
    return checks


def profile_notes(result) -> list[str]:
    notes = []
    for obs in result.observations:
        data = obs.get("data") or {}
        if obs["tool"] == "company_profile" and not obs.get("error"):
            notes.append(
                f"profile: {data.get('name')} ({data.get('ticker')}), "
                f"sector as derived from SIC: {data.get('sector')!r}"
                + (f" - {data['sector_note']}"
                   if data.get("sector_note") else ""))
        if obs["tool"] == "sec_filing_search" and not obs.get("error"):
            notes.append(
                f"filing: {data.get('filing_type')} filed "
                f"{data.get('filing_date')}, report date "
                f"{data.get('report_date')}")
        if obs["tool"] == "news_sentiment" and not obs.get("error"):
            notes.append(
                f"sentiment: {data.get('articles_found')} headlines, "
                f"overall={data.get('overall_sentiment')}")
    return notes


def main() -> int:
    day = int(sys.argv[1]) if len(sys.argv) > 1 else 11
    spec = CASES[day]
    title_filter = sys.argv[2] if len(sys.argv) > 2 else None
    cases = [c for c in spec["cases"]
             if title_filter is None or title_filter in c[0]]
    if not cases:
        print(f"no case title matches {title_filter!r}")
        return 2
    registry = build_live_registry()  # shared: in-memory cache, as in a session
    settings = load_settings()
    lines = [
        f"# Testing Day {day} - {spec['segment']}",
        "",
        f"Run {datetime.now(timezone.utc).isoformat()} by ARA-1 "
        "(live tools, deterministic mock planner, no API key). "
        "One shared registry across cases (in-memory tool cache, as in "
        "a real session); fresh agent, budget and circuit breaker per "
        "case. Checks are mechanical: status, steps, citations, "
        "figures traceable to retrieved payloads, recomputed growth "
        "arithmetic, gaps disclosed. Failures are recorded, not hidden.",
        "",
    ]
    total_checks = passed_checks = 0
    for title, query, tickers in cases:
        print(f"[{title}] {query}", flush=True)
        agent = ResearchAgent(registry, settings=settings)
        try:
            result = agent.run(query)
        except Exception as exc:  # a crash is a finding, record it
            lines += [f"## {title}", "", f"Query: \"{query}\"", "",
                      f"**CRASHED: {type(exc).__name__}: {exc}**", ""]
            total_checks += 1
            print(f"  CRASHED {exc}", flush=True)
            continue
        checks = check_case(result, tickers)
        total_checks += len(checks)
        passed_checks += sum(1 for _, ok, _ in checks if ok)
        lines += [
            f"## {title}",
            "",
            f"Query: \"{query}\"",
            "",
            f"Status **{result.status}**, query type "
            f"`{result.plan.query_type}`, tickers {result.plan.tickers}, "
            f"{result.tool_calls_used} tool calls, "
            f"{result.latency_seconds:.1f}s, "
            f"{len(result.gaps)} disclosed gaps, "
            f"{len(result.recoveries)} recoveries.",
            "",
            "| Check | Result | Detail |",
            "|---|---|---|",
        ]
        for name, ok, detail in checks:
            lines.append(f"| {name} | {'PASS' if ok else '**FAIL**'} "
                         f"| {detail} |")
        lines.append("")
        for note in profile_notes(result):
            lines.append(f"- {note}")
        if result.gaps:
            lines.append("- disclosed gaps:")
            lines += [f"  - {gap}" for gap in result.gaps]
        if result.warnings:
            lines += [f"- warning: {w}" for w in result.warnings]
        lines.append("")
        print(f"  {result.status}, {sum(1 for _, ok, _ in checks if ok)}"
              f"/{len(checks)} checks pass, "
              f"{result.latency_seconds:.1f}s", flush=True)

    lines += [
        "## Day summary",
        "",
        f"{passed_checks}/{total_checks} mechanical checks passed "
        f"across {len(cases)} cases.",
        "",
    ]
    suffix = "_rerun" if title_filter else ""
    out = RESULTS_DIR / f"testing_day{day}{suffix}.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out} - {passed_checks}/{total_checks} checks passed")
    return 0 if passed_checks == total_checks else 1


if __name__ == "__main__":
    raise SystemExit(main())
