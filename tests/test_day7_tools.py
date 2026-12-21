"""Day 7 tests: transcript, profile, peers, calculator, fact-checker, report.

No network: fake transports serve fixtures in the exact shape the
real endpoints return (EDGAR submissions/company-facts, Stooq CSV,
Bing News RSS, an 8-K index + exhibit, a transcript page). The point
is the honesty discipline: derived numbers show inputs, missing
executives/transcripts/peers are disclosed gaps, web snippets alone
never "support" a claim, and all twelve live tools are non-mock.
"""

import json
import unittest
from unittest.mock import patch

from agent.config import load_settings
from tools import build_live_registry
from tools.calculator import calculation_engine
from tools.edgar import EdgarClient
from tools.fact_checker import FactChecker, parse_claim
from tools.financial_data import FinancialDataClient
from tools.http_client import HttpClient
from tools.live import LIVE_TOOLS
from tools.profile import ProfileClient, parse_stooq_quote, sector_for_sic
from tools.report import report_generator
from tools.transcript import TranscriptClient, looks_like_transcript
from tools.web_search import WebSearchClient

TICKERS = {
    "0": {"cik_str": 789019, "ticker": "MSFT", "title": "MICROSOFT CORP"},
    "1": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
    "2": {"cik_str": 1045810, "ticker": "NVDA", "title": "NVIDIA CORP"},
}

SUBMISSIONS = {
    "name": "MICROSOFT CORP", "sic": "7372",
    "sicDescription": "Services-Prepackaged Software",
    "exchanges": ["Nasdaq"], "fiscalYearEnd": "0630",
    "stateOfIncorporation": "WA",
    "addresses": {"business": {"city": "Redmond",
                               "stateOrCountry": "WA"}},
    "formerNames": [],
    "filings": {"recent": {
        "form": ["8-K", "10-K"],
        "filingDate": ["2026-10-28", "2026-07-29"],
        "reportDate": ["2026-10-28", "2026-06-30"],
        "accessionNumber": ["0000950170-26-000009",
                            "0000950170-26-000002"],
        "primaryDocument": ["msft-8k.htm", "msft-20260630.htm"],
    }},
}


def _fact(start, end, val, form="10-K", fp="FY", filed="2026-07-29"):
    entry = {"end": end, "val": val, "form": form, "fp": fp,
             "filed": filed}
    if start:
        entry["start"] = start
    return entry


def _facts(revenue, prior_revenue, shares=7_400_000_000):
    return {
        "entityName": "MICROSOFT CORP",
        "facts": {
            "dei": {"EntityCommonStockSharesOutstanding": {"units": {
                "shares": [_fact(None, "2026-10-20", shares,
                                 form="10-Q", fp="Q1",
                                 filed="2026-10-28")]}}},
            "us-gaap": {
                "RevenueFromContractWithCustomerExcludingAssessedTax":
                    {"units": {"USD": [
                        _fact("2025-07-01", "2026-06-30", revenue),
                        _fact("2024-07-01", "2025-06-30", prior_revenue,
                              filed="2025-07-30")]}},
                "GrossProfit": {"units": {"USD": [
                    _fact("2025-07-01", "2026-06-30", revenue * 0.68)]}},
                "OperatingIncomeLoss": {"units": {"USD": [
                    _fact("2025-07-01", "2026-06-30", revenue * 0.45)]}},
                "NetIncomeLoss": {"units": {"USD": [
                    _fact("2025-07-01", "2026-06-30", revenue * 0.40)]}},
                "EarningsPerShareDiluted": {"units": {"USD/shares": [
                    _fact("2025-07-01", "2026-06-30", 17.95)]}},
                "Assets": {"units": {"USD": [
                    _fact(None, "2026-06-30", 758_000_000_000)]}},
                "Liabilities": {"units": {"USD": [
                    _fact(None, "2026-06-30", 316_000_000_000)]}},
                "StockholdersEquity": {"units": {"USD": [
                    _fact(None, "2026-06-30", 442_000_000_000)]}},
            },
        },
    }


