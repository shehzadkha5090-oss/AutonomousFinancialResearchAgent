"""News sentiment (Day 5) - real headlines, scored locally.

Headlines come from Bing News RSS (free, no key): title, source,
publication date and link per article. Scoring is local, as the spec
requires (Section 13): VADER when ``vaderSentiment`` is installed,
otherwise a small built-in finance-aware lexicon scorer with
negation handling, so the tool works from a bare clone either way.
The payload names the method actually used - a lexicon score must
never masquerade as a model score.

Sentiment is Tier 4 context (spec Section 9.1): it measures the tone
of coverage, it never proves a financial claim. The synthesis stage
uses it for sentiment-fact alignment (Section 9.3), which is exactly
where a divergence between cheerful headlines and weak margins
becomes a finding.
"""

from __future__ import annotations

import math
import re
import urllib.parse
import warnings
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any

from tools.http_client import BROWSER_USER_AGENT, HttpClient

BING_NEWS_RSS = "https://www.bing.com/news/search"

# Finance-headline lexicon: word -> valence in roughly [-3, 3],
# following VADER's scale so both scorers feed the same normaliser.
_LEXICON: dict[str, float] = {
    # positive
    "beat": 2.0, "beats": 2.0, "surge": 2.4, "surges": 2.4, "soar": 2.6,
    "soars": 2.6, "rally": 2.0, "rallies": 2.0, "growth": 1.6,
    "grows": 1.6, "profit": 1.8, "profits": 1.8, "record": 1.8,
    "strong": 1.8, "upgrade": 2.0, "upgraded": 2.0, "bullish": 2.2,
    "gain": 1.8, "gains": 1.8, "rise": 1.6, "rises": 1.6, "jump": 2.0,
    "jumps": 2.0, "win": 1.8, "wins": 1.8, "breakthrough": 2.4,
    "exceeds": 2.0, "exceeded": 2.0, "outperform": 2.0, "boost": 1.8,
    "boosts": 1.8, "optimistic": 1.8, "success": 2.0, "successful": 2.0,
    "expansion": 1.2, "expands": 1.2, "dividend": 0.8, "buyback": 1.0,
    "innovation": 1.2, "leader": 1.0, "best": 1.6, "top": 0.8,
    "positive": 1.8, "improve": 1.6, "improves": 1.6, "recovery": 1.6,
    "rebound": 1.8, "momentum": 1.2, "demand": 0.6,
    # negative
    "miss": -2.0, "misses": -2.0, "missed": -2.0, "plunge": -2.6,
    "plunges": -2.6, "fall": -1.6, "falls": -1.6, "drop": -1.8,
    "drops": -1.8, "decline": -1.8, "declines": -1.8, "loss": -2.0,
    "losses": -2.0, "weak": -1.8, "downgrade": -2.0, "downgraded": -2.0,
    "bearish": -2.2, "lawsuit": -2.0, "probe": -1.8, "investigation": -1.8,
    "fraud": -2.8, "bankruptcy": -3.0, "layoffs": -2.0, "cut": -1.2,
    "cuts": -1.2, "warns": -1.6, "warning": -1.6, "risk": -1.0,
    "risks": -1.0, "concern": -1.2, "concerns": -1.2, "fear": -1.8,
    "fears": -1.8, "crisis": -2.6, "slump": -2.2, "slowdown": -1.8,
    "negative": -1.8, "fail": -2.0, "fails": -2.0, "failure": -2.0,
    "recall": -1.8, "penalty": -1.8, "fine": -1.2, "debt": -0.6,
    "struggle": -1.8, "struggles": -1.8, "struggling": -1.8,
    "disappointing": -2.0, "worst": -2.2, "crash": -2.8,
    "selloff": -2.2, "uncertainty": -1.2, "delay": -1.2, "delays": -1.2,
    "outage": -1.8, "disrupts": -1.6, "disrupted": -1.6, "hack": -2.0,
    "hacked": -2.0, "attackers": -1.6, "breach": -2.2, "flaw": -1.4,
    "downtime": -1.8, "canceled": -1.2, "cancelled": -1.2,
    "antitrust": -1.4, "tariff": -1.0, "tariffs": -1.0, "shortage": -1.4,
}

_NEGATIONS = {"not", "no", "never", "without", "fails", "fail",
              "n't", "cannot", "can't", "won't", "doesn't", "didn't"}
_INTENSIFIERS = {"very": 1.3, "strongly": 1.3, "sharply": 1.4,
                 "significantly": 1.3, "massively": 1.5, "slightly": 0.7}


