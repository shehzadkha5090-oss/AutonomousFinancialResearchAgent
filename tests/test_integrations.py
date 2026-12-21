"""Day 5 integration tests: EDGAR, financials, web search, sentiment.

No network: every client gets a fake transport serving fixtures in
the exact shape the real endpoints return. The point is to pin the
selection discipline - annual means 10-K fiscal-year, restatements
resolve to the latest filing, unknown tickers and empty news are
honest gaps, and live tools are never labelled mock (or vice versa).
"""

import json
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

from agent.config import load_settings
from tools import build_live_registry
from tools.edgar import EdgarClient, EdgarError, html_to_text
from tools.financial_data import FinancialDataClient
from tools.http_client import HttpClient, HttpError
from tools.sentiment import (NewsSentimentClient, label_for, lexicon_score,
                             parse_news_rss)
from tools.web_search import WebSearchClient, parse_bing_results

TICKERS = {
    "0": {"cik_str": 789019, "ticker": "MSFT", "title": "MICROSOFT CORP"},
    "1": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
}

SUBMISSIONS = {
    "filings": {"recent": {
        "form": ["10-Q", "10-K", "10-K"],
        "filingDate": ["2026-10-28", "2026-07-29", "2025-07-30"],
        "reportDate": ["2026-09-30", "2026-06-30", "2025-06-30"],
        "accessionNumber": ["0000950170-26-000001",
                            "0000950170-26-000002",
                            "0000950170-25-000003"],
        "primaryDocument": ["msft-20260930.htm", "msft-20260630.htm",
                            "msft-20250630.htm"],
    }}
}

FILING_HTML = ("<html><head><style>.x{color:red}</style>"
               "<script>alert('ignore me')</script></head><body>"
               "<p>Microsoft Corporation</p>"
               "<p>Risk Factors: competition is intense.</p>"
               "</body></html>")


def _fact(start, end, val, form="10-K", fp="FY", filed="2026-07-29"):
    entry = {"end": end, "val": val, "form": form, "fp": fp,
             "filed": filed, "fy": int(end[:4])}
    if start:
        entry["start"] = start
    return entry


COMPANY_FACTS = {
    "entityName": "MICROSOFT CORP",
    "facts": {"us-gaap": {
        "RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {
            "USD": [
                _fact("2025-07-01", "2026-06-30", 300_000),
                _fact("2024-07-01", "2025-06-30", 260_000,
                      filed="2025-07-30"),
                # Restatement of FY2025, filed later: must win.
                _fact("2024-07-01", "2025-06-30", 261_000,
                      filed="2026-07-29"),
                # A quarter must never pose as a year.
                _fact("2026-04-01", "2026-06-30", 80_000,
                      form="10-Q", fp="Q4"),
                # Q4 reported inside the 10-K (fp=FY, ~90-day
                # duration): quarterly selection must still find it.
                _fact("2026-07-01", "2026-09-30", 85_000,
                      form="10-K", fp="FY", filed="2026-10-28"),
            ]}},
        "GrossProfit": {"units": {"USD": [
            _fact("2025-07-01", "2026-06-30", 200_000)]}},
        "OperatingIncomeLoss": {"units": {"USD": [
            _fact("2025-07-01", "2026-06-30", 150_000)]}},
        "NetIncomeLoss": {"units": {"USD": [
            _fact("2025-07-01", "2026-06-30", 120_000),
            _fact("2026-07-01", "2026-09-30", 30_000,
                  form="10-Q", fp="Q1", filed="2026-10-28")]}},
        "Assets": {"units": {"USD": [_fact(None, "2026-06-30", 600_000)]}},
        "AssetsCurrent": {"units": {"USD": [
            _fact(None, "2026-06-30", 180_000)]}},
        "LiabilitiesCurrent": {"units": {"USD": [
            _fact(None, "2026-06-30", 90_000)]}},
        "Liabilities": {"units": {"USD": [_fact(None, "2026-06-30", 250_000)]}},
        "StockholdersEquity": {"units": {"USD": [
            _fact(None, "2026-06-30", 350_000)]}},
    }},
}

