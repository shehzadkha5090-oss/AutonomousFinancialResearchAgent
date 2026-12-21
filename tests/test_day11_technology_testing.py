"""Day 11 testing regressions (technology segment, live run 21 Dec).

Two defects the live AMD-vs-Intel comparison exposed, pinned offline:

1. Multi-company synthesis ran for the first ticker only, so the
   second company silently vanished from the report even though its
   evidence had been gathered.
2. ``company_profile`` and ``sec_filing_search`` downloaded the same
   multi-MB 10-K twice per run (no filing cache in the EDGAR client).
"""

import json
import unittest

from agent import ResearchAgent, load_settings
from agent.core import Plan, ResearchResult
from tools import build_default_registry
from tools.edgar import EdgarClient
from tools.http_client import HttpClient


def envelope(tool, data, tier=1, source="fixture source"):
    return {"tool": tool, "source": source,
            "retrieved_at": "2026-12-21T00:00:00+00:00",
            "reliability_tier": tier, "data": data, "error": None,
            "cached": False, "mock": False}


def income_envelope(ticker, latest_revenue, prior_revenue):
    return envelope("financial_data_api", {
        "ticker": ticker, "statement_type": "income_statement",
        "statements": [
            {"period_end": "2025-12-27", "filed": "2026-02-04",
             "line_items": {"revenue": latest_revenue,
                            "operating_income": latest_revenue // 5,
                            "net_income": latest_revenue // 8}},
            {"period_end": "2024-12-28", "filed": "2025-02-05",
             "line_items": {"revenue": prior_revenue,
                            "operating_income": prior_revenue // 5,
                            "net_income": prior_revenue // 8}},
        ]}, source="SEC EDGAR XBRL (fixture)")


class TestMultiTickerSynthesis(unittest.TestCase):
    def _result(self):
        plan = Plan(query="Compare AMD (AMD) and Intel (INTC)",
                    query_type="comparison", tickers=["AMD", "INTC"],
                    steps=[])
        result = ResearchResult(query=plan.query, plan=plan,
                                status="completed")
        result.observations = [
            income_envelope("AMD", 34_640_000_000, 25_800_000_000),
            income_envelope("INTC", 52_850_000_000, 53_100_000_000),
            envelope("news_sentiment",
                     {"overall_sentiment": "positive",
                      "sentiment_score": 0.4, "articles_found": 6},
                     tier=4),
        ]
        return result

    def test_both_companies_appear_in_synthesis(self):
        agent = ResearchAgent(
            build_default_registry(),
            settings=load_settings(env={"ARA1_MODE": "mock"},
                                   dotenv_path=None))
        result = self._result()
        synthesis = agent._synthesise(result)
        markdown = synthesis.render_markdown()
        self.assertIn("INTC", markdown)
        self.assertIn("$52.85bn", markdown)   # Intel revenue, not pooled
        self.assertIn("$34.64bn", markdown)   # AMD revenue
        self.assertEqual(result.synthesis["tickers"], ["AMD", "INTC"])

    def test_sentiment_not_borrowed_for_second_company(self):
        agent = ResearchAgent(
            build_default_registry(),
            settings=load_settings(env={"ARA1_MODE": "mock"},
                                   dotenv_path=None))
        result = self._result()
        synthesis = agent._synthesise(result)
        alignment = [f for f in synthesis.findings
                     if f.kind == "alignment"]
        self.assertEqual(len(alignment), 1)  # primary company only
        self.assertTrue(any(g.startswith("INTC:")
                            for g in synthesis.gaps))


class TestFilingCache(unittest.TestCase):
    def test_same_filing_downloaded_once(self):
        requested = []
        tickers = {"0": {"cik_str": 789019, "ticker": "MSFT",
                         "title": "MICROSOFT CORP"}}
        submissions = {"filings": {"recent": {
            "form": ["10-K"], "filingDate": ["2026-07-29"],
            "reportDate": ["2026-06-30"],
            "accessionNumber": ["0000950170-26-000002"],
            "primaryDocument": ["msft-20260630.htm"]}}}

        def transport(url, headers, timeout):
            requested.append(url)
            if "company_tickers.json" in url:
                return 200, json.dumps(tickers)
            if "submissions/" in url:
                return 200, json.dumps(submissions)
            return 200, "<html><body>Microsoft Corporation</body></html>"

        edgar = EdgarClient(HttpClient(transport=transport))
        first = edgar.sec_filing_search(
            {"ticker": "MSFT", "filing_type": "10-K"})
        second = edgar.sec_filing_search(
            {"ticker": "msft", "filing_type": "10-k"})
        self.assertEqual(first["accession_number"],
                         second["accession_number"])
        downloads = [u for u in requested if "Archives/" in u]
        self.assertEqual(len(downloads), 1)


if __name__ == "__main__":
    unittest.main()
