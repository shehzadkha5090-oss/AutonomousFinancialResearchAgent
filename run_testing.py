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

from agent import ResearchAgent, RetryPolicy, load_settings
from agent.fault_injection import FaultInjectingRegistry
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
    12: {
        "segment": "Banks and financials",
        "cases": [
            ("JPMorgan Chase risk and profitability",
             "Analyse JPMorgan Chase (JPM) revenue growth, "
             "profitability and key risks", ["JPM"]),
            ("Bank of America earnings",
             "Analyse Bank of America (BAC) latest earnings, revenue "
             "growth and profitability", ["BAC"]),
            ("Goldman Sachs vs Morgan Stanley comparison",
             "Compare Goldman Sachs (GS) and Morgan Stanley (MS) on "
             "revenue growth, margins and competitive position",
             ["GS", "MS"]),
            ("Visa profile",
             "Give a company profile of Visa (V) with its financial "
             "performance and outlook", ["V"]),
            ("Wells Fargo risk",
             "Analyse Wells Fargo (WFC) revenue growth, profitability "
             "and key risks", ["WFC"]),
        ],
    },
    13: {
        "segment": "Pharma/healthcare and energy",
        "cases": [
            ("Pfizer risk and profitability",
             "Analyse Pfizer (PFE) revenue growth, profitability "
             "and key risks", ["PFE"]),
            ("Eli Lilly earnings",
             "Analyse Eli Lilly (LLY) latest earnings, revenue "
             "growth and profitability", ["LLY"]),
            ("Exxon Mobil vs Chevron comparison",
             "Compare Exxon Mobil (XOM) and Chevron (CVX) on revenue "
             "growth, margins and competitive position",
             ["XOM", "CVX"]),
            ("UnitedHealth profile",
             "Give a company profile of UnitedHealth Group (UNH) "
             "with its financial performance and outlook", ["UNH"]),
            ("ConocoPhillips risk",
             "Analyse ConocoPhillips (COP) revenue growth, "
             "profitability and key risks", ["COP"]),
            ("Merck profile",
             "Give a company profile of Merck (MRK) with its "
             "financial performance and outlook", ["MRK"]),
        ],
    },
    14: {
        "segment": "Retail/consumer, comparison and vague/ambiguous "
                   "queries",
        # Fourth element (Day 14): disambiguation expectations.
        # Precise queries must need no assumptions; vague ones must
        # state their assumed scope (or resolve none) in the report.
        "cases": [
            ("Walmart risk and profitability",
             "Analyse Walmart (WMT) revenue growth, profitability "
             "and key risks", ["WMT"],
             {"needed": False, "assumed": []}),
            ("Costco earnings",
             "Analyse Costco Wholesale (COST) latest earnings, "
             "revenue growth and profitability", ["COST"],
             {"needed": False, "assumed": []}),
            ("Home Depot vs Lowe's comparison",
             "Compare Home Depot (HD) and Lowe's (LOW) on revenue "
             "growth, margins and competitive position",
             ["HD", "LOW"], {"needed": False, "assumed": []}),
            ("Nike profile",
             "Give a company profile of Nike (NKE) with its "
             "financial performance and outlook", ["NKE"],
             {"needed": False, "assumed": []}),
            ("Vague: the retail companies",
             "How are the retail companies doing?",
             ["WMT", "COST", "TGT", "HD"],
             {"needed": True,
              "assumed": ["WMT", "COST", "TGT", "HD"]}),
            ("Vague: US retail (geography, not a ticker)",
             "What is happening in US retail?",
             ["WMT", "COST", "TGT", "HD"],
             {"needed": True,
              "assumed": ["WMT", "COST", "TGT", "HD"]}),
            ("Vague: pronoun with no company",
             "Should I invest in it?", [],
             {"needed": True, "assumed": [],
              "no_company_evidence": True}),
            ("Vague: biotech is not big tech",
             "How are biotech companies doing?", [],
             {"needed": True, "assumed": [],
              "no_company_evidence": True}),
        ],
    },
    15: {
        "segment": "Edge cases and failure injection (final day)",
        # Day 15 expect keys beyond Day 14's: "raises" (clean
        # ValueError, no run), "min_gaps" (disclosed gaps at least),
        # "fault" (simulated failure rate/tools/seed via
        # FaultInjectingRegistry; retry sleeper is a no-op so test
        # time stays bounded - backoff timing itself is unit-tested
        # on Days 8/10, only the recovery behaviour is live here).
        "cases": [
            ("Edge: empty query", "", [],
             {"raises": True}),
            ("Edge: whitespace-only query", "   ", [],
             {"raises": True}),
            ("Edge: unknown ticker ZZZZZ",
             "Analyse ZZZZZ revenue growth, profitability and risks",
             ["ZZZZZ"],
             {"needed": False, "assumed": [], "min_gaps": 1}),
            ("Edge: unknown company name",
             "Analyse Flibberty Gibbet revenue growth and risks", [],
             {"needed": True, "assumed": [],
              "no_company_evidence": True}),
            ("Edge: duplicate ticker named twice",
             "Analyse Apple (AAPL) and Apple (AAPL) revenue growth, "
             "profitability and key risks", ["AAPL"],
             {"needed": False, "assumed": []}),
            ("Edge: unicode and emoji query",
             "Analyse téchnology cömpanies — revenue € growth 📈", [],
             {"needed": True, "assumed": [],
              "no_company_evidence": True}),
            ("Edge: non-English (Urdu) query",
             "اپپل کمپنی کا تجزیہ کریں", [],
             {"needed": True, "assumed": [],
              "no_company_evidence": True}),
            ("Edge: seven-ticker comparison (budget stress)",
             "Compare AAPL, MSFT, GOOGL, AMZN, META, NVDA and TSLA "
             "on revenue growth and margins",
             ["AAPL", "MSFT", "GOOGL", "AMZN", "META", "NVDA",
              "TSLA"],
             {"needed": False, "assumed": []}),
            ("Fault: 50% financial/SEC failure, Apple",
             "Analyse Apple (AAPL) revenue growth, profitability "
             "and key risks", ["AAPL"],
             {"needed": False, "assumed": [],
              "fault": {"rate": 0.5, "seed": 15,
                        "tools": ("financial_data_api",
                                  "sec_filing_search")}}),
            ("Fault: 100% financial/SEC failure, Microsoft",
             "Analyse Microsoft (MSFT) revenue growth, profitability "
             "and key risks", ["MSFT"],
             {"needed": False, "assumed": [], "min_gaps": 1,
              "fault": {"rate": 1.0, "seed": 15,
                        "tools": ("financial_data_api",
                                  "sec_filing_search")}}),
            ("Fault: 100% news/web failure, NVIDIA profile",
             "Give a company profile of NVIDIA (NVDA) with its "
             "financial performance and outlook", ["NVDA"],
             {"needed": False, "assumed": [],
              "fault": {"rate": 1.0, "seed": 15,
                        "tools": ("news_sentiment", "web_search")}}),
        ],
    },
}


