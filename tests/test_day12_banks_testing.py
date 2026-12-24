"""Day 12 testing regressions (banks/financials segment, 22 Dec).

Two defects the live GS/MS/WFC runs exposed, pinned offline:

1. Banks tag total net revenue as ``RevenuesNetOfInterestExpense``.
   Goldman Sachs files no current ``Revenues`` at all, and Morgan
   Stanley / Wells Fargo last filed it in 2014 / 2019, so all three
   reports silently carried no revenue figure.
2. Stale-concept masking: because an old ``Revenues`` existed,
   ``concepts_used`` claimed revenue was present and no gap was
   disclosed, while every returned statement lacked it. An item
   missing from the latest returned period is now a named gap.
"""

import json
import unittest

from tools.edgar import EdgarClient
from tools.financial_data import FinancialDataClient
from tools.http_client import HttpClient

TICKERS = {
    "0": {"cik_str": 111, "ticker": "BANK", "title": "STALE BANK"},
    "1": {"cik_str": 222, "ticker": "DUAL", "title": "DUAL BANK"},
}


def _fact(end, val):
    start = f"{int(end[:4]) - 1}{end[4:]}"
    return {"start": start, "end": end, "val": val, "form": "10-K",
            "fp": "FY", "filed": f"{int(end[:4]) + 1}-02-15"}


def _facts(concepts):
    return {"entityName": "FIXTURE", "facts": {"us-gaap": {
        name: {"units": {"USD": [_fact(end, val) for end, val in rows]}}
        for name, rows in concepts.items()}}}


# Morgan Stanley / Wells Fargo shape: Revenues stale, current total
# net revenue under RevenuesNetOfInterestExpense, plus a gross
# profit concept that also went stale.
BANK_FACTS = _facts({
    "Revenues": [("2019-12-31", 85_000), ("2018-12-31", 86_000)],
    "RevenuesNetOfInterestExpense": [("2025-12-31", 83_699),
                                     ("2024-12-31", 82_296),
                                     ("2023-12-31", 82_597)],
    "NetIncomeLoss": [("2025-12-31", 21_338), ("2024-12-31", 19_722),
                      ("2023-12-31", 19_142)],
    "GrossProfit": [("2019-12-31", 40_000)],
})

# JPMorgan shape: both concepts for the same periods; Revenues wins.
DUAL_FACTS = _facts({
    "Revenues": [("2025-12-31", 182_447), ("2024-12-31", 177_556)],
    "RevenuesNetOfInterestExpense": [("2025-12-31", 182_447),
                                     ("2024-12-31", 177_556)],
    "NetIncomeLoss": [("2025-12-31", 57_048), ("2024-12-31", 58_471)],
})


def make_client():
    routes = {
        "company_tickers.json": json.dumps(TICKERS),
        "companyfacts/CIK0000000111.json": json.dumps(BANK_FACTS),
        "companyfacts/CIK0000000222.json": json.dumps(DUAL_FACTS),
    }

    def transport(url, headers, timeout):
        for needle, body in routes.items():
            if needle in url:
                return 200, body
        return 404, "not found"

    http = HttpClient(transport=transport)
    return FinancialDataClient(http, EdgarClient(http))


class TestBankRevenue(unittest.TestCase):
    def setUp(self):
        self.client = make_client()

    def income(self, ticker):
        return self.client.financial_data_api(
            {"ticker": ticker, "statement_type": "income_statement",
             "period": "annual", "years": 3})

    def test_net_revenue_concept_supplies_current_revenue(self):
        payload = self.income("BANK")
        latest = payload["statements"][0]
        self.assertEqual(latest["period_end"], "2025-12-31")
        self.assertEqual(latest["line_items"]["revenue"], 83_699)
        self.assertIn("RevenuesNetOfInterestExpense",
                      payload["concepts_used"]["revenue"])
        self.assertFalse(any(g.startswith("revenue:")
                             for g in payload["gaps"]))

    def test_revenues_still_wins_when_both_reported(self):
        payload = self.income("DUAL")
        self.assertEqual(
            payload["statements"][0]["line_items"]["revenue"], 182_447)
        self.assertEqual(payload["concepts_used"]["revenue"], "Revenues")

    def test_stale_item_is_a_named_gap_not_silent(self):
        payload = self.income("BANK")
        for statement in payload["statements"]:
            self.assertNotIn("gross_profit", statement["line_items"])
        self.assertTrue(any(
            g.startswith("gross_profit: no value for latest period")
            and "2019-12-31" in g for g in payload["gaps"]),
            payload["gaps"])


if __name__ == "__main__":
    unittest.main()
