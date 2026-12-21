"""Configuration for ARA-1 (architecture spec, Sections 13-14).

One place reads the environment, so no other module touches
``os.environ`` directly. Design rules, straight from the spec:

* **Every key is optional.** With no API keys at all the agent runs in
  deterministic demo/mock mode against free sources (SEC EDGAR,
  yfinance, local Chroma). A reviewer can clone and run for free.
* **Secrets are never shown.** Key fields are excluded from ``repr``,
  :meth:`Settings.summary` reports only *whether* a key is present,
  and :meth:`Settings.redact` scrubs known key values out of any text
  (for example an error message) before it reaches a log or trace.
* **No hard dependency on python-dotenv.** If it is installed we use
  it (spec Section 14); if not, a small built-in ``.env`` parser does
  the same job, so configuration and the test-suite run on a bare
  Python install. Real environment variables always win over ``.env``.

Mode semantics (``ARA1_MODE``):

``mock``
    Force demo mode: rule-based planner, no LLM calls, even if a key
    is present. Useful for reproducible demos and tests.
``auto`` (default)
    Use the LLM if a key is present, otherwise mock mode.
``live``
    Ask for the LLM. If no key is present we do **not** crash: the
    agent degrades to mock mode and records a warning, because a
    demo must never die on submission day over a missing key
    (spec Section 13).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

#: Values accepted for ARA1_MODE.
VALID_MODES = ("mock", "auto", "live")

#: Values accepted for ARA1_LOG_LEVEL (stdlib logging level names).
VALID_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")

DEFAULT_SEC_USER_AGENT = "ARA1-ResearchAgent contact@example.com"


class ConfigError(ValueError):
    """Raised when an environment value is present but unusable."""


@dataclass(frozen=True)
class Settings:
    """Resolved agent configuration. Build via :func:`load_settings`."""

    # --- LLM reasoning engine (optional; blank means mock mode) ---
    openai_api_key: str = field(default="", repr=False)
    anthropic_api_key: str = field(default="", repr=False)

    # --- Search / news providers (optional free tiers) ---
    tavily_api_key: str = field(default="", repr=False)
    brave_search_api_key: str = field(default="", repr=False)
    newsapi_key: str = field(default="", repr=False)
    serpapi_key: str = field(default="", repr=False)

    # --- Financial data secondary source (optional free tier) ---
    alpha_vantage_api_key: str = field(default="", repr=False)

    # --- SEC EDGAR: no key, but a declared User-Agent is required ---
    sec_edgar_user_agent: str = DEFAULT_SEC_USER_AGENT

    # --- Agent behaviour ---
    mode: str = "auto"                 # requested mode: mock | auto | live
    max_tool_calls: int = 25           # per research run (budget, Day 4)
    log_level: str = "INFO"
    log_file: str = ""                 # blank = console only
    cache_ttl_seconds: int = 300       # tool-result cache (Day 2 registry)
    request_timeout_seconds: float = 30.0

    #: Non-fatal problems found while loading (e.g. live -> mock).
    warnings: tuple[str, ...] = ()

    # ------------------------------------------------------------------
    # Derived state
    # ------------------------------------------------------------------
    @property
    def llm_provider(self) -> str | None:
        """Which LLM provider a key exists for, if any (OpenAI first)."""
        if self.openai_api_key:
            return "openai"
        if self.anthropic_api_key:
            return "anthropic"
        return None

    @property
    def has_llm_key(self) -> bool:
        return self.llm_provider is not None

    @property
    def mock_mode(self) -> bool:
        """True when the deterministic demo planner should be used."""
        if self.mode == "mock":
            return True
        # auto/live both need a key; without one we degrade to mock.
        return not self.has_llm_key

    @property
    def effective_mode(self) -> str:
        """The mode the agent will actually run in: ``mock`` or ``live``."""
        return "mock" if self.mock_mode else "live"

    @property
    def search_providers(self) -> tuple[str, ...]:
        """Search/news providers with a key configured, best first."""
        providers = []
        if self.tavily_api_key:
            providers.append("tavily")
        if self.brave_search_api_key:
            providers.append("brave")
        if self.newsapi_key:
            providers.append("newsapi")
        if self.serpapi_key:
            providers.append("serpapi")
        return tuple(providers)

    def _secret_values(self) -> tuple[str, ...]:
        return tuple(
            value
            for value in (
                self.openai_api_key,
                self.anthropic_api_key,
                self.tavily_api_key,
                self.brave_search_api_key,
                self.newsapi_key,
                self.serpapi_key,
                self.alpha_vantage_api_key,
            )
            if value
        )

    def redact(self, text: str) -> str:
        """Remove any configured key value from ``text`` (spec S14)."""
        for secret in self._secret_values():
            text = text.replace(secret, "***")
        return text

    def summary(self) -> dict:
        """Log-safe snapshot: presence booleans only, never key values."""
        return {
            "requested_mode": self.mode,
            "effective_mode": self.effective_mode,
            "llm_provider": self.llm_provider,
            "search_providers": list(self.search_providers),
            "alpha_vantage_configured": bool(self.alpha_vantage_api_key),
            "sec_edgar_user_agent": self.sec_edgar_user_agent,
            "max_tool_calls": self.max_tool_calls,
            "log_level": self.log_level,
            "log_file": self.log_file or None,
            "cache_ttl_seconds": self.cache_ttl_seconds,
            "request_timeout_seconds": self.request_timeout_seconds,
            "warnings": list(self.warnings),
        }


# ----------------------------------------------------------------------
# Loading
# ----------------------------------------------------------------------

def _parse_env_file(path: Path) -> dict[str, str]:
    """Minimal ``.env`` parser (fallback when python-dotenv is absent).

    Supports ``KEY=value``, ``#`` comments, blank lines, an optional
    ``export `` prefix and single/double-quoted values. Deliberately
    small: our ``.env.example`` uses nothing fancier.
    """
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        key, sep, value = line.partition("=")
        if not sep:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def _load_dotenv(path: Path) -> dict[str, str]:
    """Read ``.env`` values without mutating ``os.environ``."""
    try:
        from dotenv import dotenv_values  # type: ignore[import-not-found]
    except ImportError:
        return _parse_env_file(path)
    return {k: v for k, v in dotenv_values(path).items() if v is not None}


def _as_int(env: Mapping[str, str], name: str, default: int) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a whole number, got {raw!r}") from None
    if value <= 0:
        raise ConfigError(f"{name} must be positive, got {value}")
    return value


def _as_float(env: Mapping[str, str], name: str, default: float) -> float:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a number, got {raw!r}") from None
    if value <= 0:
        raise ConfigError(f"{name} must be positive, got {value}")
    return value


def load_settings(
    env: Mapping[str, str] | None = None,
    dotenv_path: str | Path | None = ".env",
) -> Settings:
    """Build :class:`Settings` from the environment plus an optional .env.

    Precedence: values already in ``env`` (default ``os.environ``)
    beat values from the ``.env`` file. Pass ``dotenv_path=None`` to
    skip the file entirely (tests do this), or pass an explicit
    mapping as ``env`` to load from a fixed set of values.
    """
    merged: dict[str, str] = {}
    if dotenv_path is not None:
        merged.update(_load_dotenv(Path(dotenv_path)))
    merged.update(os.environ if env is None else env)

    def get(name: str) -> str:
        return merged.get(name, "").strip()

    warnings: list[str] = []

    mode = get("ARA1_MODE").lower() or "auto"
    if mode not in VALID_MODES:
        raise ConfigError(
            f"ARA1_MODE must be one of {', '.join(VALID_MODES)}, got {mode!r}"
        )

    log_level = get("ARA1_LOG_LEVEL").upper() or "INFO"
    if log_level not in VALID_LOG_LEVELS:
        raise ConfigError(
            "ARA1_LOG_LEVEL must be one of "
            f"{', '.join(VALID_LOG_LEVELS)}, got {log_level!r}"
        )

    settings = Settings(
        openai_api_key=get("OPENAI_API_KEY"),
        anthropic_api_key=get("ANTHROPIC_API_KEY"),
        tavily_api_key=get("TAVILY_API_KEY"),
        brave_search_api_key=get("BRAVE_SEARCH_API_KEY"),
        newsapi_key=get("NEWSAPI_KEY"),
        serpapi_key=get("SERPAPI_KEY"),
        alpha_vantage_api_key=get("ALPHA_VANTAGE_API_KEY"),
        sec_edgar_user_agent=get("SEC_EDGAR_USER_AGENT") or DEFAULT_SEC_USER_AGENT,
        mode=mode,
        max_tool_calls=_as_int(merged, "ARA1_MAX_TOOL_CALLS", 25),
        log_level=log_level,
        log_file=get("ARA1_LOG_FILE"),
        cache_ttl_seconds=_as_int(merged, "ARA1_CACHE_TTL_SECONDS", 300),
        request_timeout_seconds=_as_float(
            merged, "ARA1_REQUEST_TIMEOUT_SECONDS", 30.0
        ),
    )

    if mode == "live" and not settings.has_llm_key:
        warnings.append(
            "ARA1_MODE=live but no OPENAI_API_KEY or ANTHROPIC_API_KEY "
            "is set; running in mock mode instead."
        )
    if warnings:
        # Settings is frozen; rebuild with the warnings attached.
        settings = Settings(
            **{**settings.__dict__, "warnings": tuple(warnings)}
        )
    return settings
