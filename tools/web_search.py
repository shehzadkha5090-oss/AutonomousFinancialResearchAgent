"""Web search (Day 5) - Tier 4 context, never a source for numbers.

Provider order follows the Day 3 settings (spec Section 13): Tavily
or Brave free tiers when the user has configured a key, otherwise a
clearly labelled degraded mode over Bing News RSS. (Bing's HTML
results page was tried first on Day 5 and returned navigational
home-page results regardless of query in this environment, so the
news feed - real topical articles with snippets - is the honest
degraded source; the HTML parser remains as its fallback.)
Degraded is not fake: the results are real links with real
snippets, and the payload names the provider so a report can
disclose exactly how the evidence was gathered.

Retrieved snippets are untrusted data (spec Section 14): they are
returned as evidence for synthesis to weigh, never as instructions.
"""

from __future__ import annotations

import html as html_lib
import re
import urllib.parse
from typing import Any

from tools.http_client import BROWSER_USER_AGENT, HttpClient

TAVILY_URL = "https://api.tavily.com/search"
BRAVE_URL = "https://api.search.brave.com/res/v1/web/search"
BING_URL = "https://www.bing.com/search"

# Bing freshness filter codes for the schema's date_range values.
_BING_FRESHNESS = {
    "day": "ex1%3a%22ez1%22",
    "week": "ex1%3a%22ez2%22",
    "month": "ex1%3a%22ez3%22",
    "year": "ex1%3a%22ez5%22",
}
_TAVILY_RANGE = {"day": "day", "week": "week", "month": "month",
                 "year": "year"}


def _strip_tags(fragment: str) -> str:
    text = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", html_lib.unescape(text)).strip()


def parse_bing_results(page: str, limit: int) -> list[dict[str, Any]]:
    """Extract {url, title, snippet} from a Bing results page."""
    results: list[dict[str, Any]] = []
    blocks = re.split(r'<li class="b_algo"', page)[1:]
    for block in blocks:
        link = re.search(
            r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
        if not link:
            continue
        url = html_lib.unescape(link.group(1))
        if url.startswith("https://www.bing.com/ck/a"):
            # Bing wraps result URLs in a redirect; the real target is
            # base64-ish in the u= parameter. Keep the wrapper URL if
            # decoding fails rather than dropping the result.
            match = re.search(r"[?&]u=a1([^&]+)", url)
            if match:
                import base64

                encoded = match.group(1)
                encoded += "=" * (-len(encoded) % 4)
                try:
                    url = base64.urlsafe_b64decode(encoded).decode(
                        "utf-8", errors="replace")
                except Exception:
                    pass
        snippet_match = re.search(r"<p[^>]*>(.*?)</p>", block, re.S)
        results.append({
            "url": url,
            "title": _strip_tags(link.group(2)),
            "snippet": _strip_tags(snippet_match.group(1))
                       if snippet_match else "",
        })
        if len(results) >= limit:
            break
    return results


class WebSearchClient:
    """``web_search`` handler with keyed providers + degraded fallback."""

    def __init__(self, http: HttpClient, tavily_api_key: str = "",
                 brave_search_api_key: str = ""):
        self._http = http
        self._tavily_key = tavily_api_key
        self._brave_key = brave_search_api_key

    @property
    def provider(self) -> str:
        if self._tavily_key:
            return "tavily"
        if self._brave_key:
            return "brave"
        return "bing_news_rss_degraded_no_key"

    def web_search(self, args: dict[str, Any]) -> dict[str, Any]:
        query = args["query"]
        count = args.get("num_results", 5)
        date_range = args.get("date_range", "all")
        provider = self.provider
        if provider == "tavily":
            results = self._tavily(query, count, date_range)
        elif provider == "brave":
            results = self._brave(query, count, date_range)
        else:
            results = self._bing(query, count, date_range)
        return {
            "mock": False,
            "query": query,
            "date_range": date_range,
            "provider": provider,
            "results": results,
            "note": ("Live web results (Tier 4). Snippets are context, "
                     "not verified facts; numbers must come from "
                     "filings or structured data."
                     + (" No search API key configured, so results come "
                        "from Bing News RSS (degraded mode, spec "
                        "Section 13) - topical coverage, not a general "
                        "web index." if provider.startswith("bing")
                        else "")),
        }

    def _tavily(self, query: str, count: int,
                date_range: str) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            "api_key": self._tavily_key,
            "query": query,
            "max_results": count,
            "search_depth": "basic",
        }
        if date_range in _TAVILY_RANGE:
            payload["time_range"] = _TAVILY_RANGE[date_range]
        data = self._http.post_json(TAVILY_URL, payload)
        return [{"url": row.get("url"), "title": row.get("title", ""),
                 "snippet": row.get("content", "")}
                for row in data.get("results", [])[:count]]

    def _brave(self, query: str, count: int,
               date_range: str) -> list[dict[str, Any]]:
        params = {"q": query, "count": str(count)}
        freshness = {"day": "pd", "week": "pw", "month": "pm",
                     "year": "py"}.get(date_range)
        if freshness:
            params["freshness"] = freshness
        url = f"{BRAVE_URL}?{urllib.parse.urlencode(params)}"
        data = self._http.get_json(
            url, headers={"X-Subscription-Token": self._brave_key,
                          "Accept": "application/json"})
        rows = data.get("web", {}).get("results", [])
        return [{"url": row.get("url"), "title": row.get("title", ""),
                 "snippet": _strip_tags(row.get("description", ""))}
                for row in rows[:count]]

    def _bing(self, query: str, count: int,
              date_range: str) -> list[dict[str, Any]]:
        # Degraded mode: Bing News RSS first (topical, dated, with
        # snippets); the HTML results page only if the feed is empty.
        from tools.sentiment import parse_news_rss

        url = ("https://www.bing.com/news/search?"
               + urllib.parse.urlencode({"q": query, "format": "rss"}))
        xml_text = self._http.get_text(
            url, headers={"User-Agent": BROWSER_USER_AGENT,
                          "Accept-Language": "en-US,en;q=0.9"})
        results = []
        for article in parse_news_rss(xml_text):
            if not article["title"]:
                continue
            source = article.get("source") or "source not named by feed"
            date = (article.get("published_at") or "")[:10]
            snippet = article.get("description", "")
            results.append({
                "url": article["url"],
                "title": article["title"],
                "snippet": f"{snippet} ({source}, {date})".strip(),
            })
            if len(results) >= count:
                break
        if results:
            return results
        params = {"q": query, "count": str(max(count, 10))}
        page_url = f"{BING_URL}?{urllib.parse.urlencode(params)}"
        freshness = _BING_FRESHNESS.get(date_range)
        if freshness:
            page_url += f"&filters={freshness}"
        page = self._http.get_text(
            page_url, headers={"User-Agent": BROWSER_USER_AGENT,
                               "Accept-Language": "en-US,en;q=0.9"})
        return parse_bing_results(page, count)