BING_PAGE = """
<ul>
<li class="b_algo"><h2><a href="https://example.com/msft-news">Microsoft &amp; AI</a></h2>
<p>Microsoft <strong>announced</strong> new AI features.</p></li>
<li class="b_algo"><h2><a href="https://www.bing.com/ck/a?!&amp;u=a1aHR0cHM6Ly9leGFtcGxlLm9yZy9zdG9yeQ&amp;ntb=1">Wrapped result</a></h2>
<p>Snippet two.</p></li>
</ul>
"""


def _rss(items):
    body = "".join(
        f"<item><title>{title}</title><link>https://example.com/{i}</link>"
        f"<source>Example News</source>"
        f"<pubDate>{format_datetime(when)}</pubDate></item>"
        for i, (title, when) in enumerate(items))
    return f'<?xml version="1.0"?><rss><channel>{body}</channel></rss>'


def fake_transport(routes):
    """routes: url-substring -> (status, body). Records requested URLs."""
    requested = []

    def transport(url, headers, timeout):
        requested.append(url)
        for needle, response in routes.items():
            if needle in url:
                return response
        return 404, "not found"

    transport.requested = requested
    return transport


def edgar_routes():
    return {
        "company_tickers.json": (200, json.dumps(TICKERS)),
        "submissions/CIK0000789019.json": (200, json.dumps(SUBMISSIONS)),
        "companyfacts/CIK0000789019.json": (200, json.dumps(COMPANY_FACTS)),
        "Archives/edgar/data/789019/": (200, FILING_HTML),
    }


def make_clients(routes=None):
    http = HttpClient(transport=fake_transport(routes or edgar_routes()))
    edgar = EdgarClient(http)
    return http, edgar


class TestHttpClient(unittest.TestCase):
    def test_non_200_raises_with_status(self):
        http = HttpClient(transport=lambda u, h, t: (503, "down"))
        with self.assertRaises(HttpError) as ctx:
            http.get_text("https://example.com")
        self.assertEqual(ctx.exception.status, 503)

    def test_bad_json_raises(self):
        http = HttpClient(transport=lambda u, h, t: (200, "not json"))
        with self.assertRaises(HttpError):
            http.get_json("https://example.com")


class TestEdgar(unittest.TestCase):
    def test_resolve_ticker_case_insensitive(self):
        _, edgar = make_clients()
        self.assertEqual(edgar.resolve_ticker("msft")["cik"], 789019)

    def test_unknown_ticker_is_honest_error(self):
        _, edgar = make_clients()
        with self.assertRaises(EdgarError):
            edgar.resolve_ticker("ZZZZ")

    def test_latest_10k_skips_newer_10q(self):
        _, edgar = make_clients()
        meta = edgar.find_filing("MSFT", "10-K")
        self.assertEqual(meta["filing_date"], "2026-07-29")
        self.assertIn("000095017026000002", meta["url"])

    def test_year_filter(self):
        _, edgar = make_clients()
        meta = edgar.find_filing("MSFT", "10-K", year=2025)
        self.assertEqual(meta["report_date"], "2025-06-30")

    def test_missing_form_raises(self):
        _, edgar = make_clients()
        with self.assertRaises(EdgarError):
            edgar.find_filing("MSFT", "DEF 14A")

    def test_filing_search_strips_html_and_labels_live(self):
        _, edgar = make_clients()
        payload = edgar.sec_filing_search(
            {"ticker": "MSFT", "filing_type": "10-K"})
        self.assertFalse(payload["mock"])
        self.assertIn("Risk Factors", payload["text"])
        self.assertNotIn("alert", payload["text"])
        self.assertFalse(payload["text_truncated"])
        self.assertEqual(payload["accession_number"],
                         "0000950170-26-000002")

    def test_html_to_text_drops_script_and_style(self):
        text = html_to_text(FILING_HTML)
        self.assertNotIn("color:red", text)
        self.assertIn("Microsoft Corporation", text)


