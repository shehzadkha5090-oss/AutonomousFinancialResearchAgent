"""Parser for reasoning-engine output (spec Sections 3 and 5).

The core loop never trusts free text. Whatever the reasoning engine
produces — a live LLM today, the deterministic mock planner's formatted
decision in demo mode — passes through this module and comes out as
structured data, or as a list of problems the executor can react to.

Two shapes are parsed, matching the output contract in
``agent/prompts.py``:

* **A step decision** (:func:`parse_step`)::

      Thought: I need the audited annual filing before news commentary.
      Action: {"tool": "sec_filing_search",
               "arguments": {"ticker": "MSFT", "filing_type": "10-K"}}

  or, when no tool is needed::

      Thought: The evidence is sufficient.
      Final Answer: <report text>

  A convenience form ``Action: sec_filing_search({"ticker": "MSFT"})``
  is also accepted, because models produce it often.

* **A plan** (:func:`parse_plan`): a JSON object with a ``steps`` list,
  optionally wrapped in a ```json code fence or surrounded by prose.

Design rules:

* **Never raise on model output.** Bad output is an expected event in
  an agent loop, not a crash. Every failure returns ``errors`` the
  executor records as an observation and can retry from (spec
  Section 10: a malformed call is returned to the executor to correct).
* **Collect every problem**, like the Day 2 schema validator, so one
  retry can fix everything at once.
* **No silent invention.** Missing arguments stay missing; the registry
  validator downstream will reject the call with its own message.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

_THOUGHT_RE = re.compile(r"^\s*Thought:\s*(.*)$", re.IGNORECASE | re.MULTILINE)
_ACTION_RE = re.compile(r"^\s*Action:\s*(.+)$", re.IGNORECASE | re.MULTILINE)
_FINAL_RE = re.compile(r"^\s*Final Answer:\s*(.*)$", re.IGNORECASE | re.MULTILINE | re.DOTALL)
_CALL_FORM_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*\((.*)\)\s*$", re.DOTALL)
_CODE_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


@dataclass
class ToolCall:
    """One structured tool call extracted from model output."""

    tool: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class StepDecision:
    """Parsed result of one ReAct decision.

    Exactly one of ``action`` / ``final_answer`` is set on success.
    On failure both are ``None`` and ``errors`` explains why.
    """

    thought: str = ""
    action: ToolCall | None = None
    final_answer: str | None = None
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors and (self.action is not None or self.final_answer is not None)


@dataclass
class ParsedPlan:
    """Parsed planner output: raw step dicts plus stated assumptions.

    Steps stay as plain dicts here; ``agent/core.py`` turns them into
    typed ``PlanStep`` objects after checking them against the registry.
    """

    steps: list[dict[str, Any]] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors and bool(self.steps)


def _extract_json_object(text: str) -> tuple[Any, str | None]:
    """Best-effort JSON extraction: raw, code-fenced, or embedded.

    Returns ``(value, None)`` on success, ``(None, error)`` otherwise.
    """
    candidates = [text.strip()]
    fence = _CODE_FENCE_RE.search(text)
    if fence:
        candidates.insert(0, fence.group(1).strip())
    # Embedded object inside prose: first "{" to last "}".
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        candidates.append(text[start : end + 1])

    last_error = "no JSON object found"
    for candidate in candidates:
        if not candidate:
            continue
        try:
            return json.loads(candidate), None
        except json.JSONDecodeError as exc:
            last_error = f"invalid JSON: {exc.msg} (line {exc.lineno}, column {exc.colno})"
    return None, last_error


def parse_step(text: str) -> StepDecision:
    """Parse one Thought/Action or Thought/Final Answer decision."""
    if not isinstance(text, str) or not text.strip():
        return StepDecision(errors=["empty model output: expected Thought plus Action or Final Answer"])

    decision = StepDecision()
    thought_match = _THOUGHT_RE.search(text)
    if thought_match:
        decision.thought = thought_match.group(1).strip()

    final_match = _FINAL_RE.search(text)
    action_match = _ACTION_RE.search(text)

    if final_match and not action_match:
        decision.final_answer = final_match.group(1).strip()
        if not decision.final_answer:
            decision.errors.append("Final Answer is present but empty")
        return decision

    if not action_match:
        decision.errors.append("no Action or Final Answer line found")
        return decision

    raw_action = action_match.group(1).strip()
    # An Action may span lines when the JSON is pretty-printed: if the
    # first line alone is not complete JSON, take everything from the
    # Action marker to the end of the text (or to Final Answer).
    if raw_action.startswith("{") and not raw_action.rstrip().endswith("}"):
        tail = text[action_match.start(1) :]
        final_in_tail = _FINAL_RE.search(tail)
        if final_in_tail:
            tail = tail[: final_in_tail.start()]
        raw_action = tail.strip()

    call, error = _parse_action(raw_action)
    if error:
        decision.errors.append(error)
    else:
        decision.action = call
    return decision


def _parse_action(raw: str) -> tuple[ToolCall | None, str | None]:
    """Parse the payload after ``Action:`` into a ToolCall."""
    if raw.startswith("{"):
        value, error = _extract_json_object(raw)
        if error:
            return None, f"Action is not valid JSON: {error}"
        if not isinstance(value, dict):
            return None, "Action JSON must be an object with 'tool' and 'arguments'"
        tool = value.get("tool") or value.get("name")
        if not isinstance(tool, str) or not tool.strip():
            return None, "Action JSON is missing a string 'tool' name"
        arguments = value.get("arguments", value.get("args", {}))
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return None, "Action 'arguments' must be a JSON object"
        return ToolCall(tool=tool.strip(), arguments=arguments), None

    call_match = _CALL_FORM_RE.match(raw)
    if call_match:
        tool, raw_args = call_match.group(1), call_match.group(2).strip()
        if not raw_args:
            return ToolCall(tool=tool, arguments={}), None
        value, error = _extract_json_object(raw_args)
        if error or not isinstance(value, dict):
            return None, f"arguments for {tool}(...) must be a JSON object"
        return ToolCall(tool=tool, arguments=value), None

    return None, (
        "unrecognised Action format: expected "
        '\'{"tool": ..., "arguments": {...}}\' or \'tool_name({...})\''
    )


def parse_plan(text: str) -> ParsedPlan:
    """Parse planner output into step dicts and assumptions.

    Accepts the contract shape ``{"steps": [...], "assumptions": [...]}``
    and, leniently, a bare JSON list of steps.
    """
    if not isinstance(text, str) or not text.strip():
        return ParsedPlan(errors=["empty planner output: expected a JSON plan"])

    value, error = _extract_json_object(text) if "{" in text else (None, "no JSON object found")
    if error and "[" in text:
        # Bare list form: [...] with no surrounding object.
        start, end = text.find("["), text.rfind("]")
        if end > start:
            try:
                value, error = json.loads(text[start : end + 1]), None
            except json.JSONDecodeError as exc:
                error = f"invalid JSON: {exc.msg}"
    if error:
        return ParsedPlan(errors=[f"plan is not valid JSON: {error}"])

    plan = ParsedPlan()
    if isinstance(value, list):
        raw_steps, raw_assumptions = value, []
    elif isinstance(value, dict):
        raw_steps = value.get("steps")
        raw_assumptions = value.get("assumptions", [])
        if raw_steps is None:
            plan.errors.append("plan JSON is missing the 'steps' list")
            raw_steps = []
    else:
        return ParsedPlan(errors=["plan JSON must be an object with a 'steps' list"])

    if not isinstance(raw_steps, list):
        plan.errors.append("'steps' must be a list")
        raw_steps = []
    if isinstance(raw_assumptions, list):
        plan.assumptions = [str(item) for item in raw_assumptions]
    elif raw_assumptions:
        plan.errors.append("'assumptions' must be a list of strings")

    for index, step in enumerate(raw_steps, start=1):
        if not isinstance(step, dict):
            plan.errors.append(f"step {index}: must be an object")
            continue
        tool = step.get("tool")
        if not isinstance(tool, str) or not tool.strip():
            plan.errors.append(f"step {index}: missing a string 'tool' name")
            continue
        arguments = step.get("arguments", {})
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            plan.errors.append(f"step {index}: 'arguments' must be an object")
            continue
        depends_on = step.get("depends_on", [])
        if not isinstance(depends_on, list) or not all(
            isinstance(item, int) and not isinstance(item, bool) for item in depends_on
        ):
            plan.errors.append(f"step {index}: 'depends_on' must be a list of step numbers")
            depends_on = []
        plan.steps.append(
            {
                "description": str(step.get("description") or f"Call {tool}"),
                "tool": tool.strip(),
                "arguments": arguments,
                "expected_output": str(step.get("expected_output") or ""),
                "depends_on": depends_on,
            }
        )

    if not plan.steps and not plan.errors:
        plan.errors.append("plan contains no steps")
    return plan
