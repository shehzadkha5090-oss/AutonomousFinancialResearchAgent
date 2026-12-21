"""Company profile + peer comparison (Day 7).

Free-stack design, same honesty pattern as Days 5-6:

* Identity facts (legal name, SIC industry, exchange, fiscal year
  end, state of incorporation, HQ city/state) come from the SEC
  EDGAR submissions record - Tier 1, no key. The broad *sector* is
  derived from the SIC code's standard division ranges and labelled
  as derived.
* Latest price comes from Stooq's free quote CSV (no key); shares
  outstanding from the XBRL ``dei`` cover-page fact in EDGAR company
  facts. Market cap is price x shares, computed locally with both
  inputs and their dates shown - never copied from a black box.
* If ``yfinance`` is installed it enriches the profile (business
  summary, executives, sector/industry labels) and the payload names
  it as the source of those fields. When it is not installed - the
  bare-clone case - executives are an honest gap (they live in proxy
  statements, which this build does not parse), and the description
  is the opening business paragraph quoted from the latest 10-K
  excerpt when it can be located, else a gap.

Peer comparison: peer *selection* uses a small curated map in this
file (disclosed in every payload - a reviewer can read and edit it);
peer *metrics* are all retrieved live from EDGAR XBRL via
``FinancialDataClient`` plus the Stooq price for P/E and market cap.
A ticker outside the curated map returns an honest empty peer list
with the reason, never invented peers. Rankings are computed only
over peers that actually reported the metric.
"""

from __future__ import annotations

import csv
import io
import re
from typing import Any

from tools.edgar import COMPANY_FACTS_URL, EdgarClient
from tools.financial_data import FinancialDataClient
from tools.http_client import BROWSER_USER_AGENT, HttpClient, HttpError

STOOQ_QUOTE_URL = "https://stooq.com/q/l/?s={symbol}.us&f=sd2t2ohlcv&h&e=csv"
YAHOO_CHART_URL = ("https://query1.finance.yahoo.com/v8/finance/chart/"
                   "{symbol}?interval=1d&range=5d")

# Standard SIC division ranges -> broad sector label.
_SIC_SECTORS = [
    (100, 999, "Agriculture, Forestry and Fishing"),
    (1000, 1499, "Mining"),
    (1500, 1799, "Construction"),
    (2000, 3999, "Manufacturing"),
    (4000, 4999, "Transportation, Communications, Electric, Gas and Sanitary Services"),
    (5000, 5199, "Wholesale Trade"),
    (5200, 5999, "Retail Trade"),
    (6000, 6799, "Finance, Insurance and Real Estate"),
    (7000, 8999, "Services"),
    (9100, 9999, "Public Administration"),
]

#: Curated peer groups (selection only - all metrics are retrieved).
#: Kept deliberately small and readable; extend by editing this map.
PEER_GROUPS: dict[str, list[str]] = {
    # Cloud / mega-cap technology (Challenge 4 anchor set first)
    "AMZN": ["MSFT", "GOOGL", "WMT", "META", "NFLX"],
    "MSFT": ["AAPL", "GOOGL", "AMZN", "META", "ORCL"],
    "GOOGL": ["MSFT", "AMZN", "META", "AAPL", "NFLX"],
    "AAPL": ["MSFT", "GOOGL", "AMZN", "META", "NVDA"],
    "META": ["GOOGL", "MSFT", "AMZN", "NFLX", "SNAP"],
    "NVDA": ["AMD", "AVGO", "INTC", "QCOM", "MU"],
    "AMD": ["NVDA", "INTC", "QCOM", "AVGO", "MU"],
    "ORCL": ["MSFT", "SAP", "CRM", "IBM", "ADBE"],
    "CRM": ["ORCL", "MSFT", "ADBE", "NOW", "INTU"],
    "NFLX": ["DIS", "AMZN", "GOOGL", "META", "WBD"],
    "PLTR": ["MSFT", "CRM", "NOW", "SNOW", "DDOG"],
    # Autos / EV
    "TSLA": ["GM", "F", "RIVN", "LCID", "TM"],
    "GM": ["F", "TSLA", "TM", "STLA", "HMC"],
    "F": ["GM", "TSLA", "TM", "STLA", "HMC"],
    # Banks / financials
    "JPM": ["BAC", "WFC", "C", "GS", "MS"],
    "BAC": ["JPM", "WFC", "C", "GS", "MS"],
    "WFC": ["JPM", "BAC", "C", "USB", "PNC"],
    "GS": ["MS", "JPM", "BAC", "SCHW", "BLK"],
    # Retail / consumer
    "WMT": ["COST", "TGT", "AMZN", "HD", "KR"],
    "COST": ["WMT", "TGT", "BJ", "HD", "LOW"],
    "HD": ["LOW", "WMT", "COST", "TGT", "SHW"],
    "NKE": ["ADDYY", "LULU", "SKX", "DECK", "UAA"],
    # Pharma / healthcare
    "LLY": ["NVO", "PFE", "MRK", "JNJ", "ABBV"],
    "PFE": ["MRK", "JNJ", "ABBV", "LLY", "BMY"],
    "JNJ": ["PFE", "MRK", "ABBV", "UNH", "LLY"],
    "UNH": ["ELV", "CI", "HUM", "CVS", "JNJ"],
    # Energy
    "XOM": ["CVX", "COP", "SLB", "EOG", "SHEL"],
    "CVX": ["XOM", "COP", "SLB", "EOG", "BP"],
}

