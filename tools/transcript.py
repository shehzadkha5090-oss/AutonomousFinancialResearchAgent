"""Earnings transcript tool (Day 7) - honest about a hard source.

There is no free, keyless earnings-call transcript API. The design
therefore has two clearly separated outcomes:

1. **Transcript found.** Web search (the Day 5 client: Tavily/Brave
   with a key, degraded Bing News otherwise) is asked for the call
   transcript; candidate pages are fetched and accepted only if the
   extracted text actually looks like a transcript (speaker turns /
   "operator" / Q&A markers and a minimum length). The payload names
   the source URL and labels it Tier 3 - direct management words, but
   a third-party transcription, subject to spin and error.
2. **Transcript not found.** The tool falls back to the company's
   latest 8-K earnings release exhibit (Ex-99.1) from EDGAR - the
   closest primary-source management commentary - and labels it
   exactly that: *not a transcript*. ``found`` is False, the gap is
   disclosed, and no call dialogue is reconstructed from news
   snippets. That is the spec's graceful-degradation rule applied to
   the weakest source in the registry.

Quarter/year matching is best-effort and disclosed: search results
rarely carry a machine-readable quarter, so the payload records the
requested quarter and warns the caller to verify the call date in
the text before citing guidance from it.
"""

from __future__ import annotations

import re
from typing import Any

from tools.edgar import EdgarClient, html_to_text
from tools.http_client import BROWSER_USER_AGENT, HttpClient, HttpError
from tools.web_search import WebSearchClient

MAX_TRANSCRIPT_CHARS = 40_000
_MIN_TRANSCRIPT_CHARS = 2_000
_SPEAKER_RE = re.compile(
    r"(?m)^\s*([A-Z][A-Za-z.'-]+(?: [A-Z][A-Za-z.'-]+){0,3})\s*:\s+\S")
_TRANSCRIPT_MARKERS = ("operator", "question-and-answer", "q&a",
                       "good morning", "good afternoon", "earnings call",
                       "conference call")


def looks_like_transcript(text: str) -> tuple[bool, list[str]]:
    """Heuristic gate: length + speaker turns + call markers."""
    if len(text) < _MIN_TRANSCRIPT_CHARS:
        return False, []
    speakers = []
    for match in _SPEAKER_RE.finditer(text):
        name = match.group(1).strip()
        if name.lower() not in ("http", "https") and name not in speakers:
            speakers.append(name)
    lowered = text.lower()
    markers = [m for m in _TRANSCRIPT_MARKERS if m in lowered]
    return (len(speakers) >= 2 and bool(markers)), speakers[:20]


class TranscriptClient:
    """``earnings_transcript`` handler."""

    def __init__(self, http: HttpClient, edgar: EdgarClient,
                 search: WebSearchClient):
        self._http = http
        self._edgar = edgar
        self._search = search

    def _search_transcript(self, ticker: str, quarter: str,
                           year: int) -> dict[str, Any] | None:
        try:
            company = self._edgar.resolve_ticker(ticker)
            name = company["title"]
        except Exception:
            name = ticker
        queries = [
            f"{name} {ticker} {quarter} {year} earnings call transcript",
            f"{ticker} earnings call transcript {quarter} {year}",
        ]
        tried: list[str] = []
        for query in queries:
            try:
                results = self._search.web_search(
                    {"query": query, "num_results": 5}).get("results", [])
            except Exception:
                continue
            for result in results:
                url = result.get("url") or ""
                if not url.startswith("http") or url in tried:
                    continue
                if "transcript" not in (url + " " + (result.get("title")
                                                     or "")).lower():
                    continue
                tried.append(url)
                try:
                    page = self._http.get_text(
                        url, headers={"User-Agent": BROWSER_USER_AGENT})
                except HttpError:
                    continue
                text = html_to_text(page) if "<" in page[:2000] else page
                ok, speakers = looks_like_transcript(text)
                if ok:
                    return {
                        "transcript": text[:MAX_TRANSCRIPT_CHARS],
                        "transcript_total_chars": len(text),
                        "transcript_truncated": len(text) > MAX_TRANSCRIPT_CHARS,
                        "speakers": speakers,
                        "source_url": url,
                        "source_title": result.get("title"),
                    }
        return None

    def _earnings_release_fallback(self, ticker: str) -> dict[str, Any] | None:
        """Most recent 8-K carrying an Ex-99.1 earnings release.

        The newest 8-K is often not the earnings one (Apple's was a
        November governance filing), so scan the recent 8-Ks for an
        exhibit-99 attachment and only fall back to a bare 8-K
        document when none of them has one.
        """
        try:
            candidates = self._edgar.find_filings(ticker, "8-K", limit=8)
        except Exception:
            return None
        if not candidates:
            return None
        meta, exhibit_url = candidates[0], None
        for candidate in candidates:
            accession = candidate["accession_number"].replace("-", "")
            index_url = (f"https://www.sec.gov/Archives/edgar/data/"
                         f"{candidate['cik']}/{accession}/index.json")
            try:
                index = self._http.get_json(index_url)
            except HttpError:
                continue
            for item in index.get("directory", {}).get("item", []):
                name = (item.get("name") or "").lower()
                if re.search(r"ex[-_]?99", name) and name.endswith(
                        (".htm", ".html", ".txt")):
                    meta, exhibit_url = candidate, (
                        f"https://www.sec.gov/Archives/edgar/data/"
                        f"{candidate['cik']}/{accession}/{item['name']}")
                    break
            if exhibit_url:
                break
        url = exhibit_url or meta["url"]
        try:
            raw = self._http.get_text(url)
        except HttpError:
            return None
        text = html_to_text(raw) if "<" in raw[:2000] else raw.strip()
        return {
            "fallback_type": ("8-K earnings release exhibit (Ex-99.1)"
                              if exhibit_url else "8-K filing document"),
            "fallback_text": text[:MAX_TRANSCRIPT_CHARS],
            "fallback_total_chars": len(text),
            "fallback_filing_date": meta["filing_date"],
            "fallback_accession_number": meta["accession_number"],
            "fallback_source_url": url,
        }

    def earnings_transcript(self, args: dict[str, Any]) -> dict[str, Any]:
        ticker = args["ticker"].strip().upper()
        quarter, year = args["quarter"], int(args["year"])
        gaps: list[str] = []
        found = self._search_transcript(ticker, quarter, year)
        if found:
            return {
                "mock": False, "found": True, "ticker": ticker,
                "quarter": quarter, "year": year, **found, "gaps": gaps,
                "note": ("Third-party transcript (Tier 3): management "
                         "words, subject to spin and transcription "
                         "error. Verify the call date/quarter in the "
                         "text before citing, and verify every figure "
                         "against EDGAR (Tier 1)."),
            }
        gaps.append(
            f"No free transcript page for {ticker} {quarter} {year} "
            "passed the transcript check (speaker turns + call "
            "markers) in this run. No dialogue is reconstructed from "
            "news snippets.")
        fallback = self._earnings_release_fallback(ticker)
        payload: dict[str, Any] = {
            "mock": False, "found": False, "ticker": ticker,
            "quarter": quarter, "year": year,
            "transcript": None, "speakers": [], "gaps": gaps,
            "note": ("Transcript NOT found from a free source. The "
                     "fallback below is the EDGAR 8-K earnings "
                     "release - primary-source management commentary, "
                     "but NOT a call transcript; do not quote it as "
                     "call dialogue."),
        }
        if fallback:
            payload.update(fallback)
        else:
            gaps.append("8-K earnings-release fallback also "
                        "unavailable in this run.")
        return payload