STOOQ_CSV = ("Symbol,Date,Time,Open,High,Low,Close,Volume\n"
             "MSFT.US,2026-12-16,22:00:05,500,510,495,505.25,1234567\n")
FILING_HTML = ("<html><body><p>Microsoft Corporation</p>"
               "<p>We develop and support software and cloud services "
               "for customers worldwide.</p></body></html>")
EIGHT_K_INDEX = {"directory": {"item": [
    {"name": "msft-8k.htm"}, {"name": "ex991.htm"}]}}
EXHIBIT_HTML = ("<html><body><p>Microsoft announces quarterly results. "
                "Revenue grew strongly.</p></body></html>")
TRANSCRIPT_PAGE = ("<html><body><p>Operator: Good afternoon and welcome "
                   "to the earnings call.</p>"
                   + "<p>Jane Doe: Thank you. Revenue grew this quarter "
                     "and guidance is unchanged for the year ahead.</p>" * 30
                   + "<p>John Smith: Question on margins?</p></body></html>")
NEWS_RSS = ('<?xml version="1.0"?><rss><channel>'
            "<item><title>Microsoft Q1 2026 earnings call transcript</title>"
            "<link>https://example.com/msft-transcript</link>"
            "<source>Example</source>"
            "<pubDate>Wed, 28 Oct 2026 20:00:00 GMT</pubDate></item>"
            "</channel></rss>")
EMPTY_RSS = '<?xml version="1.0"?><rss><channel></channel></rss>'


def fake_transport(routes):
    def transport(url, headers, timeout):
        for needle, response in routes.items():
            if needle in url:
                return response
        return 404, "not found"
    return transport


def make_clients(extra_routes=None):
    routes = {
        "company_tickers.json": (200, json.dumps(TICKERS)),
        "submissions/CIK0000789019.json": (200, json.dumps(SUBMISSIONS)),
        "companyfacts/CIK0000789019.json": (
            200, json.dumps(_facts(331_840_000_000, 281_720_000_000))),
        "companyfacts/CIK0000320193.json": (
            200, json.dumps(_facts(416_000_000_000, 391_000_000_000))),
        "stooq.com": (200, STOOQ_CSV),
        "index.json": (200, json.dumps(EIGHT_K_INDEX)),
        "ex991.htm": (200, EXHIBIT_HTML),
        "Archives/edgar/data/789019/": (200, FILING_HTML),
        "bing.com/news/search": (200, EMPTY_RSS),
        "bing.com/search": (200, "<ul></ul>"),
    }
    routes.update(extra_routes or {})
    http = HttpClient(transport=fake_transport(routes))
    edgar = EdgarClient(http)
    financials = FinancialDataClient(http, edgar)
    search = WebSearchClient(http)
    return http, edgar, financials, search