def money_bn(value: float) -> str:
    return f"${abs(value) / 1e9:,.2f}bn"


def check_case(result, expected_tickers: list[str],
               expect: dict | None = None) -> list[tuple[str, bool, str]]:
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

    # Day 14: disambiguation expectations. A vague query must carry
    # its interpretation, assumptions and clarifying questions in
    # the report, with assumed companies flagged as not user-named;
    # an unresolved query must invent no company evidence at all.
    if expect is not None:
        needed = bool(result.plan.disambiguation.get("needed"))
        checks.append((
            f"disambiguation needed == {expect['needed']}",
            needed == expect["needed"],
            f"needed={needed}, ambiguity="
            f"{result.plan.analysis.get('ambiguity_score')}"))
        checks.append((
            f"assumed scope == {expect['assumed'] or 'none'}",
            result.plan.assumed_tickers == expect["assumed"],
            f"assumed={result.plan.assumed_tickers or 'none'}, "
            f"plan tickers={result.plan.tickers or 'none'}"))
        if expect["needed"]:
            checks.append((
                "report states interpretation and clarifying "
                "questions",
                "Interpretation, scope and assumptions" in report
                and "Clarifying questions" in report,
                "present" if "Clarifying questions" in report
                else "MISSING from report"))
        if expect["assumed"]:
            checks.append((
                "assumed companies flagged as not named in query",
                "not named in the" in report,
                "flagged" if "not named in the" in report
                else "NOT flagged"))
        if expect.get("min_gaps"):
            checks.append((
                f"at least {expect['min_gaps']} disclosed gap(s) "
                "(failure disclosed, not hidden or invented over)",
                len(result.gaps) >= expect["min_gaps"],
                f"gaps={len(result.gaps)}"))
        if expect.get("no_company_evidence"):
            company_obs = [o["tool"] for o in result.observations
                           if o["tool"] in ("financial_data_api",
                                            "company_profile",
                                            "sec_filing_search")]
            checks.append((
                "no company evidence invented for unresolved query",
                not company_obs and not result.plan.tickers,
                f"company tools={company_obs or 'none'}, "
                f"plan tickers={result.plan.tickers or 'none'}"))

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
            # Day 13 (XOM): a successor registrant may have no
            # annual filing yet. Empty is acceptable only when the
            # run discloses it as a named gap in result and report;
            # silent absence still fails.
            ticker = (obs.get("data") or {}).get("ticker", "?")
            disclosed = any(
                ticker in gap and "no annual" in gap
                for gap in result.gaps) and ticker in report \
                and "disclosed gap" in report
            checks.append((
                f"financial payload for {ticker} carries revenue, "
                "or its absence is a disclosed gap",
                disclosed,
                "no revenue; disclosed as gap" if disclosed
                else "no revenue and NOT disclosed"))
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
    for case in cases:
        title, query, tickers = case[0], case[1], case[2]
        expect = case[3] if len(case) > 3 else None
        print(f"[{title}] {query}", flush=True)
        fault = (expect or {}).get("fault")
        fault_registry = None
        if fault:
            fault_registry = FaultInjectingRegistry(
                registry, failure_rate=fault["rate"],
                faulted_tools=fault["tools"], seed=fault["seed"])
            agent = ResearchAgent(
                fault_registry, settings=settings,
                retry_policy=RetryPolicy(
                    sleeper=lambda _seconds: None, jitter_seconds=0.0))
        else:
            agent = ResearchAgent(registry, settings=settings)
        try:
            result = agent.run(query)
        except ValueError as exc:
            if (expect or {}).get("raises"):
                # Day 15 edge case: a clean, immediate ValueError is
                # the designed behaviour - no run, no invented work.
                lines += [f"## {title}", "", f"Query: \"{query}\"", "",
                          f"Raised **ValueError: {exc}** immediately, "
                          "as designed - no plan, no tool calls, no "
                          "invented report.", "",
                          "| Check | Result | Detail |",
                          "|---|---|---|",
                          "| empty/whitespace query rejected cleanly "
                          "| PASS | ValueError before planning |", ""]
                total_checks += 1
                passed_checks += 1
                print("  ValueError as designed, 1/1 checks pass",
                      flush=True)
                continue
            lines += [f"## {title}", "", f"Query: \"{query}\"", "",
                      f"**CRASHED: ValueError: {exc}**", ""]
            total_checks += 1
            print(f"  CRASHED {exc}", flush=True)
            continue
        except Exception as exc:  # a crash is a finding, record it
            lines += [f"## {title}", "", f"Query: \"{query}\"", "",
                      f"**CRASHED: {type(exc).__name__}: {exc}**", ""]
            total_checks += 1
            print(f"  CRASHED {exc}", flush=True)
            continue
        if (expect or {}).get("raises"):
            lines += [f"## {title}", "", f"Query: \"{query}\"", "",
                      "**FAIL: expected a clean ValueError, but the "
                      f"run proceeded with status {result.status}.**",
                      ""]
            total_checks += 1
            print("  FAIL: expected ValueError", flush=True)
            continue
        checks = check_case(result, tickers, expect)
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
        if fault_registry is not None:
            stats = fault_registry.stats()
            lines.append(
                f"- simulated failure: {stats['injected_failures']} "
                f"injected of {stats['faulted_tool_attempts']} "
                f"attempts on {list(stats['faulted_tools'])} "
                f"(configured {stats['failure_rate_configured']:.0%}, "
                f"seed {stats['seed']}, realised "
                f"{stats['realised_failure_rate']}); retry sleeper "
                "was a no-op to bound test time")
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