class TestFinancialData(unittest.TestCase):
    def setUp(self):
        http, edgar = make_clients()
        self.client = FinancialDataClient(http, edgar)

    def test_annual_income_uses_10k_and_restatement_wins(self):
        payload = self.client.financial_data_api(
            {"ticker": "MSFT", "statement_type": "income_statement",
             "period": "annual", "years": 3})
        self.assertFalse(payload["mock"])
        by_end = {s["period_end"]: s["line_items"]
                  for s in payload["statements"]}
        self.assertEqual(by_end["2026-06-30"]["revenue"], 300_000)
        self.assertEqual(by_end["2025-06-30"]["revenue"], 261_000)
        # The 80,000 quarter never appears as an annual figure.
        self.assertNotIn(80_000,
                         [i.get("revenue") for i in by_end.values()])

    def test_quarterly_income(self):
        payload = self.client.financial_data_api(
            {"ticker": "MSFT", "statement_type": "income_statement",
             "period": "quarterly", "years": 1})
        ends = [s["period_end"] for s in payload["statements"]]
        self.assertIn("2026-09-30", ends)
        latest = payload["statements"][0]
        self.assertEqual(latest["line_items"]["revenue"], 85_000)

    def test_missing_concepts_are_gaps_not_zeros(self):
        payload = self.client.financial_data_api(
            {"ticker": "MSFT", "statement_type": "cash_flow",
             "period": "annual", "years": 3})
        self.assertEqual(payload["statements"], [])
        self.assertTrue(any("operating_cash_flow" in gap
                            for gap in payload["gaps"]))

    def test_q4_derived_from_fiscal_year_minus_nine_months(self):
        from tools.financial_data import _derive_q4s

        entries = [
            _fact("2025-09-28", "2026-09-26", 478_834,
                  form="10-K", fp="FY", filed="2026-11-03"),
            _fact("2025-09-28", "2026-06-27", 364_357,
                  form="10-Q", fp="Q3", filed="2026-07-31"),
            _fact("2026-03-29", "2026-06-27", 109_417,
                  form="10-Q", fp="Q3", filed="2026-07-31"),
        ]
        derived = _derive_q4s(entries)
        self.assertEqual(len(derived), 1)
        self.assertEqual(derived[0]["end"], "2026-09-26")
        self.assertEqual(derived[0]["val"], 478_834 - 364_357)
        self.assertTrue(derived[0]["derived"])

    def test_ratios_computed_from_retrieved_inputs(self):
        payload = self.client.financial_data_api(
            {"ticker": "MSFT", "statement_type": "ratios",
             "period": "annual", "years": 3})
        latest = payload["statements"][0]["line_items"]
        self.assertAlmostEqual(latest["gross_margin"], 200_000 / 300_000)
        self.assertAlmostEqual(latest["net_margin"], 0.4)
        self.assertAlmostEqual(latest["current_ratio"], 2.0)
        self.assertAlmostEqual(latest["revenue_growth"],
                               (300_000 - 261_000) / 261_000)
        self.assertIn("revenue", payload["statements"][0]["inputs"])


class TestWebSearch(unittest.TestCase):
    def test_parse_bing_results_and_unwrap_redirect(self):
        results = parse_bing_results(BING_PAGE, 5)
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["title"], "Microsoft & AI")
        self.assertEqual(results[0]["snippet"],
                         "Microsoft announced new AI features.")
        self.assertEqual(results[1]["url"], "https://example.org/story")

    def test_degraded_mode_is_labelled(self):
        now = datetime.now(timezone.utc)
        xml = _rss([("Microsoft Azure growth beats expectations", now)])
        http = HttpClient(transport=fake_transport(
            {"bing.com/news/search": (200, xml)}))
        payload = WebSearchClient(http).web_search(
            {"query": "Microsoft", "num_results": 2})
        self.assertFalse(payload["mock"])
        self.assertEqual(payload["provider"],
                         "bing_news_rss_degraded_no_key")
        self.assertIn("degraded", payload["note"])
        self.assertIn("Azure", payload["results"][0]["title"])

    def test_tavily_provider_when_key_configured(self):
        def post(url, headers, payload, timeout):
            body = json.loads(payload)
            assert body["query"] == "Microsoft"
            return 200, json.dumps({"results": [
                {"url": "https://example.com/a", "title": "A",
                 "content": "snippet"}]})

        http = HttpClient(transport=fake_transport({}),
                          post_transport=post)
        client = WebSearchClient(http, tavily_api_key="test-key")
        payload = client.web_search({"query": "Microsoft"})
        self.assertEqual(payload["provider"], "tavily")
        self.assertEqual(payload["results"][0]["url"],
                         "https://example.com/a")