_METRIC_LABELS = {
    "revenue_growth": "Revenue growth (YoY, latest annual)",
    "gross_margin": "Gross margin",
    "operating_margin": "Operating margin",
    "net_margin": "Net margin",
    "pe_ratio": "P/E (price / diluted EPS, derived)",
    "market_cap": "Market cap (price x shares, derived)",
    "debt_to_equity": "Liabilities / equity",
    "roe": "Return on equity",
    "roa": "Return on assets",
    "eps": "Diluted EPS (latest annual)",
}
# Metrics where a smaller value ranks first.
_LOWER_IS_BETTER = {"pe_ratio", "debt_to_equity"}


def sector_for_sic(sic: Any) -> str | None:
    try:
        code = int(sic)
    except (TypeError, ValueError):
        return None
    for low, high, label in _SIC_SECTORS:
        if low <= code <= high:
            return label
    return None


def parse_stooq_quote(csv_text: str) -> dict[str, Any] | None:
    """Parse Stooq's one-row quote CSV; ``None`` when no usable price."""
    rows = list(csv.DictReader(io.StringIO(csv_text.strip())))
    if not rows:
        return None
    row = rows[0]
    try:
        close = float(row.get("Close") or "")
    except ValueError:
        return None
    if close <= 0:
        return None
    return {"price": close, "price_date": row.get("Date"),
            "price_time": row.get("Time"), "volume": row.get("Volume"),
            "price_source": "Stooq free quote CSV"}


