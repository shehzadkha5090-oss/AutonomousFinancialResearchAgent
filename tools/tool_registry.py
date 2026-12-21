"""Tool registry for ARA-1 (architecture spec, Section 6).

The registry is the single doorway between the agent and its twelve tools.
It holds each tool's metadata (name, planner-facing description, JSON input
schema, source label, reliability tier), validates inputs against the schema
*before* execution, enforces a per-tool rate limit and an in-memory cache,
dispatches to the handler, and always returns the common envelope::

    {
        "tool":             str,          # which tool produced this
        "source":           str,          # where the data came from
        "retrieved_at":     str,          # ISO-8601 UTC timestamp
        "reliability_tier": int,          # 1 (SEC filing) .. 5 (social media)
        "data":             dict | None,  # payload on success, else None
        "error":            dict | None,  # None on success, else {code, message, details}
        "cached":           bool,         # True if served from the cache
        "mock":             bool,         # True while a stub handler produced the data
    }

The envelope is what makes synthesis, fact-checking and graceful
degradation possible: downstream modules never need to know which API
produced a result, only how much to trust it and how fresh it is.

Tool failures never raise to the caller - an unknown tool, invalid input,
a rate-limit refusal and a handler crash all come back as an envelope with
``error`` set. Only programming errors in registry setup itself (for
example registering the same name twice) raise.

Validation is a small dependency-free validator for the JSON Schema subset
our schemas use: ``required``, ``type``, ``enum``, ``minimum``/``maximum``,
``minLength``/``maxLength``, ``minItems``/``maxItems``, ``items``,
``properties`` and ``additionalProperties`` (``False`` or a sub-schema).
``requirements.txt`` has no JSON-Schema library and the free-stack rule
says not to add a heavy dependency for a subset this small.
"""

from __future__ import annotations

import json
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

#: A handler receives the validated arguments and returns the data payload.
#: It may raise; the registry converts the exception into an error envelope.
Handler = Callable[[dict[str, Any]], dict[str, Any]]

_JSON_TYPES: dict[str, type | tuple[type, ...]] = {
    "object": dict,
    "array": list,
    "string": str,
    "boolean": bool,
    "null": type(None),
}


def _type_matches(value: Any, expected: str) -> bool:
    """Check one JSON Schema ``type``. Note: ``bool`` is not a number here.

    In Python ``True`` is an instance of ``int``, so without the explicit
    guard a boolean would pass as an integer argument - a classic bug.
    """
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    python_type = _JSON_TYPES.get(expected)
    return python_type is not None and isinstance(value, python_type)


