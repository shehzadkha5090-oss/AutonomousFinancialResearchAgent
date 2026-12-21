"""Structured logging for ARA-1 (architecture spec, Sections 5 and 14).

Two audiences, two formats, one setup call:

* **Console** — short human lines a reviewer can follow live:
  ``2026-12-13T10:15:00Z INFO  agent.core  plan_created steps=6``
* **Log file (optional)** — one JSON object per line, so traces can be
  filtered and counted by machine later (evaluation, Day 11; trace
  gallery, Day 14) instead of scraped out of prose.

Usage::

    from agent.config import load_settings
    from agent.logging_setup import get_logger, log_event, setup_logging

    settings = load_settings()
    setup_logging(settings)
    logger = get_logger(__name__)
    log_event(logger, "run_started", mode=settings.effective_mode)
    logger.info("plain messages work too")

Rules baked in here:

* **Idempotent.** Calling :func:`setup_logging` twice replaces our
  handlers instead of stacking duplicates (no doubled lines when a
  notebook or test re-runs setup).
* **UTC timestamps** in ISO-8601, matching the tool-envelope
  ``retrieved_at`` format from Day 2, so log lines and envelopes can
  be lined up.
* **No secrets.** Callers log events and counts, never key values;
  :meth:`agent.config.Settings.redact` exists for scrubbing text
  that came from outside (e.g. a provider error message) before it
  is logged.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agent.config import Settings

#: Root logger for the whole project; module loggers hang below it
#: (``ara1.agent.core``, ``ara1.tools.registry``, ...).
ROOT_LOGGER_NAME = "ara1"

_HANDLER_MARKER = "_ara1_handler"


class JsonFormatter(logging.Formatter):
    """Format each record as a single JSON object (one line)."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        event = getattr(record, "event", None)
        if event:
            payload["event"] = event
        fields = getattr(record, "fields", None)
        if fields:
            payload["fields"] = fields
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class ConsoleFormatter(logging.Formatter):
    """Short human format: time, level, logger, message, key=value pairs."""

    def format(self, record: logging.LogRecord) -> str:
        timestamp = datetime.fromtimestamp(
            record.created, tz=timezone.utc
        ).strftime("%Y-%m-%dT%H:%M:%SZ")
        line = (
            f"{timestamp} {record.levelname:<7} "
            f"{record.name}  {record.getMessage()}"
        )
        fields = getattr(record, "fields", None)
        if fields:
            pairs = " ".join(f"{key}={value}" for key, value in fields.items())
            line = f"{line}  {pairs}"
        if record.exc_info:
            line = f"{line}\n{self.formatException(record.exc_info)}"
        return line


def setup_logging(
    settings: Settings | None = None,
    *,
    level: str | None = None,
    log_file: str | Path | None = None,
) -> logging.Logger:
    """Configure the ``ara1`` logger tree and return the root logger.

    With no arguments this reads level/file from ``settings`` if
    given, else defaults to INFO on the console only. Explicit
    ``level``/``log_file`` arguments win over ``settings`` (tests use
    this). Safe to call repeatedly.
    """
    resolved_level = level or (settings.log_level if settings else "INFO")
    numeric_level = logging.getLevelName(resolved_level.upper())
    if not isinstance(numeric_level, int):
        raise ValueError(f"unknown log level: {resolved_level!r}")

    resolved_file = log_file
    if resolved_file is None and settings is not None and settings.log_file:
        resolved_file = settings.log_file

    root = logging.getLogger(ROOT_LOGGER_NAME)
    root.setLevel(numeric_level)
    root.propagate = False  # our handlers only; no double output

    # Replace (never stack) handlers we installed on an earlier call.
    for handler in list(root.handlers):
        if getattr(handler, _HANDLER_MARKER, False):
            root.removeHandler(handler)
            handler.close()

    console = logging.StreamHandler(sys.stderr)
    console.setFormatter(ConsoleFormatter())
    setattr(console, _HANDLER_MARKER, True)
    root.addHandler(console)

    if resolved_file:
        path = Path(resolved_file)
        if path.parent and not path.parent.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(path, encoding="utf-8")
        file_handler.setFormatter(JsonFormatter())
        setattr(file_handler, _HANDLER_MARKER, True)
        root.addHandler(file_handler)

    return root


def get_logger(name: str) -> logging.Logger:
    """Module logger under the ``ara1`` tree.

    ``get_logger(__name__)`` inside ``agent/core.py`` gives
    ``ara1.agent.core``; names already starting with ``ara1`` are
    returned unchanged.
    """
    if name == ROOT_LOGGER_NAME or name.startswith(ROOT_LOGGER_NAME + "."):
        return logging.getLogger(name)
    return logging.getLogger(f"{ROOT_LOGGER_NAME}.{name}")


def log_event(
    logger: logging.Logger,
    event: str,
    *,
    level: int = logging.INFO,
    **fields: Any,
) -> None:
    """Log a structured event: a stable name plus key=value fields.

    The event name becomes the message (readable on console) and is
    also carried separately in JSON output, so traces can be counted
    by event type during evaluation.
    """
    logger.log(level, event, extra={"event": event, "fields": fields})
