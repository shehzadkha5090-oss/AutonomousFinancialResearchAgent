"""Tiny HTTP layer for the Day 5 real integrations.

Standard library only (``urllib``), for the same reason as Days 2-4:
the whole system must run and test from a bare clone with no
``pip install`` and no API keys. ``httpx`` stays in
``requirements.txt`` as an optional convenience, but nothing here
depends on it.

The transport is injectable: a callable
``transport(url, headers, timeout) -> (status, text)``. Tests pass a
fake transport serving recorded-shape fixtures, so the integration
logic (parsing, period selection, scoring) is unit-tested with zero
network. Live runs use :func:`urllib_transport`.

Errors raise :class:`HttpError` with the status attached; the tool
registry converts handler exceptions into error envelopes, so a dead
source becomes a disclosed data gap, never a crash (spec Section 10).
Retry-with-backoff, fallback chains and the circuit breaker live one
level up in ``agent/reliability.py`` (Day 8), where the executor can
spend budget on them visibly; this layer does one honest attempt and
reports what happened.
"""

from __future__ import annotations

import urllib.error
import urllib.request
from typing import Callable

#: transport(url, headers, timeout_seconds) -> (status_code, body_text)
Transport = Callable[[str, dict[str, str], float], tuple[int, str]]

DEFAULT_USER_AGENT = "ARA1-ResearchAgent contact@example.com"
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 ARA1-ResearchAgent"
)


class HttpError(RuntimeError):
    """A request failed: HTTP error status, or no response at all."""

    def __init__(self, message: str, status: int | None = None, url: str = ""):
        super().__init__(message)
        self.status = status
        self.url = url


def urllib_transport(url: str, headers: dict[str, str],
                     timeout: float) -> tuple[int, str]:
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            body = response.read().decode(charset, errors="replace")
            return response.status, body
    except urllib.error.HTTPError as exc:
        # A 4xx/5xx is still an answer; hand the status to the caller.
        body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        return exc.code, body
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HttpError(f"request failed for {url}: {exc}", url=url) from exc


def urllib_post_transport(url: str, headers: dict[str, str],
                          payload: bytes, timeout: float) -> tuple[int, str]:
    request = urllib.request.Request(url, data=payload, headers=headers,
                                     method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return response.status, response.read().decode(
                charset, errors="replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        return exc.code, body
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise HttpError(f"request failed for {url}: {exc}", url=url) from exc


#: post_transport(url, headers, payload_bytes, timeout) -> (status, text)
PostTransport = Callable[[str, dict[str, str], bytes, float], tuple[int, str]]


class HttpClient:
    """GET/POST helper with a declared User-Agent and honest failures."""

    def __init__(self, transport: Transport | None = None,
                 user_agent: str = DEFAULT_USER_AGENT,
                 timeout: float = 30.0,
                 post_transport: PostTransport | None = None):
        self._transport = transport or urllib_transport
        self._post_transport = post_transport or urllib_post_transport
        self.user_agent = user_agent
        self.timeout = timeout

    def get_text(self, url: str, headers: dict[str, str] | None = None) -> str:
        merged = {"User-Agent": self.user_agent,
                  "Accept-Encoding": "identity"}
        if headers:
            merged.update(headers)
        status, body = self._transport(url, merged, self.timeout)
        if status != 200:
            raise HttpError(
                f"GET {url} returned HTTP {status}", status=status, url=url)
        return body

    def get_json(self, url: str, headers: dict[str, str] | None = None):
        import json

        text = self.get_text(url, headers=headers)
        try:
            return json.loads(text)
        except ValueError as exc:
            raise HttpError(
                f"GET {url} did not return valid JSON: {exc}",
                url=url) from exc

    def post_json(self, url: str, payload: dict,
                  headers: dict[str, str] | None = None):
        """POST a JSON body, parse a JSON reply (Tavily search)."""
        import json

        merged = {"User-Agent": self.user_agent,
                  "Content-Type": "application/json",
                  "Accept-Encoding": "identity"}
        if headers:
            merged.update(headers)
        status, body = self._post_transport(
            url, merged, json.dumps(payload).encode("utf-8"), self.timeout)
        if status != 200:
            raise HttpError(
                f"POST {url} returned HTTP {status}", status=status, url=url)
        try:
            return json.loads(body)
        except ValueError as exc:
            raise HttpError(
                f"POST {url} did not return valid JSON: {exc}",
                url=url) from exc
