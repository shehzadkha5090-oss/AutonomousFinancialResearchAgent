"""Multi-source synthesis engine (Day 8, spec Sections 9 and 5).

Synthesis turns envelopes into analysis. It is deliberately
deterministic (no LLM): every sentence it emits is assembled from
retrieved payload values, so a reviewer can trace each number back
to a tool envelope and each judgement back to a stated rule. An LLM
synthesiser can be layered on later behind the same interface; the
evidence discipline would not change.

Three techniques from spec Section 9.3:

* **Narrative threading** — evidence is grouped by theme (growth,
  profitability, balance sheet, market/news tone) and each theme
  gets a finding that connects its data points, with the numbers
  and periods attached.
* **Sentiment–fact alignment** — the tone of news coverage (Tier 4)
  is compared against the quantitative record (Tier 1). Divergence
  is reported as a finding in its own right: that is exactly the
  Challenge 5 pattern ("news says struggling, statements show
  growth"), and the engine investigates it — growth from what base,
  at what margin, over what period — instead of picking a side.
* **Original calculation** — growth rates, margins and ratios are
  computed here from retrieved inputs with the inputs shown, so the
  report contains analysis the agent derived, not only figures it
  copied. (The ``calculation_engine`` tool does the same on demand;
  synthesis counts its own derivations for the AD-3 metric.)

Conflicts between sources are resolved by
:mod:`synthesis.conflict_resolver` and documented in the
methodology output. Mock envelopes are excluded from every finding
and named as excluded: synthesis over mock data would launder it
into apparent fact.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from synthesis.conflict_resolver import Claim, Resolution, resolve_claims

#: Metrics synthesis knows how to thread into themes, in report order.
THEMES: dict[str, tuple[str, ...]] = {
    "Growth": ("revenue", "gross_profit"),
    "Profitability": ("operating_income", "net_income",
                      "operating_margin", "net_margin", "gross_margin"),
    "Balance sheet": ("cash_and_equivalents", "total_assets",
                      "total_liabilities", "stockholders_equity",
                      "current_ratio", "debt_to_equity"),
    "Cash generation": ("operating_cash_flow", "capital_expenditure"),
}

_LABELS = {
    "revenue": "revenue", "gross_profit": "gross profit",
    "operating_income": "operating income", "net_income": "net income",
    "eps_diluted": "diluted EPS",
    "cash_and_equivalents": "cash and equivalents",
    "total_assets": "total assets",
    "total_liabilities": "total liabilities",
    "stockholders_equity": "stockholders' equity",
    "operating_cash_flow": "operating cash flow",
    "capital_expenditure": "capital expenditure",
    "operating_margin": "operating margin", "net_margin": "net margin",
    "gross_margin": "gross margin", "current_ratio": "current ratio",
    "debt_to_equity": "liabilities/equity",
    "research_and_development": "R&D expense",
    "selling_general_administrative": "SG&A expense",
}

_MARGIN_METRICS = {"operating_margin", "net_margin", "gross_margin"}


def money(value: float | None) -> str:
    if value is None:
        return "n/a (not reported)"
    sign = "-" if value < 0 else ""
    magnitude = abs(value)
    if magnitude >= 1e9:
        return f"{sign}${magnitude / 1e9:,.2f}bn"
    if magnitude >= 1e6:
        return f"{sign}${magnitude / 1e6:,.1f}m"
    return f"{sign}${magnitude:,.0f}"


def _fmt(metric: str, value: float | None) -> str:
    if value is None:
        return "n/a"
    if metric in _MARGIN_METRICS:
        return f"{value * 100:.1f}%"
    if metric in ("current_ratio", "debt_to_equity"):
        return f"{value:.2f}"
    if metric == "eps_diluted":
        return f"${value:,.2f}"
    return money(value)


@dataclass
class Finding:
    """One synthesised, sourced observation."""

    theme: str
    text: str
    confidence: float
    sources: list[str] = field(default_factory=list)
    kind: str = "narrative"  # narrative | alignment | calculation | conflict

    def to_dict(self) -> dict[str, Any]:
        return {"theme": self.theme, "text": self.text,
                "confidence": round(self.confidence, 3),
                "sources": list(self.sources), "kind": self.kind}


@dataclass
class SynthesisResult:
    """Everything synthesis derived from a set of envelopes."""

    ticker: str | None
    findings: list[Finding] = field(default_factory=list)
    resolutions: list[Resolution] = field(default_factory=list)
    calculations: list[dict[str, Any]] = field(default_factory=list)
    alignment: str | None = None  # aligned | divergent | insufficient
    gaps: list[str] = field(default_factory=list)
    excluded_mock_tools: list[str] = field(default_factory=list)
    failed_tools: list[str] = field(default_factory=list)

    @property
    def cross_source_points(self) -> int:
        """AD-2 proxy: findings joining >= 2 sources or tiers."""
        return sum(1 for f in self.findings if len(f.sources) >= 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ticker": self.ticker,
            "alignment": self.alignment,
            "findings": [f.to_dict() for f in self.findings],
            "resolutions": [r.to_dict() for r in self.resolutions],
            "calculations": list(self.calculations),
            "cross_source_synthesis_points": self.cross_source_points,
            "original_calculations": len(self.calculations),
            "gaps": list(self.gaps),
            "excluded_mock_tools": list(self.excluded_mock_tools),
            "failed_tools": list(self.failed_tools),
        }

    def render_markdown(self) -> str:
        """Synthesis sections for the report (findings + methodology)."""
        lines = ["## Synthesis (multi-source, conflict-resolved)", ""]
        if self.excluded_mock_tools:
            lines.append(
                "Mock evidence was excluded from synthesis (mock data "
                "is never cited): "
                + ", ".join(sorted(set(self.excluded_mock_tools))) + ".")
            lines.append("")
        if not self.findings:
            lines.append(
                "No live evidence was available to synthesise; this "
                "section is a disclosed gap, not a finding.")
            lines.append("")
        themes: dict[str, list[Finding]] = {}
        for finding in self.findings:
            themes.setdefault(finding.theme, []).append(finding)
        for theme, findings in themes.items():
            lines.append(f"### {theme}")
            lines.append("")
            for finding in findings:
                lines.append(
                    f"- {finding.text} "
                    f"(confidence {finding.confidence:.2f}; sources: "
                    f"{'; '.join(finding.sources) or 'derived'})")
            lines.append("")
        if self.findings:
            lines.append("")
        if self.resolutions:
            lines.append("### Conflict resolution (methodology)")
            lines.append("")
            for resolution in self.resolutions:
                lines.append(
                    f"- **{resolution.ticker} {resolution.metric}** "
                    f"[{resolution.status}, confidence "
                    f"{resolution.confidence:.2f}]: "
                    f"{resolution.explanation}")
            lines.append("")
        if self.calculations:
            lines.append("### Original calculations (inputs shown)")
            lines.append("")
            for calc in self.calculations:
                lines.append(f"- {calc['description']}: "
                             f"**{calc['result']}** "
                             f"(inputs: {calc['inputs']})")
            lines.append("")
        if self.gaps:
            # Day 13: synthesis gaps lived only in to_dict(), so a
            # report reader never saw them.
            lines.append("### Synthesis gaps (disclosed, not findings)")
            lines.append("")
            lines += [f"- {gap}" for gap in self.gaps]
            lines.append("")
        lines.append(
            f"Cross-source synthesis points: "
            f"{self.cross_source_points}; original calculations: "
            f"{len(self.calculations)}; sentiment-fact alignment: "
            f"{self.alignment or 'not assessed'}.")
        return "\n".join(lines)


class SynthesisEngine:
    """Deterministic synthesis over tool envelopes (spec Section 9)."""

    def synthesise(self, envelopes: list[dict[str, Any]],
                   ticker: str | None = None) -> SynthesisResult:
        result = SynthesisResult(ticker=ticker)
        live: list[dict[str, Any]] = []
        for envelope in envelopes:
            if envelope.get("mock"):
                result.excluded_mock_tools.append(envelope["tool"])
            elif envelope.get("error") is not None:
                result.failed_tools.append(envelope["tool"])
            elif isinstance(envelope.get("data"), dict):
                live.append(envelope)

        statements = self._statements(live)
        if result.ticker is None and statements:
            result.ticker = statements[0].get("ticker")
        if result.ticker:
            # Multi-company runs (Day 9 sector/comparison plans)
            # gather statements for several tickers; the narrative
            # spine must be one company's series, never a pool in
            # which the first payload wins each period silently.
            statements = [payload for payload in statements
                          if payload.get("ticker") in (None, result.ticker)]
        sentiment = self._payload(live, "news_sentiment")
        profile = self._payload(live, "company_profile",
                                ticker=result.ticker)
        fact_checks = [e["data"] for e in live
                       if e["tool"] == "fact_checker"]

        claims = self._claims(live, result.ticker)
        result.resolutions = self._resolve(claims)
        self._theme_findings(result, statements)
        self._alignment_finding(result, statements, sentiment)
        self._profile_finding(result, profile, statements)
        for check in fact_checks:
            result.findings.append(Finding(
                "Fact checks",
                f"Claim \"{check.get('claim')}\" -> "
                f"**{check.get('verdict')}** (confidence "
                f"{check.get('confidence_score')}); verdict rests on "
                "Tier 1 EDGAR matching, web snippets are context only.",
                float(check.get("confidence_score") or 0.0),
                ["fact_checker (EDGAR-first)"], kind="conflict"))
        # Day 13 (XOM): a financial payload can arrive successfully
        # yet carry zero statements - the ticker now resolves to a
        # successor registrant (ExxonMobil Holdings Corp) with only
        # 10-Qs and no 10-K yet, so the annual series is empty.
        # Counting the payload itself as "statements present" hid
        # that; require actual statement rows with line items.
        has_rows = any(
            statement.get("line_items")
            for payload in statements
            for statement in payload.get("statements", []))
        if not has_rows:
            subject = f" for {result.ticker}" if result.ticker else ""
            result.gaps.append(
                f"Synthesis had no live financial statement rows"
                f"{subject} to work from (empty or absent financial "
                "payload); quantitative themes are gaps, not "
                "findings.")
        if sentiment is None or sentiment.get("overall_sentiment") is None:
            result.gaps.append(
                "No live news-sentiment payload; sentiment-fact "
                "alignment could not be assessed.")
            if result.alignment is None:
                result.alignment = "insufficient"
        return result

    # -- evidence extraction -------------------------------------------

    @staticmethod
    def _payload(envelopes: list[dict[str, Any]],
                 tool: str,
                 ticker: str | None = None) -> dict[str, Any] | None:
        fallback = None
        for envelope in envelopes:
            if envelope["tool"] != tool:
                continue
            if ticker is None or envelope["data"].get("ticker") in (
                    None, ticker):
                return envelope["data"]
            fallback = fallback or envelope["data"]
        return fallback if ticker is None else None

    @staticmethod
    def _statements(envelopes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """All statement payloads, income first (the narrative spine)."""
        payloads = [e["data"] for e in envelopes
                    if e["tool"] == "financial_data_api"]
        order = {"income_statement": 0, "balance_sheet": 1,
                 "cash_flow": 2, "ratios": 3}
        return sorted(payloads,
                      key=lambda p: order.get(p.get("statement_type"), 9))

    def _claims(self, envelopes: list[dict[str, Any]],
                ticker: str | None) -> list[Claim]:
        """Sourced values that more than one tool may report.

        Statement line items (Tier 1 XBRL) and profile metrics
        (Tier 2, derived from the same XBRL plus a price) can both
        carry revenue/margins for a period; collecting both is what
        lets the resolver demonstrate agreement or catch a conflict.
        """
        claims: list[Claim] = []
        for envelope in envelopes:
            data = envelope["data"]
            if envelope["tool"] == "financial_data_api":
                symbol = data.get("ticker") or ticker or "?"
                for statement in data.get("statements", []):
                    for metric, value in statement.get(
                            "line_items", {}).items():
                        if isinstance(value, (int, float)):
                            claims.append(Claim(
                                metric=metric, ticker=symbol,
                                value=float(value),
                                period_end=statement.get("period_end"),
                                tier=envelope["reliability_tier"],
                                source=envelope["source"],
                                filed_at=statement.get("filed")))
            elif envelope["tool"] == "company_profile":
                symbol = data.get("ticker") or ticker or "?"
                metrics = data.get("metrics") or {}
                period_end = data.get("metrics_period_end") or \
                    metrics.get("period_end")
                for metric in ("revenue", "net_income",
                               "operating_margin", "net_margin"):
                    value = metrics.get(metric)
                    if isinstance(value, (int, float)):
                        claims.append(Claim(
                            metric=metric, ticker=symbol,
                            value=float(value), period_end=period_end,
                            tier=envelope["reliability_tier"],
                            source=envelope["source"]))
            elif envelope["tool"] == "peer_comparison":
                # The anchor row is a second computation path over
                # the same XBRL (peer tool, Tier 2) - agreement with
                # the synthesis derivation below checks arithmetic,
                # and is labelled as such, not as independent data.
                for row in data.get("peers", []):
                    if row.get("is_anchor") or \
                            row.get("ticker") == ticker:
                        for metric in ("revenue_growth",
                                       "operating_margin",
                                       "net_margin", "gross_margin"):
                            value = row.get("metrics", {}).get(metric)
                            if isinstance(value, (int, float)):
                                claims.append(Claim(
                                    metric=metric,
                                    ticker=row.get("ticker") or ticker or "?",
                                    value=float(value),
                                    period_end=row.get("period_end"),
                                    tier=envelope["reliability_tier"],
                                    source=envelope["source"]
                                    + " (anchor row; same XBRL, "
                                      "arithmetic cross-check)"))
                        break
        # Derived claims from the Tier 1 statements themselves, so
        # margins/growth reported by Tier 2 tools have a Tier 1
        # counterpart to resolve against.
        statements = self._statements(envelopes)
        symbol = ticker or (statements[0].get("ticker")
                            if statements else "?")
        if symbol != "?":
            statements = [payload for payload in statements
                          if payload.get("ticker") in (None, symbol)]
        revenue = self._series(statements, "revenue")
        if len(revenue) >= 2 and revenue[1][1]:
            claims.append(Claim(
                metric="revenue_growth", ticker=symbol,
                value=(revenue[0][1] - revenue[1][1]) / abs(revenue[1][1]),
                period_end=revenue[0][0], tier=1,
                source="synthesis derivation from Tier 1 statement"))
        revenue_by_period = dict(revenue)
        for metric, numerator in (("operating_margin", "operating_income"),
                                  ("net_margin", "net_income"),
                                  ("gross_margin", "gross_profit")):
            series = self._series(statements, numerator)
            if series and revenue_by_period.get(series[0][0]):
                claims.append(Claim(
                    metric=metric, ticker=symbol,
                    value=series[0][1] / revenue_by_period[series[0][0]],
                    period_end=series[0][0], tier=1,
                    source="synthesis derivation from Tier 1 statement"))
        return claims

    @staticmethod
    def _resolve(claims: list[Claim]) -> list[Resolution]:
        """Resolve every metric claimed by >= 2 distinct sources.

        Protocol step 1 is "same metric, same company, same
        period?", so claims are grouped by period first: a
        three-year statement series plus a profile figure for the
        latest year is agreement about that year, not a temporal
        conflict with the older years. Only when two sources report
        the same metric for *different* periods with no same-period
        pair does the whole set go to the resolver, which then
        documents the temporal difference.
        """
        by_metric: dict[tuple[str, str], list[Claim]] = {}
        for claim in claims:
            by_metric.setdefault((claim.ticker, claim.metric),
                                 []).append(claim)
        resolutions = []
        for (symbol, metric), group in sorted(by_metric.items()):
            by_period: dict[str | None, list[Claim]] = {}
            for claim in group:
                by_period.setdefault(claim.period_end, []).append(claim)
            resolved_same_period = False
            for period, period_claims in sorted(
                    by_period.items(), key=lambda kv: kv[0] or ""):
                if len({c.source for c in period_claims}) >= 2:
                    resolutions.append(resolve_claims(period_claims))
                    resolved_same_period = True
            if not resolved_same_period and \
                    len({c.source for c in group}) >= 2 and \
                    len(by_period) > 1:
                resolutions.append(resolve_claims(group))
        return resolutions

    # -- narrative threading -------------------------------------------

    def _series(self, statements: list[dict[str, Any]],
                metric: str) -> list[tuple[str, float]]:
        """(period_end, value) newest-first for one metric."""
        points: dict[str, float] = {}
        for payload in statements:
            for statement in payload.get("statements", []):
                value = statement.get("line_items", {}).get(metric)
                if isinstance(value, (int, float)) and statement.get(
                        "period_end"):
                    points.setdefault(statement["period_end"], float(value))
        return sorted(points.items(), reverse=True)

    def _calculate(self, result: SynthesisResult, description: str,
                   result_text: str, inputs: str) -> None:
        result.calculations.append({
            "description": description, "result": result_text,
            "inputs": inputs})

    def _theme_findings(self, result: SynthesisResult,
                        statements: list[dict[str, Any]]) -> None:
        if not statements:
            return
        ticker = result.ticker or "the company"
        # Derived margins/ratios join the series so themes can use
        # them even when only raw statements were gathered.
        derived = self._derived_series(result, statements)

        revenue = self._series(statements, "revenue")
        if len(revenue) >= 2:
            (new_end, new), (old_end, old) = revenue[0], revenue[1]
            if old:
                growth = (new - old) / abs(old)
                self._calculate(
                    result, f"{ticker} revenue growth, year on year",
                    f"{growth * 100:.1f}%",
                    f"{money(new)} (ended {new_end}) vs "
                    f"{money(old)} (ended {old_end})")
                direction = "grew" if growth > 0 else "shrank"
                result.findings.append(Finding(
                    "Growth",
                    f"Revenue {direction} {abs(growth) * 100:.1f}% "
                    f"year on year to {money(new)} for the period "
                    f"ended {new_end}, from {money(old)} ended "
                    f"{old_end} (Tier 1 EDGAR XBRL).",
                    0.9, ["financial_data_api (tier 1)"],
                    kind="calculation"))
            if len(revenue) >= 3 and revenue[-1][1] > 0 and new > 0:
                years = len(revenue) - 1
                cagr = (new / revenue[-1][1]) ** (1 / years) - 1
                self._calculate(
                    result, f"{ticker} revenue CAGR over {years} years",
                    f"{cagr * 100:.1f}% per year",
                    f"{money(revenue[-1][1])} (ended "
                    f"{revenue[-1][0]}) to {money(new)} (ended "
                    f"{new_end})")
                result.findings.append(Finding(
                    "Growth",
                    f"Over the {len(revenue)} annual periods gathered, "
                    f"revenue compounded at {cagr * 100:.1f}% per "
                    f"year from {money(revenue[-1][1])} (ended "
                    f"{revenue[-1][0]}). Growth from what base "
                    "matters: the base period is stated, not hidden.",
                    0.9, ["financial_data_api (tier 1)"],
                    kind="calculation"))

        for theme, metrics in THEMES.items():
            if theme == "Growth":
                continue
            parts: list[str] = []
            for metric in metrics:
                series = derived.get(metric) or self._series(
                    statements, metric)
                if series:
                    end, value = series[0]
                    parts.append(
                        f"{_LABELS.get(metric, metric)} "
                        f"{_fmt(metric, value)} (ended {end})")
            if parts:
                result.findings.append(Finding(
                    theme,
                    f"Latest reported {theme.lower()} picture for "
                    f"{ticker}: " + "; ".join(parts) + ".",
                    0.9, ["financial_data_api (tier 1)"]))

        # Profitability thread: margin direction, not just level.
        margins = derived.get("operating_margin") or []
        if len(margins) >= 2:
            (new_end, new), (old_end, old) = margins[0], margins[1]
            move = (new - old) * 100
            result.findings.append(Finding(
                "Profitability",
                f"Operating margin moved {move:+.1f} percentage "
                f"points to {new * 100:.1f}% (ended {new_end}) from "
                f"{old * 100:.1f}% (ended {old_end}) — "
                + ("growth is being bought at thinner margins."
                   if move < -1 else
                   "margins are expanding alongside the top line."
                   if move > 1 else
                   "margins are broadly stable."),
                0.85, ["financial_data_api (tier 1)",
                       "synthesis calculation"],
                kind="calculation"))

    def _derived_series(self, result: SynthesisResult,
                        statements: list[dict[str, Any]]
                        ) -> dict[str, list[tuple[str, float]]]:
        """Margins/ratios computed from raw line items, inputs shown."""
        income = {end: value for end, value in
                  self._series(statements, "revenue")}
        derived: dict[str, list[tuple[str, float]]] = {}
        for metric, numerator in (("operating_margin", "operating_income"),
                                  ("net_margin", "net_income"),
                                  ("gross_margin", "gross_profit")):
            points = []
            for end, value in self._series(statements, numerator):
                revenue = income.get(end)
                if revenue:
                    points.append((end, value / revenue))
            if points:
                derived[metric] = points
                end, value = points[0]
                self._calculate(
                    result,
                    f"{result.ticker or 'company'} "
                    f"{_LABELS[metric]}, period ended {end}",
                    f"{value * 100:.1f}%",
                    f"{_LABELS[numerator]} "
                    f"{money(dict(self._series(statements, numerator))[end])}"
                    f" / revenue {money(income[end])}")
        assets = dict(self._series(statements, "current_assets"))
        liabilities = dict(self._series(statements, "current_liabilities"))
        points = [(end, assets[end] / liabilities[end])
                  for end in sorted(set(assets) & set(liabilities),
                                    reverse=True)
                  if liabilities[end]]
        if points:
            derived["current_ratio"] = points
            end, value = points[0]
            self._calculate(
                result, f"current ratio, period ended {end}",
                f"{value:.2f}",
                f"current assets {money(assets[end])} / current "
                f"liabilities {money(liabilities[end])}")
        total_liab = dict(self._series(statements, "total_liabilities"))
        equity = dict(self._series(statements, "stockholders_equity"))
        points = [(end, total_liab[end] / equity[end])
                  for end in sorted(set(total_liab) & set(equity),
                                    reverse=True)
                  if equity[end]]
        if points:
            derived["debt_to_equity"] = points
            end, value = points[0]
            self._calculate(
                result, f"liabilities/equity, period ended {end}",
                f"{value:.2f}",
                f"total liabilities {money(total_liab[end])} / "
                f"equity {money(equity[end])}")
        return derived

    # -- sentiment-fact alignment ---------------------------------------

    def _alignment_finding(self, result: SynthesisResult,
                           statements: list[dict[str, Any]],
                           sentiment: dict[str, Any] | None) -> None:
        if not sentiment or sentiment.get("overall_sentiment") is None:
            return
        tone = sentiment["overall_sentiment"]
        score = sentiment.get("sentiment_score")
        articles = sentiment.get("articles_found")
        revenue = self._series(statements, "revenue")
        growth = None
        if len(revenue) >= 2 and revenue[1][1]:
            growth = (revenue[0][1] - revenue[1][1]) / abs(revenue[1][1])
        net = self._series(statements, "net_income")
        profitable = bool(net and net[0][1] > 0)

        if growth is None:
            result.alignment = "insufficient"
            result.findings.append(Finding(
                "Sentiment vs facts",
                f"News tone is {tone} (mean score {score} over "
                f"{articles} headlines, Tier 4), but no two-period "
                "revenue series was gathered to test it against; "
                "alignment is unassessed, not assumed.",
                0.45, ["news_sentiment (tier 4)"], kind="alignment"))
            return

        facts_positive = growth > 0 and profitable
        facts_negative = growth < 0 and not profitable
        tone_positive = tone in ("positive", "very positive")
        tone_negative = tone in ("negative", "very negative")
        if (facts_positive and tone_negative) or \
                (facts_negative and tone_positive):
            result.alignment = "divergent"
            verdict = (
                "DIVERGENCE: coverage tone and the filed record "
                "point in opposite directions. The Tier 1 record "
                "governs the numbers; the tone is investigated as "
                "a signal (expectations, valuation, or events "
                "after the filing period), never averaged with "
                "the facts.")
        elif (facts_positive and tone_positive) or \
                (facts_negative and tone_negative):
            result.alignment = "aligned"
            verdict = ("Coverage tone and the filed record point "
                       "the same way; the Tier 1 figures remain "
                       "the evidence, tone is corroborating context.")
        else:
            result.alignment = "mixed"
            verdict = ("Mixed picture: tone or facts are neutral/"
                       "mixed, so neither confirms nor contradicts "
                       "the other cleanly.")
        result.findings.append(Finding(
            "Sentiment vs facts",
            f"News tone {tone} (mean score {score}, {articles} "
            f"headlines, Tier 4) against filed facts (Tier 1): "
            f"revenue growth {growth * 100:.1f}% year on year "
            f"(ended {revenue[0][0]}), latest net income "
            f"{money(net[0][1]) if net else 'n/a'}. {verdict}",
            0.8, ["news_sentiment (tier 4)",
                  "financial_data_api (tier 1)"],
            kind="alignment"))

    def _profile_finding(self, result: SynthesisResult,
                         profile: dict[str, Any] | None,
                         statements: list[dict[str, Any]]) -> None:
        if not profile:
            return
        bits = []
        if profile.get("name"):
            bits.append(f"{profile['name']} "
                        f"({profile.get('ticker', result.ticker)})")
        if profile.get("industry"):
            bits.append(f"industry: {profile['industry']}")
        if profile.get("market_cap"):
            bits.append(
                f"market cap {money(profile['market_cap'])} "
                f"(derived: price ${profile.get('price')} on "
                f"{profile.get('price_date')} x shares outstanding; "
                "inputs in the profile payload)")
        if bits:
            result.findings.append(Finding(
                "Company context",
                "; ".join(bits) + ". Market-derived figures move "
                "daily and are dated; filed figures above are the "
                "period record.",
                0.7, ["company_profile (tier 2)"]))