class TestCalculator(unittest.TestCase):
    def test_ratio_with_steps(self):
        out = calculation_engine({"calculation_type": "ratio", "inputs": {
            "numerator": 207.71, "denominator": 168.82}})
        self.assertFalse(out["mock"])
        self.assertAlmostEqual(out["result"], 207.71 / 168.82)
        self.assertTrue(any("ratio =" in s for s in out["steps"]))

    def test_growth_and_cagr(self):
        out = calculation_engine({"calculation_type": "growth_rate",
                                  "inputs": {"current": 121,
                                             "previous": 100,
                                             "years": 2}})
        self.assertAlmostEqual(out["result"], 0.21)
        self.assertAlmostEqual(out["cagr"], 0.10, places=6)

    def test_margin_percent(self):
        out = calculation_engine({"calculation_type": "margin", "inputs": {
            "profit": 45, "revenue": 100}})
        self.assertAlmostEqual(out["result"], 0.45)
        self.assertEqual(out["margin_percent"], 45.0)

    def test_dcf_shows_assumptions_and_per_share(self):
        out = calculation_engine({"calculation_type": "dcf", "inputs": {
            "base_fcf": 100, "growth_rate": 0.10, "discount_rate": 0.10,
            "terminal_growth": 0.02, "years": 5,
            "shares_outstanding": 10}})
        self.assertGreater(out["result"], 0)
        self.assertAlmostEqual(out["implied_value_per_share"],
                               out["result"] / 10)
        self.assertEqual(out["assumptions"]["years"], 5)
        self.assertEqual(len(out["yearly"]), 5)

    def test_dcf_rejects_discount_not_above_terminal(self):
        with self.assertRaises(ValueError):
            calculation_engine({"calculation_type": "dcf", "inputs": {
                "base_fcf": 100, "growth_rate": 0.1,
                "discount_rate": 0.02, "terminal_growth": 0.03}})

    def test_statistics_series(self):
        out = calculation_engine({"calculation_type": "statistics",
                                  "inputs": {"y2024": 100, "y2025": 110,
                                             "y2026": 121}})
        self.assertAlmostEqual(out["mean"], 110.333, places=2)
        self.assertEqual(out["median"], 110)
        self.assertAlmostEqual(out["cagr_first_to_last"], 0.10, places=6)

    def test_missing_input_and_zero_division_are_errors(self):
        with self.assertRaises(ValueError):
            calculation_engine({"calculation_type": "ratio",
                                "inputs": {"numerator": 1}})
        with self.assertRaises(ValueError):
            calculation_engine({"calculation_type": "margin", "inputs": {
                "profit": 1, "revenue": 0}})


class TestReportGenerator(unittest.TestCase):
    def test_missing_sections_disclosed_not_filled(self):
        out = report_generator({
            "template": "risk_assessment",
            "sections": ["## Financial risks\nDebt is moderate."],
            "sources": ["SEC EDGAR 10-K"]})
        self.assertFalse(out["mock"])
        self.assertIn("Regulatory risks", out["missing_sections"])
        self.assertIn("Data gaps", out["markdown"])
        self.assertLess(out["completeness"], 1)

    def test_unsourced_numbers_warn(self):
        out = report_generator({
            "template": "company_profile",
            "sections": ["## Financial performance\nRevenue was $331.84bn."],
            "sources": []})
        self.assertTrue(any("no sources" in w for w in out["warnings"]))

    def test_sources_deduplicated_and_numbered(self):
        out = report_generator({
            "template": "full_research_report",
            "sections": ["## Executive summary\nSolid year."],
            "sources": ["EDGAR", "EDGAR", "Stooq"]})
        self.assertEqual(out["sources_cited"], 2)
        self.assertIn("1. EDGAR", out["markdown"])
        self.assertIn("not investment advice", out["markdown"])


class TestProfile(unittest.TestCase):
    def test_sector_from_sic(self):
        self.assertEqual(sector_for_sic("7372"), "Services")
        self.assertIsNone(sector_for_sic("bad"))

    def test_parse_stooq_quote(self):
        quote = parse_stooq_quote(STOOQ_CSV)
        self.assertEqual(quote["price"], 505.25)
        self.assertIsNone(parse_stooq_quote("Symbol,Close\nX.US,N/D\n"))

    def test_profile_identity_market_cap_and_gaps(self):
        http, edgar, financials, _ = make_clients()
        # Hermetic: disable optional live yfinance enrichment so this
        # test checks the EDGAR fixture only, whether or not yfinance
        # is installed on the machine running the tests.
        with patch.object(ProfileClient, "_yfinance_enrichment",
                          return_value=None):
            profile = ProfileClient(
                http, edgar, financials).company_profile(
                    {"ticker": "MSFT"})
        self.assertFalse(profile["mock"])
        self.assertEqual(profile["industry"],
                         "Services-Prepackaged Software")
        self.assertEqual(profile["sector"], "Services")
        self.assertEqual(profile["headquarters"], "Redmond, WA")
        self.assertAlmostEqual(profile["market_cap"],
                               505.25 * 7_400_000_000)
        self.assertIn("Derived locally", profile["market_cap_note"])
        self.assertIn("We develop and support", profile["description"])
        # Enrichment disabled above: executives are a disclosed gap.
        self.assertEqual(profile["executives"], [])
        self.assertTrue(any("Executives" in g for g in profile["gaps"]))


