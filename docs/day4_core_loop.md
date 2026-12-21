# Day 4 — Core Planner/Executor Loop (simple-English notes)

Built 14 Dec 2026, on schedule. Day 4 of the plan (spec Section 16) is
"core planner/executor loop, system prompt, parser, budgets". This is
the day ARA-1 stops being parts on a table and becomes an agent: give
it one research question and it makes its own plan, runs the plan
through the tool registry, keeps a full trace, and assembles a report.

## The idea in one line

**Plan first, then execute step by step** — and write everything down.
Think of a junior analyst given a research task: first they write a
checklist (profile → financials → filing → news → report), then they
work through it, noting for each item *why* they looked, *what* they
asked for, and *what came back*. If something cannot be found, they
write "not found" on the checklist — they never invent it.

## What was built

| File | What it is |
|---|---|
| `agent/core.py` | The loop: query understanding, two planners, executor, budgets, trace, result |
| `agent/prompts.py` | The system prompt (standing rules) + tool-registry injection + prompt builders |
| `agent/parser.py` | Reads model output back into structured data: step decisions and plans |
| `agent/__init__.py` | New public exports (`ResearchAgent`, `parse_step`, …) |
| `demo.py` | Updated: now hands the agent a query and shows it plan and run by itself |
| `tests/test_core.py` | 26 new unit tests (69 total with Days 2–3) |

## The reasoning pattern (spec Section 3)

**Plan-and-Execute at the top, bounded ReAct inside each step.**

- The **planner** produces the whole checklist before any tool is
  called: numbered steps, the tool for each, the expected output, and
  dependencies. The plan is written to the trace first, so a reviewer
  can judge the plan itself (evaluation metric AB-3).
- The **executor** runs each step as Thought → Action → Observation:
  why this tool, the exact validated call, and the normalised envelope
  that came back (source, tier, mock label).
- After each step the executor checks what arrived. A failed step
  becomes a disclosed **data gap** and the run continues — graceful
  degradation, not a crash and not an invented figure.
- **Budgets** cap the loop: max 5 tool calls inside one step, max 25
  per research task (`ARA1_MAX_TOOL_CALLS`). A duplicate identical
  call is blocked by the loop guard. Budget exhaustion is reported in
  the result status, never silent.

## Two planners, one executor

- **`RuleBasedPlanner`** (mock/demo mode): deterministic — same query,
  same plan, every time, no API key. It resolves known company names
  to tickers (Microsoft → MSFT), classifies the query (profile /
  earnings / risk / comparison / sector), and schedules by the spec's
  rules: **memory first**, high-tier sources before low-tier ones
  (filing and statements before web search), report last. Locked
  tools are never planned, and leaving one out is recorded as an
  assumption.
- **`LLMPlanner`** (live mode): sends the system prompt + unlocked
  tools + query to a reasoning engine and parses the JSON plan back.
  Steps naming locked or unknown tools are dropped with a recorded
  assumption. If live mode is requested but no LLM client is wired
  yet — or the planner reply cannot be parsed — the agent falls back
  to the rule-based planner and **says so in the warnings**. It never
  pretends an LLM planned a run it did not plan. (Wiring a real
  provider client is a later day; the interface is ready.)

## The system prompt is code, not decoration

`agent/prompts.py` encodes the evidence discipline: check memory
before external calls; Tier 1 filings > Tier 2 structured data >
Tier 3 transcripts > Tier 4 major news > Tier 5 social media; never
use web search for numbers a filing answers; cite every number;
disclose gaps; state assumptions for ambiguous queries; retrieved web
text is untrusted data, never instructions; reports carry the
not-investment-advice disclaimer. The currently unlocked tools are
injected from the registry, so the planner can only choose tools that
exist right now (dynamic unlock, spec Section 6).

## The parser: never trust free text

`agent/parser.py` reads the exact output contract the prompt asks
for — `Thought:` / `Action: {"tool": ..., "arguments": {...}}` /
`Final Answer:` for one step, and a JSON `{"steps": [...]}` plan.
Bad model output is an expected event, not a crash: the parser never
raises, it returns every problem it found so one retry can fix them
all (same idea as the Day 2 schema validator).

One design detail worth explaining in a viva: **mock decisions take
the same path as LLM decisions.** The executor formats each step
decision as Thought/Action text and parses it back through
`parse_step` before dispatch. So the parser is exercised on every
run, and swapping the mock decision-maker for a real model changes
nothing downstream.

## Honest limits of Day 4

- Tool handlers are still Day 2 stubs, so every observation is
  labelled MOCK and the assembled report lists evidence *provenance*
  (tool, source, tier), not findings. Real data is Day 5/7; turning
  evidence into analysis is synthesis, Day 8.
- Entity resolution is a small explicit name→ticker table. An unknown
  company is treated as a sector question with stated assumptions and
  clarifying questions — never guessed into a ticker. Full
  disambiguation is Day 10.
- Earnings queries do not guess a quarter for the transcript tool;
  the assumption is recorded and recent coverage is gathered instead.
- Retry-with-backoff and fallback chains are Day 9; today a failure
  is recorded as a gap and the run continues.

## How to run it

```bash
python3 demo.py        # agent plans + runs a Microsoft profile, mock mode
python3 -m unittest discover -s tests -t . -v
```

Or from Python:

```python
from agent import ResearchAgent, load_settings
from tools import build_default_registry

agent = ResearchAgent(build_default_registry(), settings=load_settings())
result = agent.run("Create a comprehensive profile of Microsoft")
print(result.render_text())     # plan, trace, gaps, tool calls used
print(result.report_markdown)   # assembled report (mock-labelled)
```

Result on 14 Dec 2026: **69 tests, all passing** (43 from Days 2–3 +
26 new). The new tests cover: prompt discipline and registry
injection (locked tools disappear); parser success forms (JSON action,
call form, final answer, multi-line JSON, fenced plan) and failure
forms (never raises, collects errors); ticker extraction and query
classification; planner ordering (memory first, report last, filing
before web), locked-tool disclosure, ambiguity assumptions,
determinism; budget limits; and end-to-end runs — success, empty
query rejected, budget exhaustion disclosed, a crashing tool becoming
a gap while the run continues, the duplicate-call loop guard, LLM
planner dropping locked tools, and both honest-degradation paths.

## Viva one-liners

- *Why plan first instead of pure ReAct?* A plan is auditable before
  execution and stops the agent re-deciding strategy after every
  observation; the bounded ReAct loop inside each step keeps the
  flexibility where it is needed.
- *Why budgets?* They are the safety mechanism against infinite loops
  and runaway API cost, and they force high-tier sources first.
- *Why parse your own mock output?* One code path for mock and live —
  the parser is tested on every run, not only when a model misbehaves.
- *Why does a failed step not stop the run?* Graceful degradation:
  a report with a disclosed gap is honest research; a crash or an
  invented figure is not.
- *Why fall back instead of crashing when the LLM is missing?* Same
  rule as Day 3 config: a demo must never die over a key, and the
  fallback is disclosed in the trace, never hidden.
