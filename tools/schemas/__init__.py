"""Loader for the twelve tool JSON schemas (architecture spec, Section 6).

Each ``<tool_name>.json`` file in this package follows the OpenAI
function-calling convention::

    {"name": ..., "description": ..., "parameters": {JSON Schema object}}

The description is written for the planner model: when to use the tool
and when not to. ``parameters`` always sets ``additionalProperties: false``
so a hallucinated argument is rejected instead of silently ignored.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SCHEMA_DIR = Path(__file__).resolve().parent

#: The twelve tools from Section 6 of the architecture specification, in order.
TOOL_NAMES: tuple[str, ...] = (
    "sec_filing_search",
    "web_search",
    "earnings_transcript",
    "financial_data_api",
    "news_sentiment",
    "vector_db_search",
    "vector_db_store",
    "company_profile",
    "peer_comparison",
    "report_generator",
    "fact_checker",
    "calculation_engine",
)


def load_schema(name: str) -> dict[str, Any]:
    """Load one tool schema by name. Raises ``FileNotFoundError`` if absent."""
    path = SCHEMA_DIR / f"{name}.json"
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def load_schemas() -> dict[str, dict[str, Any]]:
    """Load all twelve schemas, keyed by tool name, in spec order."""
    return {name: load_schema(name) for name in TOOL_NAMES}


__all__ = ["SCHEMA_DIR", "TOOL_NAMES", "load_schema", "load_schemas"]