class TestPeerComparison(unittest.TestCase):
    def test_matrix_rankings_and_anchor(self):
        http, edgar, financials, _ = make_clients()
        out = ProfileClient(http, edgar, financials).peer_comparison(
            {"ticker": "MSFT", "num_peers": 1,
             "metrics": ["revenue_growth", "operating_margin",
                         "pe_ratio", "market_cap"]})
        self.assertFalse(out["mock"])
        self.assertEqual([r["ticker"] for r in out["peers"]],
                         ["MSFT", "AAPL"])
        self.assertTrue(out["peers"][0]["is_anchor"])
        msft = out["peers"][0]["metrics"]
        self.assertAlmostEqual(msft["revenue_growth"],
                               (331.84 - 281.72) / 281.72, places=4)
        self.assertAlmostEqual(msft["pe_ratio"], 505.25 / 17.95, places=4)
        self.assertEqual(out["rankings"]["revenue_growth"][0]["ticker"],
                         "MSFT")
        self.assertIn("curated", out["peer_selection_source"].lower())

    def test_unknown_ticker_peers_are_honest_gap(self):
        http, edgar, financials, _ = make_clients()
        out = ProfileClient(http, edgar, financials).peer_comparison(
            {"ticker": "ZZZZ"})
        self.assertEqual(out["peers"], [])
        self.assertTrue(any("No curated peer group" in g
                            for g in out["gaps"]))


class TestTranscript(unittest.TestCase):
    def test_looks_like_transcript_gate(self):
        ok, speakers = looks_like_transcript(
            "Operator: Good afternoon, welcome to the earnings call.\n"
            + "Jane Doe: " + "word " * 600 + "\nJohn Smith: Question?")
        self.assertTrue(ok)
        self.assertIn("Jane Doe", speakers)
        ok, _ = looks_like_transcript("Short news snippet.")
        self.assertFalse(ok)

    def test_transcript_found_via_search(self):
        http, edgar, _, search = make_clients({
            "bing.com/news/search": (200, NEWS_RSS),
            "example.com/msft-transcript": (200, TRANSCRIPT_PAGE),
        })
        out = TranscriptClient(http, edgar, search).earnings_transcript(
            {"ticker": "MSFT", "quarter": "Q1", "year": 2026})
        self.assertTrue(out["found"])
        self.assertFalse(out["mock"])
        self.assertIn("Operator", out["transcript"])
        self.assertEqual(out["source_url"],
                         "https://example.com/msft-transcript")

    def test_fallback_is_labelled_not_a_transcript(self):
        http, edgar, _, search = make_clients()
        out = TranscriptClient(http, edgar, search).earnings_transcript(
            {"ticker": "MSFT", "quarter": "Q1", "year": 2026})
        self.assertFalse(out["found"])
        self.assertIsNone(out["transcript"])
        self.assertIn("NOT a call transcript", out["note"])
        self.assertIn("earnings release", out["fallback_type"])
        self.assertIn("quarterly results", out["fallback_text"])


class TestFactChecker(unittest.TestCase):
    def test_parse_claim_scales(self):
        parsed = parse_claim("Microsoft revenue was $331.84 billion")
        self.assertEqual(parsed["ticker"], "MSFT")
        self.assertEqual(parsed["metric"], "revenue")
        self.assertAlmostEqual(parsed["numbers"][0]["value"], 331.84e9)

    def test_supported_on_tier1_match(self):
        _, _, financials, search = make_clients()
        out = FactChecker(financials, search).fact_checker(
            {"claim": "Microsoft revenue was $331.84 billion"})
        self.assertEqual(out["verdict"], "supported")
        self.assertGreaterEqual(out["confidence_score"], 0.9)
        self.assertFalse(out["mock"])

    def test_contradicted_when_no_filed_period_matches(self):
        _, _, financials, search = make_clients()
        out = FactChecker(financials, search).fact_checker(
            {"claim": "Microsoft revenue was $900 billion"})
        self.assertEqual(out["verdict"], "contradicted")
        self.assertTrue(any("matches no filed" in str(e.get("finding"))
                            for e in out["evidence"]))

    def test_opinion_is_unverifiable(self):
        _, _, financials, search = make_clients()
        out = FactChecker(financials, search).fact_checker(
            {"claim": "Microsoft is a great company with bright prospects"})
        self.assertEqual(out["verdict"], "unverifiable")
        self.assertTrue(out["gaps"])


