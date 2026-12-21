"""SEC EDGAR integration (Day 5) - the Tier 1 evidence source.

Free, no API key; the SEC only asks for a declared User-Agent
identifying the application (spec Sections 13-14). Three public
endpoints do all the work:

* ``www.sec.gov/files/company_tickers.json`` - ticker -> CIK map.
* ``data.sec.gov/submissions/CIK##########.json`` - a company's
  filing history (form, date, accession number, primary document).
* ``www.sec.gov/Archives/edgar/data/<cik>/<accession>/<doc>`` - the
  filing document itself (usually HTML), stripped to plain text here.

The handler returns filing metadata plus a bounded text excerpt. The
bound is disclosed (``text_truncated``, ``text_total_chars``): a 10-K
can be hundreds of thousands of words, and pretending the excerpt is
the whole filing would be exactly the kind of silent truncation the
evidence discipline forbids. Section-aware chunking for memory is
Day 6; risk-factor extraction is exercised in Challenge 3 (Day 7).

The same CIK resolution is reused by the financial-data tool
(``tools/financial_data.py``), which reads XBRL company facts.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Any

from tools.http_client import HttpClient, HttpError

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
COMPANY_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
ARCHIVES_URL = ("https://www.sec.gov/Archives/edgar/data/"
                "{cik}/{accession}/{document}")

#: How much filing text one call returns. Enough for the cover page,
#: business description and the start of risk factors; the full text
#: stays one URL away and the truncation is disclosed in the payload.
MAX_TEXT_CHARS = 60_000

#: Bounded excerpt per extracted filing section (business, risk
#: factors). The full section length is disclosed alongside.
MAX_SECTION_CHARS = 15_000

_SECTION_PATTERNS = {
    "business": (r"item\s+1\.?\s+business\b",
                 r"item\s+1a\.?\s+risk\s+factors\b"),
    "risk_factors": (r"item\s+1a\.?\s+risk\s+factors\b",
                     r"item\s+(?:1b|1c|2)\.?\s+\w"),
}


def extract_filing_sections(text: str) -> dict[str, dict[str, Any]]:
    """Extract Item 1 (Business) and Item 1A (Risk Factors) sections.

    Challenge 3 needs risk-factor chunking, and the bounded filing
    excerpt (first 60k chars) often ends before Item 1A. Headings
    also appear in the table of contents, so every heading match is
    scored by the length of text until the next section heading and
    the longest segment wins - the real section, not the TOC line.
    Returns ``{name: {text, total_chars, truncated}}`` for sections
    found; missing sections are simply absent (a disclosed gap for
    the caller, never paraphrased).
    """
    lowered = text.lower()
    sections: dict[str, dict[str, Any]] = {}
    for name, (start_pattern, end_pattern) in _SECTION_PATTERNS.items():
        best: tuple[int, int] | None = None
        for match in re.finditer(start_pattern, lowered):
            end_match = re.search(end_pattern, lowered[match.end():])
            end = (match.end() + end_match.start()
                   if end_match else len(text))
            if best is None or (end - match.start()) > (best[1] - best[0]):
                best = (match.start(), end)
        if best is not None and best[1] - best[0] > 500:
            segment = text[best[0]:best[1]].strip()
            sections[name] = {
                "text": segment[:MAX_SECTION_CHARS],
                "total_chars": len(segment),
                "truncated": len(segment) > MAX_SECTION_CHARS,
            }
    return sections


class EdgarError(RuntimeError):
    """Ticker unknown, or no filing of the requested type/year."""


class _TextExtractor(HTMLParser):
    """HTML -> text, dropping script/style and collapsing layout."""

    _SKIP = {"script", "style", "noscript"}
    _BLOCK = {"p", "div", "tr", "li", "h1", "h2", "h3", "h4", "br"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in self._SKIP:
            self._skip_depth += 1
        elif tag in self._BLOCK:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif tag in self._BLOCK:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip_depth:
            self._parts.append(data)

    def text(self) -> str:
        joined = "".join(self._parts)
        joined = re.sub(r"[ \t\xa0]+", " ", joined)
        joined = re.sub(r"\n\s*\n+", "\n\n", joined)
        return joined.strip()


def html_to_text(html: str) -> str:
    # Inline-XBRL filings open with a hidden ix:header block full of
    # context definitions; it is metadata, not filing prose, and would
    # otherwise fill the start of every excerpt.
    html = re.sub(r"<ix:header.*?</ix:header>", " ", html,
                  flags=re.S | re.I)
    html = re.sub(r'<div[^>]*style="[^"]*display:\s*none[^"]*"[^>]*>.*?</div>',
                  " ", html, flags=re.S | re.I)
    parser = _TextExtractor()
    parser.feed(html)
    return parser.text()


class EdgarClient:
    """Ticker resolution + filing retrieval, with per-instance caching.

    One client is shared by the EDGAR and financial-data handlers in
    the live registry, so the (large) ticker map is fetched once.
    """

    def __init__(self, http: HttpClient):
        self._http = http
        self._ticker_map: dict[str, dict[str, Any]] | None = None
        self._submissions: dict[int, dict[str, Any]] = {}
        # Day 11 testing: company_profile (10-K description) and the
        # sec_filing_search step downloaded the same multi-MB filing
        # twice per run. Cache the parsed payload per filing.
        self._filings: dict[tuple[str, str, int | None],
                            dict[str, Any]] = {}

    # -- ticker -> CIK --------------------------------------------------

    def resolve_ticker(self, ticker: str) -> dict[str, Any]:
        """``{"ticker", "cik", "title"}`` or raise :class:`EdgarError`."""
        symbol = ticker.strip().upper()
        if self._ticker_map is None:
            raw = self._http.get_json(TICKERS_URL)
            self._ticker_map = {
                str(row["ticker"]).upper(): {
                    "ticker": str(row["ticker"]).upper(),
                    "cik": int(row["cik_str"]),
                    "title": row.get("title", ""),
                }
                for row in raw.values()
            }
        found = self._ticker_map.get(symbol)
        if found is None:
            raise EdgarError(
                f"ticker {symbol!r} not found in SEC EDGAR company list; "
                "it may be non-US-listed or delisted - no filing invented")
        return found

    # -- filings --------------------------------------------------------

    def submissions(self, cik: int) -> dict[str, Any]:
        if cik not in self._submissions:
            self._submissions[cik] = self._http.get_json(
                SUBMISSIONS_URL.format(cik=cik))
        return self._submissions[cik]

    def find_filing(self, ticker: str, filing_type: str,
                    year: int | None = None) -> dict[str, Any]:
        """Most recent filing of ``filing_type`` (optionally in ``year``).

        Returns metadata only; :meth:`sec_filing_search` adds the text.
        """
        company = self.resolve_ticker(ticker)
        recent = self.submissions(company["cik"])["filings"]["recent"]
        wanted = filing_type.strip().upper()
        for i, form in enumerate(recent["form"]):
            if form.upper() != wanted:
                continue
            filing_date = recent["filingDate"][i]
            if year is not None and not filing_date.startswith(str(year)):
                continue
            accession = recent["accessionNumber"][i]
            document = recent["primaryDocument"][i]
            return {
                "ticker": company["ticker"],
                "company_name": company["title"],
                "cik": company["cik"],
                "filing_type": form,
                "filing_date": filing_date,
                "report_date": recent["reportDate"][i] or None,
                "accession_number": accession,
                "primary_document": document,
                "url": ARCHIVES_URL.format(
                    cik=company["cik"],
                    accession=accession.replace("-", ""),
                    document=document),
            }
        scope = f" in {year}" if year else ""
        raise EdgarError(
            f"no {wanted} filing{scope} found on EDGAR for "
            f"{company['ticker']} ({company['title']})")

    def find_filings(self, ticker: str, filing_type: str,
                     limit: int = 8) -> list[dict[str, Any]]:
        """Most recent ``limit`` filings of a type, newest first."""
        company = self.resolve_ticker(ticker)
        recent = self.submissions(company["cik"])["filings"]["recent"]
        wanted = filing_type.strip().upper()
        found = []
        for i, form in enumerate(recent["form"]):
            if form.upper() != wanted:
                continue
            accession = recent["accessionNumber"][i]
            document = recent["primaryDocument"][i]
            found.append({
                "ticker": company["ticker"],
                "company_name": company["title"],
                "cik": company["cik"],
                "filing_type": form,
                "filing_date": recent["filingDate"][i],
                "report_date": recent["reportDate"][i] or None,
                "accession_number": accession,
                "primary_document": document,
                "url": ARCHIVES_URL.format(
                    cik=company["cik"],
                    accession=accession.replace("-", ""),
                    document=document),
            })
            if len(found) >= limit:
                break
        return found

    # -- the tool handler ------------------------------------------------

    def sec_filing_search(self, args: dict[str, Any]) -> dict[str, Any]:
        key = (str(args["ticker"]).upper(),
               str(args["filing_type"]).upper(), args.get("year"))
        if key in self._filings:
            return dict(self._filings[key])
        meta = self.find_filing(args["ticker"], args["filing_type"],
                                args.get("year"))
        try:
            raw = self._http.get_text(meta["url"])
        except HttpError as exc:
            # Metadata is still Tier 1 evidence; disclose the missing
            # body instead of failing the whole step. Not cached: a
            # later call may succeed.
            return {**meta, "mock": False, "text": "",
                    "text_total_chars": 0, "text_truncated": False,
                    "text_error": str(exc),
                    "source_url": meta["url"]}
        text = html_to_text(raw) if "<" in raw[:2000] else raw.strip()
        payload = {
            **meta,
            "mock": False,
            "year": int(meta["filing_date"][:4]),
            "sections": extract_filing_sections(text),
            "text": text[:MAX_TEXT_CHARS],
            "text_total_chars": len(text),
            "text_truncated": len(text) > MAX_TEXT_CHARS,
            "source_url": meta["url"],
            "note": ("Live SEC EDGAR filing. Text is a bounded excerpt "
                     f"(first {MAX_TEXT_CHARS} chars); full document at "
                     "source_url."),
        }
        self._filings[key] = payload
        return dict(payload)