def validate_against_schema(value: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Validate ``value`` against the supported JSON Schema subset.

    Returns a list of human-readable problems; an empty list means valid.
    Every problem is collected (not just the first) so the planner can fix
    all of them in one retry.
    """
    errors: list[str] = []

    expected_type = schema.get("type")
    if expected_type is not None and not _type_matches(value, expected_type):
        errors.append(f"{path}: expected type {expected_type}, got {type(value).__name__}")
        return errors  # deeper checks would only add noise

    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} is not one of {schema['enum']}")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: {value} is below minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: {value} is above maximum {schema['maximum']}")

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: shorter than minLength {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{path}: longer than maxLength {schema['maxLength']}")

    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: fewer than minItems {schema['minItems']}")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: more than maxItems {schema['maxItems']}")
        item_schema = schema.get("items")
        if item_schema is not None:
            for index, item in enumerate(value):
                errors.extend(validate_against_schema(item, item_schema, f"{path}[{index}]"))

    if isinstance(value, dict):
        properties: dict[str, Any] = schema.get("properties", {})
        for required_key in schema.get("required", []):
            if required_key not in value:
                errors.append(f"{path}: missing required property '{required_key}'")
        additional = schema.get("additionalProperties", True)
        for key, item in value.items():
            if key in properties:
                errors.extend(validate_against_schema(item, properties[key], f"{path}.{key}"))
            elif additional is False:
                errors.append(f"{path}: unexpected property '{key}'")
            elif isinstance(additional, dict):
                errors.extend(validate_against_schema(item, additional, f"{path}.{key}"))

    return errors


@dataclass
class ToolDefinition:
    """Everything the registry knows about one tool."""

    name: str
    description: str
    parameters: dict[str, Any]  # JSON Schema for the arguments object
    handler: Handler
    source: str  # human-readable origin label for the envelope
    reliability_tier: int  # 1 (best) .. 5, per spec Section 9.1
    mock: bool = False  # True while the handler is a Day-2 stub
    cacheable: bool = True  # writes (vector_db_store) must not be cached
    rate_limit: int = 60  # max handler executions per window
    rate_window_seconds: float = 60.0
    _call_times: deque[float] = field(default_factory=deque, repr=False)


class ToolRegistry:
    """Holds the tools, validates, caches, rate-limits and dispatches.

    Tools can be registered and unregistered at runtime, which is how the
    agent "unlocks" tools dynamically (for example, only offering
    ``report_generator`` once evidence exists) - spec Section 6.
    """

    def __init__(
        self,
        cache_ttl_seconds: float = 300.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._tools: dict[str, ToolDefinition] = {}
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}
        self._cache_ttl = cache_ttl_seconds
        self._clock = clock  # injectable so tests control time

    # -- registration ----------------------------------------------------

    def register(self, definition: ToolDefinition) -> None:
        """Add a tool. Raises ``ValueError`` on a duplicate name."""
        if definition.name in self._tools:
            raise ValueError(f"tool already registered: {definition.name}")
        if not 1 <= definition.reliability_tier <= 5:
            raise ValueError(f"reliability_tier must be 1..5, got {definition.reliability_tier}")
        self._tools[definition.name] = definition

    def unregister(self, name: str) -> bool:
        """Remove a tool (dynamic lock). Returns False if it was not present.

        Cached results for the tool are dropped too, so a locked tool can
        never answer from cache.
        """
        if self._tools.pop(name, None) is None:
            return False
        prefix = f"{name}:"
        for key in [k for k in self._cache if k.startswith(prefix)]:
            del self._cache[key]
        return True

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def __len__(self) -> int:
        return len(self._tools)

    # -- planner-facing descriptions --------------------------------------

    def list_tools(self) -> list[str]:
        """Names of the currently unlocked tools, in registration order."""
        return list(self._tools)

    def describe_tools(self) -> list[dict[str, Any]]:
        """Tool definitions for planner injection (OpenAI function format).

        The planner sees name, description and parameter schema only -
        never the handler, source or tier, which are registry concerns.
        """
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            }
            for tool in self._tools.values()
        ]

    def get_schema(self, name: str) -> dict[str, Any] | None:
        """The full schema dict for one tool, or None if not registered."""
        tool = self._tools.get(name)
        if tool is None:
            return None
        return {"name": tool.name, "description": tool.description, "parameters": tool.parameters}

    # -- validation --------------------------------------------------------

    def validate(self, name: str, arguments: Any) -> list[str]:
        """Validate arguments for ``name`` without executing anything."""
        tool = self._tools.get(name)
        if tool is None:
            return [f"unknown tool: {name}"]
        if not isinstance(arguments, dict):
            return [f"$: expected type object, got {type(arguments).__name__}"]
        return validate_against_schema(arguments, tool.parameters)

    # -- dispatch ----------------------------------------------------------

    def call(self, name: str, arguments: dict[str, Any] | None = None,
             *, use_cache: bool = True) -> dict[str, Any]:
        """Validate, rate-limit, dispatch and wrap the result in an envelope.

        Never raises for a tool failure; inspect ``envelope["error"]``.
        """
        arguments = {} if arguments is None else arguments
        tool = self._tools.get(name)
        if tool is None:
            return self._envelope(name, "registry", 5, None,
                                  {"code": "unknown_tool",
                                   "message": f"no such tool: {name}",
                                   "details": {"available": self.list_tools()}})

        problems = self.validate(name, arguments)
        if problems:
            return self._envelope(name, tool.source, tool.reliability_tier, None,
                                  {"code": "validation_error",
                                   "message": "arguments failed schema validation",
                                   "details": problems},
                                  mock=tool.mock)

        cache_key = f"{name}:{json.dumps(arguments, sort_keys=True, default=str)}"
        if use_cache and tool.cacheable:
            hit = self._cache.get(cache_key)
            if hit is not None and self._clock() - hit[0] < self._cache_ttl:
                envelope = dict(hit[1])
                envelope["cached"] = True
                return envelope

        if not self._rate_limit_allows(tool):
            return self._envelope(name, tool.source, tool.reliability_tier, None,
                                  {"code": "rate_limited",
                                   "message": (f"{name} exceeded {tool.rate_limit} calls per "
                                               f"{tool.rate_window_seconds:g}s; retry later"),
                                   "details": None},
                                  mock=tool.mock)

        try:
            data = tool.handler(dict(arguments))
        except Exception as exc:  # handler crash -> error envelope, never raise
            return self._envelope(name, tool.source, tool.reliability_tier, None,
                                  {"code": "tool_error",
                                   "message": f"{type(exc).__name__}: {exc}",
                                   "details": None},
                                  mock=tool.mock)

        envelope = self._envelope(name, tool.source, tool.reliability_tier, data, None,
                                  mock=tool.mock)
        if tool.cacheable:
            self._cache[cache_key] = (self._clock(), envelope)
        return envelope

    # ``dispatch`` reads better at some call sites; same operation.
    dispatch = call

    def clear_cache(self) -> None:
        """Drop every cached result (for example at a new session)."""
        self._cache.clear()

    # -- internals ---------------------------------------------------------

    def _rate_limit_allows(self, tool: ToolDefinition) -> bool:
        """Sliding-window guard. Only real handler executions count;
        cache hits and validation failures never reach this check."""
        now = self._clock()
        window_start = now - tool.rate_window_seconds
        while tool._call_times and tool._call_times[0] <= window_start:
            tool._call_times.popleft()
        if len(tool._call_times) >= tool.rate_limit:
            return False
        tool._call_times.append(now)
        return True

    @staticmethod
    def _envelope(tool_name: str, source: str, tier: int, data: Any,
                  error: dict[str, Any] | None, *, mock: bool = False) -> dict[str, Any]:
        return {
            "tool": tool_name,
            "source": source,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "reliability_tier": tier,
            "data": data,
            "error": error,
            "cached": False,
            "mock": mock,
        }