class TestLiveRegistryComplete(unittest.TestCase):
    def test_all_twelve_tools_live(self):
        registry = build_live_registry(settings=load_settings())
        self.assertEqual(len(LIVE_TOOLS), 12)
        for name in LIVE_TOOLS:
            self.assertIn(name, registry.list_tools())
        envelope = registry.call("calculation_engine", {
            "calculation_type": "margin",
            "inputs": {"profit": 1, "revenue": 4}})
        self.assertIsNone(envelope["error"])
        self.assertFalse(envelope["mock"])


if __name__ == "__main__":
    unittest.main()


class TestFilingSections(unittest.TestCase):
    def test_risk_section_beats_table_of_contents(self):
        from tools.edgar import extract_filing_sections
        text = ("Item 1. Business 5 Item 1A. Risk Factors 20 "
                "Item 2. Properties 40 "
                "Item 1. Business\n" + "We make cars. " * 200
                + "\nItem 1A. Risk Factors\n"
                + "Competition may harm us. " * 200
                + "\nItem 1B. Unresolved Staff Comments\nNone.")
        sections = extract_filing_sections(text)
        self.assertIn("We make cars", sections["business"]["text"])
        self.assertIn("Competition may harm us",
                      sections["risk_factors"]["text"])
        self.assertGreater(sections["risk_factors"]["total_chars"], 1000)

    def test_missing_sections_absent_not_invented(self):
        from tools.edgar import extract_filing_sections
        self.assertEqual(extract_filing_sections("No headings here."), {})


class TestFinancialDataDay7Fixes(unittest.TestCase):
    def test_concepts_merged_across_years_and_gross_profit_derived(self):
        # Latest revenue under "Revenues", prior under the long
        # concept; no GrossProfit tag (Amazon/Alphabet pattern).
        facts = {"entityName": "X", "facts": {"us-gaap": {
            "RevenueFromContractWithCustomerExcludingAssessedTax":
                {"units": {"USD": [
                    _fact("2024-01-01", "2024-12-31", 350_000,
                          filed="2025-02-01")]}},
            "Revenues": {"units": {"USD": [
                _fact("2025-01-01", "2025-12-31", 400_000,
                      filed="2026-02-01")]}},
            "CostOfRevenue": {"units": {"USD": [
                _fact("2025-01-01", "2025-12-31", 160_000,
                      filed="2026-02-01")]}},
        }}}
        routes = {
            "company_tickers.json": (200, json.dumps(TICKERS)),
            "companyfacts/CIK0000789019.json": (200, json.dumps(facts)),
        }
        http = HttpClient(transport=fake_transport(routes))
        client = FinancialDataClient(http, EdgarClient(http))
        out = client.financial_data_api({
            "ticker": "MSFT", "statement_type": "income_statement",
            "period": "annual", "years": 2})
        latest = out["statements"][0]
        self.assertEqual(latest["period_end"], "2025-12-31")
        self.assertEqual(latest["line_items"]["revenue"], 400_000)
        self.assertEqual(latest["line_items"]["gross_profit"], 240_000)
        self.assertIn("derived", out["concepts_used"]["gross_profit"])
        self.assertIn("Revenues", out["concepts_used"]["revenue"])

    def test_parse_yahoo_chart(self):
        from tools.profile import parse_yahoo_chart
        quote = parse_yahoo_chart({"chart": {"result": [{
            "meta": {"regularMarketPrice": 505.25,
                     "regularMarketTime": 1765929600}}]}})
        self.assertEqual(quote["price"], 505.25)
        self.assertIn("Yahoo", quote["price_source"])
        self.assertIsNone(parse_yahoo_chart({"chart": {"result": []}}))
