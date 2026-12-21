"""ARA-1 tools package: the twelve-tool registry (spec Section 6).

Day 2: schemas in ``tools/schemas/``, validation/cache/rate-limit/dispatch
in ``tools/tool_registry.py``, stub handlers in ``tools/stubs.py``.
Day 5: real EDGAR / financial-data / web-search / sentiment handlers
behind the same registry contract, assembled by
``tools.live.build_live_registry``. Day 7 completed the set:
transcript, company profile, peer comparison, calculator,
fact-checker and report generator are real too, so the live
registry has no stubs left. ``build_default_registry`` stays
all-stub and network-free for tests and the mock demo.
"""

from tools.live import build_live_registry
from tools.stubs import build_default_registry
from tools.tool_registry import ToolDefinition, ToolRegistry, validate_against_schema

__all__ = [
    "ToolDefinition",
    "ToolRegistry",
    "build_default_registry",
    "build_live_registry",
    "validate_against_schema",
]
