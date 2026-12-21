# Day 3 — Environment, Configuration and Logging (simple-English notes)

Built 13 Dec 2026, on schedule. Day 3 of the plan (spec Section 16) is
"environment, configuration, logging, README setup instructions". The
goal: **any reviewer can clone this project and run it for free**, and
the agent can explain how it is configured without ever exposing a
secret.

## The idea in one line

One module reads all settings (`agent/config.py`), one module sets up
all logging (`agent/logging_setup.py`), and the README tells a new
person exactly how to install, configure and test the project.
Nothing else in the code touches environment variables directly.

Think of a restaurant: config is the manager who holds the keys and
the rule book; logging is the order book where every action is written
down; the README is the sign on the door telling customers how to come
in.

## What was built

| File | What it is |
|---|---|
| `agent/config.py` | `load_settings()` → one `Settings` object: keys, mode, budgets, log options |
| `agent/logging_setup.py` | Console + optional JSON-file logging, `get_logger()`, `log_event()` |
| `agent/__init__.py` | Public exports (`load_settings`, `setup_logging`, …) |
| `.env.example` | Annotated template of every variable; copy to `.env` |
| `requirements.txt` | Dependencies grouped and explained (core / memory / data / testing / optional) |
| `README.md` | Full setup instructions, configuration table, test + smoke-check commands |
| `tests/test_config.py` | 20 new unit tests (43 total with Day 2) |

`requirements.txt` and `.env.example` already existed from Day 1;
today they were completed and polished — every variable documented,
and one real fix: the template previously said `ARA1_MODE=mock`, which
would have forced mock mode even after adding a key. It now says
`auto`, with the three modes explained.

## Mock mode — the most important idea

Every API key is optional. The mode setting (`ARA1_MODE`) decides
whether the LLM "brain" is used:

- **`auto`** (default): use the LLM if a key is present, otherwise
  run the deterministic demo planner. This is the normal setting.
- **`mock`**: always the demo planner, even if a key exists. Good for
  reproducible demos and tests — same input, same plan, every time.
- **`live`**: ask for the LLM. If no key is set, the agent does **not
  crash** — it falls back to mock mode and records a warning. A demo
  must never die because a trial key expired (spec Section 13).

Mock mode is not fake data. The planner is rule-based instead of
model-based, but tools still call real free sources (SEC EDGAR,
yfinance) and every number in a report still comes from a tool with a
citation. Only the paid reasoning layer is removed.

## How settings are loaded

1. Values in the real environment win.
2. Otherwise, values from a `.env` file are used.
3. Otherwise, safe defaults apply (mock-capable, 25 tool calls,
   INFO logging, 5-minute cache, 30-second request timeout).

If `python-dotenv` is installed it reads the `.env` file (spec
Section 14); if not, a small built-in parser does the same job. That
means configuration — and the whole test-suite — runs on a bare
Python install with zero packages. Bad values fail loudly with a
clear message (`ARA1_MODE must be one of mock, auto, live`), because
a typo in configuration should be caught at startup, not halfway
through a research run.

## Secret safety (spec Section 14)

- Keys live only in environment variables / `.env`; `.env` is
  git-ignored and never committed.
- Printing a `Settings` object never shows key values (they are
  excluded from `repr`).
- `settings.summary()` reports only *whether* each key is present —
  safe to log at startup.
- `settings.redact(text)` scrubs known key values out of any text,
  e.g. a provider error message, before it reaches a log or trace.

## Logging — two audiences

- **Console:** short human lines to follow a run live, e.g.
  `2026-12-13T10:16:06Z INFO ara1.smoke run_started mode=mock`.
- **File (optional, `ARA1_LOG_FILE`):** one JSON object per line, so
  traces can be filtered and counted by machine later — evaluation
  (Day 11) and the trace gallery (Day 14) will read these instead of
  scraping prose.

Events are logged with stable names plus fields:
`log_event(logger, "plan_created", steps=6)`. Timestamps are UTC
ISO-8601, the same format as the tool envelope's `retrieved_at` from
Day 2, so a log line and a tool result can be lined up by time.
Setup is *idempotent* — calling it twice replaces handlers instead of
doubling every line (a classic notebook/test annoyance).

## README setup instructions

The README now walks a reviewer through: prerequisite (Python 3.11+),
clone, virtual environment (Linux/macOS and Windows commands),
`pip install -r requirements.txt`, optional `.env` copy, a table of
every configuration variable with its default, how to run the tests,
and a copy-paste smoke check that prints the settings summary, the 12
tool names, and one mock tool call. It also states honestly that the
core agent loop arrives Day 4 — no invented run command.

## How to run the tests

From the project root:

```bash
python3 -m unittest discover -s tests -t . -v
```

Result on 13 Dec 2026: **43 tests, all passing** (23 Day 2 tool
tests + 20 new). The new tests cover: no keys → mock; key + auto →
live; mock forced even with a key; live without a key degrades with a
warning instead of crashing; invalid mode/log-level/numbers rejected;
defaults and numeric overrides; search providers ordered best-first;
`repr`/`summary()` never contain a key; `redact()` scrubs keys;
`.env` file read with real environment winning; missing `.env` is
fine; logging setup idempotent; JSON log lines written to file with
event + fields; bad log level rejected.

## Viva one-liners

- *Why is every key optional?* A reviewer must be able to verify the
  project for free; mock mode removes only the paid reasoning layer,
  never the evidence.
- *Why degrade instead of crash when live mode has no key?* Graceful
  degradation is a brief requirement — a missing key is a disclosed
  limitation, not a fatal error.
- *Why one config module?* One doorway again (same idea as the tool
  registry): validation, defaults and secret-handling in exactly one
  place.
- *Why JSON log lines as well as console lines?* Humans read the
  console; evaluation counts events in the file. Same events, two
  formats.
- *Why a built-in .env parser if python-dotenv exists?* So config and
  tests run from a bare clone with zero installs — the free-stack
  rule applied to our own tooling.