def lexicon_score(text: str) -> float:
    """Compound sentiment in [-1, 1] from the built-in lexicon.

    VADER-style normalisation: ``x / sqrt(x^2 + 15)`` over the summed
    valences, with a three-word negation window and intensifiers.
    """
    words = re.findall(r"[a-z']+", text.lower())
    total = 0.0
    for index, word in enumerate(words):
        valence = _LEXICON.get(word)
        if valence is None:
            continue
        window = words[max(0, index - 3):index]
        if any(w in _NEGATIONS for w in window):
            valence *= -0.74  # VADER's negation scalar
        for w in window:
            if w in _INTENSIFIERS:
                valence *= _INTENSIFIERS[w]
        total += valence
    if total == 0.0:
        return 0.0
    return total / math.sqrt(total * total + 15.0)


_VADER_ANALYZER: Any = None


def _vader_score(text: str) -> float | None:
    global _VADER_ANALYZER
    if _VADER_ANALYZER is None:
        try:
            from vaderSentiment.vaderSentiment import (
                SentimentIntensityAnalyzer)
        except ImportError:
            return None
        # vaderSentiment 3.3.2 loads its lexicon with codecs.open(),
        # deprecated on Python 3.14. Filter only that one upstream
        # warning, only while the analyzer is constructed (once,
        # then cached); every other warning still surfaces.
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message=r"codecs\.open\(\) is deprecated.*",
                category=DeprecationWarning)
            _VADER_ANALYZER = SentimentIntensityAnalyzer()
    return _VADER_ANALYZER.polarity_scores(text)["compound"]


def score_text(text: str) -> tuple[float, str]:
    """(compound score in [-1, 1], method actually used)."""
    vader = _vader_score(text)
    if vader is not None:
        return vader, "vader"
    return lexicon_score(text), "builtin_finance_lexicon"


def label_for(score: float) -> str:
    if score >= 0.1:
        return "positive"
    if score <= -0.1:
        return "negative"
    return "neutral"


def parse_news_rss(xml_text: str) -> list[dict[str, Any]]:
    """Bing News RSS items -> {title, url, source, published_at}."""
    root = ET.fromstring(xml_text)
    articles = []
    for item in root.iter("item"):
        def field(tag: str) -> str:
            element = item.find(tag)
            return (element.text or "").strip() if element is not None else ""

        published = None
        raw_date = field("pubDate")
        if raw_date:
            try:
                published = parsedate_to_datetime(raw_date)
                if published.tzinfo is None:
                    published = published.replace(tzinfo=timezone.utc)
            except (TypeError, ValueError):
                published = None
        # Bing puts the outlet in a namespaced <News:Source> element;
        # match by local name so plain <source> feeds work too.
        source = field("source")
        if not source:
            for element in item.iter():
                if element.tag.rsplit("}", 1)[-1].lower() == "source":
                    source = (element.text or "").strip()
                    break
        articles.append({
            "title": field("title"),
            "description": field("description"),
            "url": field("link"),
            "source": source or None,
            "published_at": published.isoformat() if published else None,
            "_published_dt": published,
        })
    return articles


class NewsSentimentClient:
    """``news_sentiment`` handler: Bing News headlines + local scoring."""

    def __init__(self, http: HttpClient):
        self._http = http

    def news_sentiment(self, args: dict[str, Any]) -> dict[str, Any]:
        query = args["query"]
        num_articles = args.get("num_articles", 20)
        lookback_days = args.get("lookback_days", 30)
        url = (f"{BING_NEWS_RSS}?"
               + urllib.parse.urlencode({"q": query, "format": "rss"}))
        xml_text = self._http.get_text(
            url, headers={"User-Agent": BROWSER_USER_AGENT,
                          "Accept-Language": "en-US,en;q=0.9"})
        cutoff = datetime.now(timezone.utc) - timedelta(days=lookback_days)
        articles: list[dict[str, Any]] = []
        method = "builtin_finance_lexicon"
        for article in parse_news_rss(xml_text):
            published = article.pop("_published_dt")
            if published is not None and published < cutoff:
                continue
            if not article["title"]:
                continue
            # Score headline + summary: headlines alone are often
            # valence-free ("Meta and Microsoft Went Down Again")
            # while the summary carries the tone.
            score, method = score_text(
                article["title"] + ". " + article.get("description", ""))
            articles.append({
                **article,
                "sentiment_score": round(score, 4),
                "sentiment": label_for(score),
            })
            if len(articles) >= num_articles:
                break
        overall = (sum(a["sentiment_score"] for a in articles)
                   / len(articles)) if articles else None
        return {
            "mock": False,
            "query": query,
            "num_articles": num_articles,
            "lookback_days": lookback_days,
            "articles_found": len(articles),
            "articles": articles,
            "overall_sentiment": label_for(overall) if overall is not None
                                 else None,
            "sentiment_score": round(overall, 4) if overall is not None
                               else None,
            "scoring_method": method,
            "source_url": url,
            "note": ("Live Bing News headlines scored locally "
                     f"({method}). Tier 4 tone-of-coverage context only; "
                     "sentiment never proves a financial claim."
                     + ("" if articles else
                        " No articles inside the lookback window - "
                        "reported as a gap, not as neutral sentiment.")),
        }