class TestSentiment(unittest.TestCase):
    def test_lexicon_positive_and_negative(self):
        self.assertGreater(
            lexicon_score("Microsoft beats estimates as profits surge"), 0.1)
        self.assertLess(
            lexicon_score("Shares plunge after weak guidance and losses"),
            -0.1)
        self.assertEqual(lexicon_score("Company holds annual meeting"), 0.0)

    def test_negation_flips_valence(self):
        self.assertLess(lexicon_score("Results were not strong"), 0)

    def test_labels(self):
        self.assertEqual(label_for(0.5), "positive")
        self.assertEqual(label_for(-0.5), "negative")
        self.assertEqual(label_for(0.0), "neutral")

    def test_rss_parse_and_lookback_filter(self):
        now = datetime.now(timezone.utc)
        xml = _rss([
            ("Profits surge on strong growth", now - timedelta(days=1)),
            ("Old news about losses", now - timedelta(days=90)),
        ])
        http = HttpClient(transport=fake_transport(
            {"bing.com/news/search": (200, xml)}))
        payload = NewsSentimentClient(http).news_sentiment(
            {"query": "Microsoft", "lookback_days": 30})
        self.assertEqual(payload["articles_found"], 1)
        self.assertEqual(payload["overall_sentiment"], "positive")
        self.assertFalse(payload["mock"])

    def test_no_articles_is_gap_not_neutral(self):
        http = HttpClient(transport=fake_transport(
            {"bing.com/news/search": (200, _rss([]))}))
        payload = NewsSentimentClient(http).news_sentiment(
            {"query": "Obscure Co"})
        self.assertIsNone(payload["overall_sentiment"])
        self.assertIsNone(payload["sentiment_score"])

    def test_parse_news_rss_fields(self):
        now = datetime.now(timezone.utc)
        articles = parse_news_rss(_rss([("Headline", now)]))
        self.assertEqual(articles[0]["source"], "Example News")
        self.assertIsNotNone(articles[0]["published_at"])


class TestLiveRegistry(unittest.TestCase):
    def setUp(self):
        routes = {**edgar_routes(),
                  "bing.com/news/search": (200, _rss([
                      ("Profits surge", datetime.now(timezone.utc))]))}
        settings = load_settings(env={}, dotenv_path=None)
        self.registry = build_live_registry(
            settings=settings, transport=fake_transport(routes))

    def test_day5_tools_live_and_day7_profile_real(self):
        filing = self.registry.call(
            "sec_filing_search",
            {"ticker": "MSFT", "filing_type": "10-K"})
        self.assertIsNone(filing["error"])
        self.assertFalse(filing["mock"])
        self.assertEqual(filing["reliability_tier"], 1)

        # Day 7: company_profile is real too (EDGAR identity facts;
        # missing price/executives become disclosed gaps, not mock).
        profile = self.registry.call("company_profile",
                                     {"ticker": "MSFT"})
        self.assertFalse(profile["mock"])
        self.assertIsNone(profile["error"])

    def test_financials_tier_one_from_edgar(self):
        envelope = self.registry.call(
            "financial_data_api",
            {"ticker": "MSFT", "statement_type": "income_statement"})
        self.assertFalse(envelope["mock"])
        self.assertEqual(envelope["reliability_tier"], 1)
        self.assertIn("EDGAR", envelope["source"])

    def test_unknown_ticker_becomes_error_envelope(self):
        envelope = self.registry.call(
            "sec_filing_search",
            {"ticker": "ZZZZ", "filing_type": "10-K"})
        self.assertIsNotNone(envelope["error"])
        self.assertIn("ZZZZ", envelope["error"]["message"])

    def test_web_and_sentiment_live(self):
        web = self.registry.call("web_search", {"query": "Microsoft"})
        self.assertFalse(web["mock"])
        self.assertEqual(web["reliability_tier"], 4)
        sentiment = self.registry.call("news_sentiment",
                                       {"query": "Microsoft"})
        self.assertFalse(sentiment["mock"])
        self.assertEqual(sentiment["data"]["articles_found"], 1)


if __name__ == "__main__":
    unittest.main()