def parse_yahoo_chart(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Latest close from Yahoo's chart JSON (the yfinance endpoint)."""
    try:
        result = payload["chart"]["result"][0]
        meta = result.get("meta", {})
        price = meta.get("regularMarketPrice")
        timestamp = meta.get("regularMarketTime")
        if price is None:
            closes = [c for c in result["indicators"]["quote"][0]
                      .get("close", []) if c is not None]
            price = closes[-1] if closes else None
            stamps = result.get("timestamp") or []
            timestamp = stamps[-1] if stamps else None
        if not price or float(price) <= 0:
            return None
        from datetime import datetime, timezone
        date = (datetime.fromtimestamp(timestamp, timezone.utc)
                .date().isoformat() if timestamp else None)
        return {"price": float(price), "price_date": date,
                "price_source": "Yahoo Finance chart API (free, "
                                "unofficial - same endpoint yfinance uses)"}
    except (KeyError, IndexError, TypeError, ValueError):
        return None


class ProfileClient:
    """``company_profile`` and ``peer_comparison`` handlers."""

    def __init__(self, http: HttpClient, edgar: EdgarClient,
                 financials: FinancialDataClient):
        self._http = http
        self._edgar = edgar
        self._financials = financials
        self._quotes: dict[str, dict[str, Any] | None] = {}
        self._quote_errors: dict[str, str] = {}

    # -- shared live pieces -------------------------------------------

    def quote(self, ticker: str) -> dict[str, Any] | None:
        symbol = ticker.strip().upper()
        if symbol not in self._quotes:
            try:
                text = self._http.get_text(
                    STOOQ_QUOTE_URL.format(symbol=symbol.lower()),
                    headers={"User-Agent": BROWSER_USER_AGENT})
                self._quotes[symbol] = parse_stooq_quote(text)
                if self._quotes[symbol] is None:
                    self._quote_errors[symbol] = (
                        "Stooq returned no usable price row: "
                        + text.strip()[:120])
            except HttpError as exc:
                self._quotes[symbol] = None
                self._quote_errors[symbol] = str(exc)
            if self._quotes[symbol] is None:
                # Fallback chain (spec Section 10): Yahoo chart API.
                try:
                    payload = self._http.get_json(
                        YAHOO_CHART_URL.format(symbol=symbol),
                        headers={"User-Agent": BROWSER_USER_AGENT})
                    self._quotes[symbol] = parse_yahoo_chart(payload)
                except HttpError as exc:
                    self._quote_errors[symbol] = (
                        f"Stooq: {self._quote_errors.get(symbol)}; "
                        f"Yahoo: {exc}")
        return self._quotes[symbol]

    def shares_outstanding(self, cik: int) -> dict[str, Any] | None:
        """Latest dei cover-page share count from EDGAR company facts."""
        try:
            facts = self._financials._company_facts(cik)
        except HttpError:
            return None
        dei = facts.get("facts", {}).get("dei", {})
        concept = dei.get("EntityCommonStockSharesOutstanding", {})
        entries = []
        for unit_entries in concept.get("units", {}).values():
            entries.extend(unit_entries)
        if not entries:
            # Multi-class filers (Alphabet) may have no single dei
            # cover-page count; fall back to the us-gaap balance-sheet
            # share count, labelled by its form/date like the dei one.
            gaap = facts.get("facts", {}).get("us-gaap", {})
            concept = gaap.get("CommonStockSharesOutstanding", {})
            for unit_entries in concept.get("units", {}).values():
                entries.extend(unit_entries)
        if not entries:
            return None
        latest = max(entries, key=lambda e: (e.get("end", ""),
                                             e.get("filed", "")))
        return {"shares_outstanding": latest.get("val"),
                "shares_as_of": latest.get("end"),
                "shares_form": latest.get("form"),
                "shares_filed": latest.get("filed")}

    def _market_cap(self, ticker: str, cik: int,
                    gaps: list[str]) -> dict[str, Any]:
        quote = self.quote(ticker)
        shares = self.shares_outstanding(cik)
        out: dict[str, Any] = {}
        if quote:
            out.update({"price": quote["price"],
                        "price_date": quote["price_date"],
                        "price_source": quote.get("price_source",
                                                  "Stooq free quote CSV")})
        else:
            detail = self._quote_errors.get(ticker, "no detail")
            gaps.append("Latest price: Stooq quote unavailable in this "
                        f"run ({detail}), so price/market cap/P/E "
                        "are gaps.")
        if shares and shares.get("shares_outstanding"):
            out.update(shares)
        else:
            gaps.append("Shares outstanding: no dei cover-page fact "
                        "found in EDGAR company facts.")
        if quote and shares and shares.get("shares_outstanding"):
            out["market_cap"] = quote["price"] * shares["shares_outstanding"]
            out["market_cap_note"] = (
                f"Derived locally: price ${quote['price']:,.2f} "
                f"({quote['price_date']}, "
                f"{quote.get('price_source', 'Stooq')}) x "
                f"{shares['shares_outstanding']:,} shares "
                f"(as of {shares['shares_as_of']}, EDGAR dei fact).")
        else:
            out["market_cap"] = None
        return out

    @staticmethod
    def _yfinance_enrichment(ticker: str) -> dict[str, Any] | None:
        """Optional yfinance fields when the package is installed."""
        try:
            import yfinance  # type: ignore
        except Exception:
            return None
        try:
            info = yfinance.Ticker(ticker).info or {}
        except Exception:
            return None
        if not info:
            return None
        executives = [
            {"name": officer.get("name"), "title": officer.get("title")}
            for officer in (info.get("companyOfficers") or [])
            if officer.get("name")
        ]
        return {
            "sector_yfinance": info.get("sector"),
            "industry_yfinance": info.get("industry"),
            "description_yfinance": info.get("longBusinessSummary"),
            "executives": executives,
            "website": info.get("website"),
            "employees": info.get("fullTimeEmployees"),
        }

    def _description_from_10k(self, ticker: str) -> tuple[str | None, str | None]:
        """Opening business paragraph quoted from the latest 10-K."""
        try:
            filing = self._edgar.sec_filing_search(
                {"ticker": ticker, "filing_type": "10-K"})
        except Exception:
            return None, None
        # Prefer the extracted Item 1 Business section: searching the
        # whole excerpt finds mid-document "We develop..." sentences
        # that are not the opening business description.
        business = (filing.get("sections", {}).get("business", {})
                    .get("text", ""))
        text = business or filing.get("text") or ""
        flat = " ".join(text.split())
        candidates = []
        for marker in ("We design, develop", "We develop and support",
                       "We are a", "We operate", "We provide",
                       "We manufacture", "We design", "We sell",
                       "The Company is", "Our company", "We develop"):
            index = flat.find(marker)
            if index != -1:
                candidates.append(index)
        if candidates:
            index = min(candidates)
            return flat[index:index + 700].strip() + " ...", \
                filing.get("source_url")
        return None, filing.get("source_url")

    # -- company_profile ----------------------------------------------

    def company_profile(self, args: dict[str, Any]) -> dict[str, Any]:
        company = self._edgar.resolve_ticker(args["ticker"])
        ticker, cik = company["ticker"], company["cik"]
        record = self._edgar.submissions(cik)
        gaps: list[str] = []

        addresses = (record.get("addresses") or {}).get("business") or {}
        headquarters = ", ".join(
            part for part in (addresses.get("city"),
                              addresses.get("stateOrCountry")) if part) or None
        profile: dict[str, Any] = {
            "mock": False,
            "ticker": ticker,
            "name": record.get("name") or company["title"],
            "cik": cik,
            "sector": sector_for_sic(record.get("sic")),
            "sector_note": ("Derived from the SIC code's standard "
                            "division range; industry is the filed "
                            "SIC description."),
            "industry": record.get("sicDescription"),
            "sic": record.get("sic"),
            "exchanges": record.get("exchanges") or [],
            "fiscal_year_end": record.get("fiscalYearEnd"),
            "state_of_incorporation": record.get("stateOfIncorporation"),
            "headquarters": headquarters,
            "former_names": [entry.get("name") for entry in
                             (record.get("formerNames") or [])
                             if entry.get("name")],
            "executives": [],
            "description": None,
            "description_source": None,
        }
        profile.update(self._market_cap(ticker, cik, gaps))

        enrichment = self._yfinance_enrichment(ticker)
        if enrichment:
            profile["enrichment_source"] = "yfinance (installed)"
            if enrichment.get("sector_yfinance"):
                profile["sector"] = enrichment["sector_yfinance"]
                profile["sector_note"] = "Sector label from yfinance."
            if enrichment.get("industry_yfinance"):
                profile["industry"] = enrichment["industry_yfinance"]
            profile["executives"] = enrichment.get("executives") or []
            profile["website"] = enrichment.get("website")
            profile["employees"] = enrichment.get("employees")
            if enrichment.get("description_yfinance"):
                profile["description"] = enrichment["description_yfinance"]
                profile["description_source"] = "yfinance business summary"
        if not profile["executives"]:
            gaps.append(
                "Executives: yfinance is not installed in this "
                "environment and proxy-statement (DEF 14A) parsing is "
                "not implemented, so officers are a disclosed gap - "
                "not recalled from memory.")
        if not profile["description"]:
            description, url = self._description_from_10k(ticker)
            if description:
                profile["description"] = description
                profile["description_source"] = (
                    f"Opening business description quoted from the "
                    f"latest 10-K excerpt ({url})")
            else:
                gaps.append(
                    "Business description: could not be located in the "
                    "bounded 10-K excerpt; see the filing itself.")
                profile["description_source"] = url

        profile["gaps"] = gaps
        profile["source_url"] = (
            f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
        profile["facts_url"] = COMPANY_FACTS_URL.format(cik=cik)
        profile["note"] = (
            "Identity facts from SEC EDGAR (Tier 1); price from Stooq; "
            "market cap derived locally with inputs shown.")
        return profile

    # -- peer_comparison ------------------------------------------------

    def _peer_metrics(self, ticker: str, metrics: list[str],
                      gaps: list[str]) -> dict[str, Any]:
        row: dict[str, Any] = {"ticker": ticker, "metrics": {},
                               "period_end": None, "gaps": []}
        try:
            company = self._edgar.resolve_ticker(ticker)
            row["name"] = company["title"]
            ratios = self._financials.financial_data_api({
                "ticker": ticker, "statement_type": "ratios",
                "period": "annual", "years": 2})
            income = self._financials.financial_data_api({
                "ticker": ticker, "statement_type": "income_statement",
                "period": "annual", "years": 2})
        except Exception as exc:  # one bad peer must not sink the matrix
            row["gaps"].append(f"{ticker}: retrieval failed ({exc})")
            gaps.append(f"{ticker}: peer metrics unavailable ({exc})")
            for metric in metrics:
                row["metrics"][metric] = None
            return row

        latest_ratios = (ratios["statements"][0]["line_items"]
                         if ratios["statements"] else {})
        latest_income = (income["statements"][0]["line_items"]
                         if income["statements"] else {})
        if ratios["statements"]:
            row["period_end"] = ratios["statements"][0]["period_end"]
        quote = self.quote(ticker)
        shares = self.shares_outstanding(company["cik"])
        eps = latest_income.get("eps_diluted")
        values = {
            "revenue_growth": latest_ratios.get("revenue_growth"),
            "gross_margin": latest_ratios.get("gross_margin"),
            "operating_margin": latest_ratios.get("operating_margin"),
            "net_margin": latest_ratios.get("net_margin"),
            "debt_to_equity": latest_ratios.get("debt_to_equity"),
            "roe": latest_ratios.get("return_on_equity"),
            "roa": latest_ratios.get("return_on_assets"),
            "eps": eps,
            "pe_ratio": (quote["price"] / eps
                         if quote and eps and eps > 0 else None),
            "market_cap": (quote["price"] * shares["shares_outstanding"]
                           if quote and shares
                           and shares.get("shares_outstanding") else None),
        }
        for metric in metrics:
            value = values.get(metric)
            row["metrics"][metric] = value
            if value is None:
                row["gaps"].append(
                    f"{metric}: not reported/derivable for {ticker} "
                    "in the latest annual filing or quote.")
        row["price"] = quote["price"] if quote else None
        row["price_date"] = quote["price_date"] if quote else None
        return row

    def peer_comparison(self, args: dict[str, Any]) -> dict[str, Any]:
        ticker = args["ticker"].strip().upper()
        num_peers = int(args.get("num_peers", 5))
        metrics = list(args.get(
            "metrics", ["revenue_growth", "operating_margin", "pe_ratio"]))
        gaps: list[str] = []
        peer_tickers = PEER_GROUPS.get(ticker, [])[:num_peers]
        if not peer_tickers:
            gaps.append(
                f"No curated peer group exists for {ticker} in "
                "tools/profile.py PEER_GROUPS, so no peers are "
                "invented. Add a group there to enable comparison.")
            return {
                "mock": False, "ticker": ticker, "num_peers": num_peers,
                "metrics": metrics, "peers": [], "rankings": {},
                "peer_selection_source": "curated map (tools/profile.py)",
                "gaps": gaps,
                "note": "Peer selection is curated and disclosed; "
                        "metrics are retrieved live from EDGAR/Stooq.",
            }
        rows = [self._peer_metrics(ticker, metrics, gaps)]
        rows[0]["is_anchor"] = True
        for peer in peer_tickers:
            row = self._peer_metrics(peer, metrics, gaps)
            row["is_anchor"] = False
            rows.append(row)

        rankings: dict[str, list[dict[str, Any]]] = {}
        for metric in metrics:
            scored = [r for r in rows if r["metrics"].get(metric) is not None]
            scored.sort(key=lambda r: r["metrics"][metric],
                        reverse=metric not in _LOWER_IS_BETTER)
            rankings[metric] = [
                {"rank": index + 1, "ticker": r["ticker"],
                 "value": r["metrics"][metric]}
                for index, r in enumerate(scored)
            ]
        return {
            "mock": False,
            "ticker": ticker,
            "num_peers": len(peer_tickers),
            "metrics": metrics,
            "metric_labels": {m: _METRIC_LABELS.get(m, m) for m in metrics},
            "peers": rows,
            "rankings": rankings,
            "peer_selection_source": (
                "Curated peer map in tools/profile.py (selection only; "
                "every metric retrieved live)"),
            "gaps": gaps,
            "note": ("Annual metrics from SEC EDGAR XBRL (Tier 1); "
                     "P/E and market cap derived from the retrieved price (Stooq, Yahoo fallback) with "
                     "inputs in each row. Fiscal period ends differ "
                     "by company and are shown per row - compare with "
                     "that caveat."),
        }
