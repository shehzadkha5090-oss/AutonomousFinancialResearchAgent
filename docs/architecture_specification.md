# Agent Architecture Specification — ARA-1

## Autonomous Financial Research Agent with Multi-Source Synthesis

**Author:** Khurram Shehzad Khan
**Programme:** BS Artificial Intelligence, University of Haripur
**Project:** ZeTheta Agentic AI Role, Project 1A
**Version:** Day 1 architecture specification, 11 December 2026
**Project window:** Started 11 December 2026; target completion 26 December 2026; extended date 10 January 2027

---

## 1. Purpose of This Document

This document is the Day 1 architecture specification for ARA-1, an autonomous financial
research agent. It records the design decisions I am making before writing the main code:
the reasoning pattern, the tool registry, the memory system, the retrieval pipeline, the
synthesis and conflict-resolution logic, the error-handling strategy, and the evaluation
framework. Writing the specification first is deliberate. In an agentic system, most failures
are not coding failures; they are design failures — a tool that is described vaguely and is
therefore called at the wrong time, a memory layer that stores everything and retrieves
nothing useful, or a report generator that writes fluently about numbers nobody verified.
Deciding these questions on paper, against the requirements in the project brief, is cheaper
than discovering them on Day 12 during stress testing.

The specification follows the structure of the brief (Parts A–F) so that a reviewer can trace
every requirement to a design decision. Where I have corrected an error found in the brief
itself, I say so explicitly and cross-reference `ERROR_LOG.md`. Where I have chosen a free or
local alternative to a paid service suggested in the brief, I explain why, because the choice
affects reproducibility: a reviewer must be able to run this agent without buying anything.

## 2. Problem Statement and Scenario

The brief places me as Lead AI Agent Architect at QuantumEdge Research, a fictional
quantitative research firm that wants the industry's first fully autonomous investment
research platform. The thesis behind the firm is simple: a large share of junior analyst work
is repeatable, data-intensive research — pull the latest 10-K, extract the risk factors,
compare earnings against consensus, check what management said on the call, scan the news,
compute the ratios, and write it up in a standard structure. That workflow is exactly the
kind of multi-step, tool-using, judgement-requiring task that modern LLM agents are built
for, provided the agent is grounded in retrieved evidence rather than in the model's memory
of its training data.

The core problem is therefore not "can an LLM write about Tesla?" — it plainly can. The
problem is: **can a system receive a research query, formulate its own plan, gather data
from several independent sources, notice when those sources disagree, resolve the
disagreement in a defensible way, recover when a data source fails, and produce a structured
report in which every numerical claim can be traced back to a source — all without a human
guiding it step by step?**

That framing drives every architectural choice below. Three failure modes matter more than
all others in financial research:

1. **Hallucination.** A fluent report containing an invented revenue figure is worse than no
   report, because a reader may act on it. The brief sets the targets at below 2%
   hallucination and above 70% tool efficiency; my design treats citation discipline as a
   hard constraint, not a formatting preference. No number enters the final report unless a
   tool returned it and the trace records where it came from.
2. **Silent gaps.** If the SEC tool times out and the agent simply writes the report without
   the filing, the reader cannot tell what is missing. The agent must degrade gracefully:
   try fallbacks, and if data is still unavailable, say so in the report.
3. **Unresolved contradiction.** Financial sources routinely disagree — a news article says
   a company is struggling while its financial statements show growth. Presenting both
   claims side by side without analysis is not research. The agent needs an explicit
   source-reliability hierarchy and a conflict-resolution protocol.

The Research Quality Board in the scenario evaluates the agent on accuracy (40%), insight
(35%), and systems quality (25%). My architecture is weighted accordingly: verification and
grounding first, synthesis second, engineering robustness throughout.

## 3. Chosen Reasoning Pattern: Plan-and-Execute with a ReAct Executor

The brief offers two candidate patterns: ReAct (Reasoning + Acting, Yao et al. 2022), where
the agent alternates Thought → Action → Observation one step at a time, and Plan-and-Execute,
where a planner first produces a complete research plan and an executor then carries it out.

**I am implementing a hybrid: Plan-and-Execute at the top level, with a bounded ReAct loop
inside each plan step.**

The rationale is practical. Pure ReAct is flexible but wasteful: on a complex query such as
comparing the cloud divisions of Amazon, Microsoft, and Google (Challenge 4), a step-by-step
agent tends to re-decide its strategy after every observation, calls `web_search` for things
a structured API would answer better, and can loop. Pure Plan-and-Execute is efficient and
auditable — a human reviewer can read the plan before execution — but rigid: if step 1
reveals that a company has restructured its segments, the remaining steps may be wrong.

The hybrid gets both properties:

- The **planner** receives the analysed query and produces a structured plan: numbered
  steps, the tool intended for each step, the expected output, and dependencies between
  steps. The plan is written to the trace log before any tool is called, which makes the
  agent's intentions inspectable — important for the trace gallery deliverable.
- The **executor** runs each plan step as a small ReAct loop with a strict iteration budget
  (default maximum 5 tool calls per step, 25 per research task). Within a step it can adapt:
  if the SEC filing search returns nothing for the requested year, it can retry with the most
  recent filing, or fall back to the financial data tool, and it records why.
- After each step, a **plan check** compares what was actually gathered against what the
  step was supposed to gather. If a material gap or surprise appears — for example, a
  restatement, an acquisition, or a missing earnings transcript — the planner revises the
  remaining steps. Revisions are logged with their reason, so planning quality (metric AB-3)
  can be evaluated rather than assumed.
- A **termination condition** ends the loop when every plan step is satisfied or has failed
  through its full fallback chain, or when the global tool-call budget is exhausted. The
  budget is a safety mechanism against infinite loops and runaway API costs, and it forces
  the agent to prioritise high-tier sources first.

This design also maps cleanly onto the module structure in the brief: `agent/core.py` owns
the planner/executor loop, `agent/prompts.py` owns the system prompt and tool-registry
injection, `agent/parser.py` extracts structured tool calls and reasoning traces from model
output, and `agent/query_analyzer.py` plus `agent/disambiguation.py` handle the front end
described next.

## 4. Query Analysis and Disambiguation

Research queries arrive in very different shapes. "Create a comprehensive profile of
Microsoft Corporation" (Challenge 1) is precise. "What's happening with the banks?"
(Challenge 6) is not. Treating both the same way would either over-engineer the first or
produce a vague, unfocused answer to the second.

The query analyser therefore classifies every incoming query before planning:

- **Type:** company profile, earnings analysis, risk assessment, comparison, investigative
  (contradiction), sector/thematic, or full investment report.
- **Entities:** company names and tickers mentioned, resolved to canonical tickers where
  possible (for example "Google" → GOOGL, with the ambiguity against GOOG noted).
- **Complexity and ambiguity score:** how many entities, how open-ended the question is,
  and whether key parameters (time period, geography, sector segment) are missing.
- **Temporal sensitivity:** whether the answer depends on very recent events, which changes
  how much weight news tools receive relative to filings.

For ambiguous queries, the disambiguation module follows the brief's approach: identify the
most likely interpretation, document the assumptions explicitly, and proceed with a focused
analysis rather than refusing. For "What's happening with the banks?", ARA-1 will state its
assumptions in the report itself — for example, large US banks, the most recent quarter,
credit quality and earnings as the focus — and will record the clarifying questions it would
have asked a human requester. Transparency about assumptions is scored in Challenge 6, so
the assumptions are part of the deliverable, not an internal detail. Historical context is
also checked: the same words can mean different events in different years, and the analyser
attaches a date interpretation to the query before retrieval begins.

## 5. Cognitive Loop, Step by Step

One research task flows through the system as follows:

1. **Intake.** The raw query enters the query analyser; entities, type, ambiguity, and
   temporal sensitivity are extracted. Long-term memory is checked first
   (`vector_db_search`) so the agent does not re-research what it already knows — this is
   both an efficiency measure and the behaviour metric AB-4 is meant to reward.
2. **Planning.** The planner produces the step list, choosing tools from the registry based
   on their descriptions, expected reliability, and cost. High-tier sources (SEC filings,
   structured financial data) are scheduled before low-tier ones (general web search).
3. **Execution.** Each step runs its bounded ReAct loop: Thought (what is needed and why
   this tool), Action (a validated tool call), Observation (the normalised result, tagged
   with source, date, and reliability tier). Every Thought, Action, and Observation is
   appended to the trace and to short-term memory.
4. **Verification during execution.** Numerical claims that will appear in the report are
   passed to `fact_checker` as they are gathered, not only at the end, so a wrong figure is
   caught while alternative sources are still cheap to query.
5. **Synthesis.** The synthesis engine groups evidence by theme, applies the reliability
   hierarchy, resolves conflicts (Section 9), and builds the analytical narrative —
   including cross-source observations, which are what separate a research report from a
   summary.
6. **Report generation.** `report_generator` fills the template for the query type
   (executive summary, company overview, financial analysis, competitive positioning, risk
   assessment, outlook, methodology notes), inserting citations for every factual claim and
   a data-gaps section listing anything that could not be retrieved.
7. **Self-check and memory write-back.** Before delivery, a verification pass re-reads the
   draft against the gathered evidence (the chain-of-verification pattern). Key findings are
   then stored to long-term memory with metadata, and the episode — which tools worked,
   which failed, how recovery went — is written to episodic memory.

## 6. Tool Registry: Twelve Tools

The brief requires a minimum of ten tools and describes twelve. I will implement all twelve,
because the Full Stack badge rewards using the complete registry across the eight challenges,
and because each tool maps to a real step in the junior-analyst workflow. A tool is defined
by a name, a description written for the model (when and why to use it, and when not to), a
JSON input schema following the OpenAI function-calling convention, and a normalised output
shape. The registry (`tools/tool_registry.py`) holds the metadata, validates inputs against
the schema before execution, dispatches the call, enforces rate limits and caching, and
returns results in a common envelope: `source`, `retrieved_at`, `reliability_tier`,
`data`, and `error` (null on success). The common envelope is what makes synthesis,
fact-checking, and graceful degradation possible — downstream modules never need to know
which API produced a result, only how much to trust it and how fresh it is.

| # | Tool | Purpose | Key inputs | Output | Free data source in this build |
|---|------|---------|-----------|--------|-------------------------------|
| 1 | `sec_filing_search` | Retrieve SEC filings (10-K, 10-Q, 8-K, DEF 14A) | ticker, filing_type, year (optional) | Filing text, filing date, accession number | SEC EDGAR full-text search (efts.sec.gov), free, no key, 10 req/s with a declared User-Agent |
| 2 | `web_search` | Current news, analysis, commentary | query, num_results, date_range | URL / title / snippet list | Tavily or Brave free tier if a key is supplied; otherwise a clearly-labelled mock/search fallback |
| 3 | `earnings_transcript` | Earnings call transcript for a quarter | ticker, quarter, year | Transcript text with speaker labels | Public transcript pages (e.g. Motley Fool / Seeking Alpha public summaries) via polite scraping; mock fallback |
| 4 | `financial_data_api` | Income statement, balance sheet, cash flow, ratios | ticker, statement_type, period, years | Structured JSON statements | `yfinance` (free, unofficial Yahoo Finance wrapper); Alpha Vantage free tier (25 req/day) as optional secondary |
| 5 | `news_sentiment` | Sentiment of recent news about a company/topic | query, num_articles, lookback_days | Sentiment scores, summaries, overall sentiment | News headlines from web search / NewsAPI free tier, scored locally with TextBlob/VADER |
| 6 | `vector_db_search` | Search long-term memory before external calls | query, top_k, filter | Document chunks with similarity scores | Local Chroma collection |
| 7 | `vector_db_store` | Store findings for future sessions | content, metadata (ticker, date, source_type) | Confirmation with document ID | Local Chroma collection |
| 8 | `company_profile` | Sector, industry, market cap, executives, description | ticker | Structured profile JSON | `yfinance` company info, cross-checked against EDGAR company facts |
| 9 | `peer_comparison` | Identify peers and compare metrics | ticker, num_peers, metrics | Peer matrix with rankings | Curated peer sets per sector + `yfinance` metrics for each peer |
| 10 | `report_generator` | Format findings into the report template | template, sections, sources | Markdown research report with citations | Local templating (no external service) |
| 11 | `fact_checker` | Cross-reference a claim against independent sources | claim, sources (optional) | Verdict, evidence, confidence score | Re-query of EDGAR / financial data / web search, compared by tier |
| 12 | `calculation_engine` | Ratios, growth rates, margins, basic DCF, statistics | calculation_type, inputs | Result with intermediate steps shown | Local Python (no external service) |

Tool-selection discipline matters as much as the tools themselves. The system prompt encodes
the anti-patterns named in the brief: do not call `web_search` for structured numbers that
`financial_data_api` or `sec_filing_search` answers authoritatively; do not re-research a
company already in long-term memory without checking memory first; do not accept a critical
numerical claim from a single low-tier source without `fact_checker`; and prefer one
well-scoped call that returns a full statement over five calls that each return one ratio.
These rules are also what the evaluation framework measures through tool efficiency (AB-1):
a call is "useful" only if its result is cited in the final report.

Two implementation notes follow from the free-stack decision. First, `yfinance` is
unofficial and can be rate-limited or blocked; the financial-data tool therefore caches
aggressively, backs off on failure, and can fall back to extracting figures from EDGAR
filings (Section 10). Second, earnings transcripts are the hardest free source: full
transcripts often sit behind paywalls, so the tool is designed to return the best publicly
available text with its source labelled honestly, and the synthesis engine weights it as
Tier 3 (management commentary) rather than pretending it is a filing.

## 7. Three-Layer Memory Architecture

An agent without memory re-researches Microsoft from zero every time it is asked. ARA-1
implements the three layers described in the brief, each with a distinct job:

**Short-term (working) memory** is the current session: the query, the plan, every
Thought–Action–Observation trace, and intermediate findings. Its constraint is the model's
context window. The context manager (`memory/context_manager.py`) handles this with three
techniques: summarising completed plan steps into compact findings once the next step
begins; selective retention, keeping exact figures, dates, and citations verbatim while
compressing narrative text; and chunking large tool outputs (a 10-K risk-factor section can
be tens of thousands of words) so only the relevant sections enter the context, with the
full text stored in long-term memory for later retrieval. Context is budgeted roughly as
the brief suggests: about 40% primary data, 30% supporting evidence, 20% system prompt and
tool descriptions, 10% generation space.

**Long-term (semantic) memory** persists across sessions in a local Chroma vector database
(`memory/vector_store.py`). Findings are embedded with `sentence-transformers/all-MiniLM-L6-v2`
(384 dimensions, runs locally, free) and stored with metadata: ticker, source type, source
date, confidence, session ID, and a verified flag set only after fact-checking. Chunking
respects document structure rather than fixed character counts: SEC filings are chunked by
section and then by individual risk factor or discussion topic; earnings transcripts by
speaker turn, keeping each Q&A pair together; news by paragraph with the headline attached;
financial statements are stored as structured JSON and retrieved by metadata filter, not by
semantic search, because numbers should be looked up exactly, not approximately. Challenge 7
(sector themes from memory) is the direct test of this layer: the agent must answer from what
it stored during Challenges 1–6, using web search only as a supplement.

**Episodic memory** (`memory/episodic.py`) records process experience rather than facts:
which tools produced cited results for which query types, which fallback chains were needed,
where the planner revised its plan and whether the revision helped, and which error patterns
recurred. It is stored as structured JSON lines, one episode per research task. Over the
eight challenges this lets the agent — and me, during optimisation on Day 13 — see, for
example, that transcripts are the best source for management's forward-looking statements and
should be scheduled earlier in earnings tasks, or that a particular data source fails often
enough that its fallback should be tried first. Episodic memory is also the raw material for
the trace gallery: the most instructive episodes become annotated exhibits.

Memory is checked before external calls (intake step, Section 5) and written after
verification (step 7). That ordering is intentional: unverified claims must not contaminate
long-term memory, because a hallucinated figure stored today becomes a "retrieved fact"
tomorrow.

## 8. RAG Pipeline Design

Retrieval-augmented generation in ARA-1 is not a single vector-database lookup; it is the
whole path from query to grounded, verified text. The pipeline has six stages:

1. **Query transformation.** The analyser decomposes one research question into three to five
   specific retrieval queries. "Is Tesla a good investment?" becomes queries about financial
   performance, competitive risks, margins, and analyst views — each aimed at the tool best
   suited to answer it.
2. **Multi-source retrieval.** Retrieval is dispatched in parallel where dependencies allow:
   long-term memory, EDGAR, structured financial data, news/search, and transcripts. Results
   arrive in different formats and are normalised into the common envelope.
3. **Relevance filtering and re-ranking.** Retrieved chunks are scored against the specific
   sub-question they were fetched for. A paragraph about factory operations that merely
   contains the words "operating" and "margin" must not outrank a paragraph about operating
   margin expansion. Where a local cross-encoder is available it re-ranks; otherwise
   embedding similarity plus source-tier weighting is used, and the threshold is logged.
4. **Context assembly.** Chunks are tagged with source, date, and tier; recent and
   high-tier material is placed first; diversity across source types is enforced so the
   report cannot be built from five news articles and no filing; and the token budget from
   Section 7 is applied.
5. **Grounded generation.** The system prompt instructs the model to make only claims
   supported by the assembled context, to cite the source of every factual claim, to say
   plainly when context is insufficient, and to separate retrieved facts from inferences
   drawn from them. Inferences are welcome — they are the insight the Board scores — but
   they must be labelled as analysis, not smuggled in as facts.
6. **Post-generation verification.** A separate pass extracts numerical and factual claims
   from the draft and checks each against the retrieved evidence. Unsupported claims are
   corrected from source data or removed and recorded in the data-gaps section. This is the
   chain-of-verification pattern, and it is the single most important defence against
   hallucination in the whole design.

Two advanced patterns are included where they earn their complexity. **Iterative retrieval**
allows the synthesis stage to identify a specific gap ("we have revenue growth but no
segment breakdown") and trigger one targeted extra retrieval round instead of restarting.
**Adaptive retrieval** varies the strategy by query type: a factual question gets precise
structured-data retrieval; an analytical question gets broad multi-source retrieval. I am not
implementing HyDE (hypothetical document embeddings) in the first build: it can improve
recall, but in finance a hypothetical answer risks steering retrieval toward confirming an
invented figure, and the eight challenges do not require it. It is recorded as a possible
Day 13 optimisation if memory-utilisation metrics are weak.

## 9. Multi-Source Synthesis and Conflict Resolution

Gathering data is the easy half. Synthesis — turning filings, statements, transcripts, and
news into one coherent, defensible narrative — is where research quality is decided, and it
is what Challenges 5 and 7 test directly.

### 9.1 Source-reliability hierarchy (corrected)

Not all sources deserve equal trust. ARA-1 weights evidence by tier:

| Tier | Source | Why |
|------|--------|-----|
| 1 | SEC filings (10-K, 10-Q) | Legally mandated, audited (10-K), penalties for misrepresentation |
| 2 | Structured financial data APIs | Curated from primary sources with data-quality controls |
| 3 | Earnings call transcripts | Direct management commentary, but subject to spin and selective disclosure |
| 4 | Major news outlets (Reuters, Bloomberg News, Financial Times) | Professional journalism with editorial oversight; may still contain errors or bias |
| 5 | Social media and anonymous forums | Crowd-sourced and unverified; usable only as a signal to investigate, never as evidence for a number |

I note for the record that the brief's Section A6.2 lists social media as Tier 4 and major
news as Tier 5. That ordering is reversed — a Reuters report is plainly more reliable than an
anonymous forum post — and I have logged it in `ERROR_LOG.md` (Error 2) and implemented the
corrected hierarchy above. The hierarchy is configuration, not hard-coded logic
(`synthesis/engine.py` reads the weights), so the choice is auditable and changeable.

### 9.2 Conflict-resolution protocol

When two sources give different values for the same data point, the conflict resolver
(`synthesis/conflict_resolver.py`) applies the brief's protocol in order:

1. **Identify** the conflict precisely: same metric, same company, same period?
2. **Check temporal differences.** Many apparent conflicts are different quarters or fiscal
   years being compared as if they were the same period. Dates are normalised before any
   judgement is made.
3. **Check for restatements.** If a company restated prior financials, the newer filing
   supersedes older figures, and the report says so.
4. **Assess tiers.** If the conflict survives steps 2–3, the higher-tier source wins.
5. **Quantitative triangulation.** For important numbers, seek a third independent source.
   Two of three agreeing gives high confidence; three disagreeing means the report presents
   the range and explains likely reasons.
6. **Document.** Every material conflict, and how it was resolved, is noted in the report's
   methodology section. A conflict resolved silently is indistinguishable from a conflict
   never noticed.

The Palantir challenge (Challenge 5) is the worked example: news framing says "struggling",
financial statements show growth. The correct output is not to pick a side but to investigate
— growth from what base, at what margin, with what stock-based compensation, over what
period — and explain the apparent contradiction with evidence from each tier.

### 9.3 Synthesis techniques

Three techniques turn resolved evidence into analysis. **Narrative threading** connects data
points into a thematic story with a stated thesis (for example: "revenue growth is
backward-looking; customer losses reported after the filing period put its sustainability in
question, and management commentary does not address them"). **Sentiment–fact alignment**
compares the tone of news and earnings calls against the quantitative record; divergence
between cheerful sentiment and deteriorating margins is itself a finding. **Original
calculation** — growth rates, margins, ratios, peer rankings computed by
`calculation_engine` from retrieved inputs, with intermediate steps shown — ensures the
report contains analysis the agent derived, not only figures it copied. The evaluation
framework targets at least ten original calculations and five cross-source synthesis points
per full report, so these are measured behaviours, not aspirations.

## 10. Error Handling, Fallbacks, and Graceful Degradation

In financial research an error is not a cosmetic defect; a wrong figure can mislead a
decision. Error handling is therefore a core subsystem (`agent/error_handler.py`,
`agent/fallback_chains.py`, `agent/circuit_breaker.py`), designed around the three error
families in the brief: tool-execution errors (API down, rate-limited, malformed response,
timeout, missing key), reasoning errors (hallucination, circular tool calls, premature
conclusion, logical inconsistency), and data-quality errors (stale data, unit confusion
between millions and billions or percent and basis points, misattribution between companies).

The mechanisms, in the order they engage:

- **Input validation.** Tool calls are checked against their JSON schema before execution;
  a malformed call is returned to the executor as an observation to correct, not sent to an
  API to fail.
- **Retry with exponential backoff and jitter.** Transient failures (timeouts, 429 rate
  limits, 503s) are retried up to five times, delay doubling from one second with random
  jitter, so simultaneous retries do not hammer a recovering service.
- **Fallback chains.** Every primary tool has at least two fallbacks that provide similar,
  if less precise, information. Financial data: `yfinance` → extraction from EDGAR filings →
  web search for summary figures → long-term memory, with confidence reduced and labelled at
  each step down. Filings: EDGAR full-text search → EDGAR company-facts/browse endpoints →
  web search. News: search API → direct headline fetch → memory. Using a fallback is logged
  in the trace and disclosed in the report methodology.
- **Circuit breaker.** If a tool fails repeatedly within a task, the breaker opens and the
  agent stops routing calls to it for a cooling-off period, going straight to fallbacks.
  This prevents one dead API from consuming the whole tool-call budget — the exact scenario
  Challenge 8 simulates with a 50% failure rate on the financial-data and SEC tools.
- **Loop and budget guards.** Repeated identical tool calls are detected and blocked
  (circular reasoning), and the global budget from Section 3 caps total calls.
- **Fact-verification pipeline.** Every numerical claim in the draft is extracted, traced to
  its source tool and raw value, cross-referenced against at least one independent source
  where available, and flagged for the data-gaps section if sources disagree by more than
  5%. Each surviving claim carries a confidence score based on source tier and agreement.
- **Graceful degradation.** If data still cannot be obtained, the report states which
  sections are incomplete and why, presents the best available evidence from tools that did
  work, and suggests how a human could obtain the missing data. Under no circumstances does
  the agent invent a figure to fill a gap. An honest gap scores better than a confident
  fabrication, in this rubric and in real research.

## 11. Evaluation Framework

The agent is evaluated on the brief's framework of 20+ metrics in five categories. I will
implement 22 metrics (`evaluation/metrics.py`), computed per challenge, with a dashboard
summarising all eight challenges and benchmark comparisons against short human-written
reference summaries for Microsoft, Apple, and Tesla.

**Factual accuracy (FA).** FA-1 numerical accuracy rate (target >98% of numerical claims
matching authoritative sources); FA-2 citation accuracy (100% of citations real, accessible,
and actually supporting the claim); FA-3 temporal accuracy (correct period attached to every
figure); FA-4 entity accuracy (names and tickers correct); FA-5 hallucination rate (claims
traceable to no retrieved source; target zero, and in any case below the brief's 2% ceiling).

**Completeness (CO).** CO-1 section coverage against the template (100%); CO-2 data-source
diversity (at least four source types per full report); CO-3 temporal coverage (at least
three years of history where relevant); CO-4 risk-factor coverage (at least 80% of the
material risks in the company's own 10-K disclosures).

**Analytical depth (AD).** AD-1 insight density (non-obvious observations per page, target
≥3); AD-2 cross-source synthesis instances (≥5 per report); AD-3 quantitative reasoning
(≥10 original calculations); AD-4 forward-looking analysis (≥2 reasoned outlook or scenario
sections, clearly labelled as analysis rather than fact).

**Coherence and structure (CS).** CS-1 logical flow; CS-2 internal consistency (zero
self-contradictions); CS-3 executive-summary fidelity to the full report; CS-4 professional
formatting against the template. These are assessed with a rubric-based judge pass plus my
own reading, because a metric that only counts words cannot tell whether a conclusion
follows from its evidence.

**Agent behaviour (AB).** AB-1 tool efficiency — useful (cited) calls divided by total
calls, target ≥70%; AB-2 error-recovery rate, target ≥90% of tool errors recovered through
fallbacks; AB-3 planning quality, assessed from the logged plan and its revisions; AB-4
memory utilisation; AB-5 latency, target under five minutes for a single-company analysis in
live mode.

One correction is required here. The brief defines AB-4 as the ratio of memory hits to total
external API calls (target ≥0.3), but then states the metric "is calculated as memory_hits
multiplied by total_api_calls". Multiplication cannot produce a ratio bounded by the stated
target — ten hits and twenty calls would give 200, not 0.5. The correct formula, which I
will implement, is:

> **AB-4 = memory_hits / total_external_api_calls**

This is logged as Error 1 in `ERROR_LOG.md`. Getting this right matters beyond bonus marks:
with the brief's formula, an agent that ignored memory and made more API calls would score
higher, rewarding exactly the behaviour the metric exists to discourage.

Evaluation runs on Days 11–13: all eight challenges executed, metrics computed, token usage
profiled, stress tests run (50% tool failure, all external APIs failing, concurrent
requests, maximum context load), then optimisation with before/after comparisons recorded in
`docs/optimization_log.md`. Challenge 8 is judged partly on resilience — report quality
under failure relative to Challenge 1 quality — so the degradation path is tested, not
assumed.

## 12. How the Architecture Maps to the Eight Challenges

The eight challenges are progressive tests of specific subsystems, and the design above was
checked against each one:

| Challenge | Query | Subsystems under test | Design features that answer it |
|-----------|-------|------------------------|-------------------------------|
| 1. Company Profile (Microsoft) | Comprehensive profile with financials, executives, developments | Basic tool orchestration | `company_profile`, `financial_data_api`, `web_search`; template coverage (CO-1) |
| 2. Earnings Analysis (Apple) | Latest quarter vs consensus, call takeaways | Transcript handling, beat/miss calculation | `earnings_transcript`, `calculation_engine`, sentiment–fact alignment |
| 3. Risk Assessment (Tesla) | Financial, operational, regulatory, competitive risks | Filing analysis, risk coverage | `sec_filing_search` risk-factor chunking, CO-4 coverage metric |
| 4. Industry Comparison (AWS/Azure/GCP) | Cloud revenue growth, share, margins, advantages | Multi-entity planning, fair comparison, peer metrics | Planner dependencies, `peer_comparison`, segment extraction, original calculations |
| 5. Contradictory Data (Palantir) | News says struggling, statements show growth | Conflict resolution, fact-checking | Tier hierarchy, triangulation, documented resolution (Section 9) |
| 6. Ambiguous Query ("the banks") | Vague input | Disambiguation | Query analyser, stated assumptions, focused scope (Section 4) |
| 7. Sector Analysis with Memory | Themes across researched companies | Long-term memory | Chroma retrieval first, cross-company synthesis, AB-4 |
| 8. Full Report with Degradation (NVIDIA) | Complete report, 50% tool failure simulated | Fallbacks, circuit breaker, graceful degradation | Fallback chains, data-gaps disclosure, resilience scoring (Section 10) |

The simulation also models capability unlocks (transcript tool after Challenge 2, peer
comparison after Challenge 4, calculation engine after Challenge 6, a pre-populated memory
corpus after Challenge 7). My registry is therefore dynamic: tools can be registered or
withheld at runtime without code changes, and the planner only sees tools currently
unlocked. In practice I will build all twelve tools by Day 7 and run the challenges in
order, which satisfies both the unlock narrative and the Full Stack badge.

## 13. Technology Choices: A Free, Reproducible Stack

A design that only works with paid API keys is a design a reviewer cannot verify. Every
external dependency in this build is therefore free, and the agent runs end-to-end with no
keys at all:

- **Language and framework:** Python, with my own lightweight planner/executor implementation
  following the LangGraph state-graph pattern (planner → executor → synthesiser → verifier →
  reporter nodes over a shared state object). LangChain/LangGraph are listed as optional
  dependencies; the core loop does not depend on them, which keeps the code explainable line
  by line in a viva and avoids version-churn breakage during the 15 days.
- **SEC data:** EDGAR full-text search — free, no key, 10 requests/second with a declared
  User-Agent identifying the application, as the SEC requires.
- **Financial data:** `yfinance` for statements, ratios, profiles, and peer metrics, with
  caching and EDGAR extraction as fallback. Alpha Vantage's free tier (25 requests/day) is
  an optional secondary source if a key is provided.
- **Search and news:** Tavily/Brave/NewsAPI free tiers if keys are provided; otherwise the
  web-search tool runs in a clearly labelled degraded mode and the report discloses it.
  Sentiment is computed locally with TextBlob/VADER — no paid NLP service.
- **Vector database and embeddings:** Chroma running locally (in-process, open source) with
  `sentence-transformers/all-MiniLM-L6-v2` embeddings computed on-device. No Pinecone or
  OpenAI embedding bill, and the memory store is a folder in the repo that a reviewer can
  inspect. (For reference, if OpenAI embeddings were used, `text-embedding-3-large` returns
  3,072 dimensions by default, not the 1,024 stated in the brief — see `ERROR_LOG.md`,
  Error 5. The local model avoids the question entirely.)
- **LLM reasoning engine — optional by design.** If an OpenAI or Anthropic key is present in
  the environment, the planner/executor use it for reasoning, tool selection, and drafting.
  If no key is present, the agent runs in **demo/mock mode**: a deterministic rule-based
  planner generates the same structured plan, tools still execute against real free data
  sources, traces are recorded identically, and the report is assembled from retrieved
  evidence with template-driven analysis. Mock mode is not a fake — every number in a
  mock-mode report still comes from a tool — it simply removes the paid reasoning layer so
  that anyone can clone the repo and watch the full pipeline run. This also protects the
  project from a common student-project failure: the demo dying on submission day because a
  trial key expired. I note that the brief's claim that GPT-4o's 500 RPM / 30,000 TPM limits
  apply "on free tier" is incorrect — those are paid Tier 1 limits — which is precisely why
  this design does not depend on them (`ERROR_LOG.md`, Error 7).

## 14. Security and API-Key Handling

Keys are read only from environment variables loaded via `python-dotenv`; `.env.example`
documents the variable names with blank values, and `.env` itself is git-ignored. No key is
hard-coded, logged, or included in traces or reports. Tool errors are sanitised before
entering the trace so an error message cannot leak a credential. Web content retrieved by
search and scraping tools is treated as untrusted data, never as instructions: text inside a
retrieved page cannot change the agent's plan, tools, or output format, because the planner
only accepts instructions from the system prompt and the user's query. Outbound requests
declare an honest User-Agent, respect rate limits, and cache responses to minimise load on
free services. Finally, the reports carry a standing disclaimer that they are research
exercises, not investment advice — the agent produces analysis with sources, and any
decision remains the reader's.

## 15. Risks, Limitations, and Mitigations

- **Free data-source fragility.** `yfinance` is unofficial and transcript availability is
  inconsistent. Mitigation: fallback chains, caching, honest source labelling, and mock mode
  so the pipeline still demonstrates correctly when a source is down.
- **Segment data (Challenge 4).** Cloud-division revenue and margins must be extracted from
  segment disclosures in filings, which are not uniform across Amazon, Microsoft, and
  Alphabet. Mitigation: filing-first retrieval for segment figures, explicit methodology
  notes where definitions differ, and no invented market-share numbers — share is reported
  only where a citable source states it.
- **Consensus estimates (Challenge 2).** Free sources for analyst consensus are thin.
  Mitigation: report actuals from filings/transcripts with full citation, present consensus
  only where a retrievable source provides it, and mark the gap otherwise.
- **Context-window overflow** on full reports. Mitigation: step summarisation, selective
  retention, and chunked filing retrieval (Section 7).
- **Evaluation subjectivity.** Insight and coherence cannot be fully automated. Mitigation:
  rubric-based judging plus human reading, with scores and reasoning recorded per challenge.
- **Time.** Fifteen days, eight challenges, twelve tools. Mitigation: the schedule below
  front-loads the registry and core loop, runs challenges as soon as their tools exist
  rather than in a batch at the end, and keeps the extended date (10 January 2027) as a
  safety net rather than the plan.

## 16. Fifteen-Day Build Plan (11–26 December 2026)

| Days | Dates | Focus | Deliverable |
|------|-------|-------|-------------|
| 1 | 11 Dec | Architecture specification, diagram, error log started, repo structure | This document, `architecture_diagram.svg`, `ERROR_LOG.md` |
| 2 | 12 Dec | Tool registry: 12 JSON schemas, registry class, validation, stubs, unit tests | `tools/tool_registry.py`, `tools/schemas/`, `tests/test_tools.py` |
| 3 | 13 Dec | Environment, configuration, logging, README setup instructions | `requirements.txt`, `.env.example`, `README.md` |
| 4 | 14 Dec | Core planner/executor loop, system prompt, parser, budgets | `agent/core.py`, `agent/prompts.py`, `agent/parser.py` |
| 5 | 15 Dec | Real integrations: EDGAR, financial data, web search, sentiment; Challenges 1–2 | `results/challenge_1.md`, `results/challenge_2.md` |
| 6 | 16 Dec | Memory system: Chroma store, context manager, episodic log | `memory/`, `tests/test_memory.py` |
| 7 | 17 Dec | Remaining tools: transcript, profile, peers, calculator, fact-checker, report; Challenges 3–4 | `results/challenge_3.md`, `results/challenge_4.md` |
| 8 | 18 Dec | Synthesis engine, conflict resolver, narrative; Challenge 5 | `synthesis/`, `results/challenge_5.md` |
| 9 | 19 Dec | Error handling, fallback chains, circuit breaker; Challenge 6 | `agent/error_handler.py`, `results/challenge_6.md` |
| 10 | 20 Dec | Query disambiguation and edge cases; Challenge 7 (memory) | `agent/disambiguation.py`, `results/challenge_7.md` |
| 11 | 21 Dec | Evaluation framework: 22 metrics, benchmarks, dashboard | `evaluation/`, `results/evaluation_report.md` |
| 12 | 22 Dec | Challenge 8 with 50% simulated failure; stress tests; token analysis | `results/challenge_8.md`, `results/stress_test_report.md` |
| 13 | 23 Dec | Optimisation from metrics, before/after log | `docs/optimization_log.md` |
| 14 | 24 Dec | Final documentation, trace gallery (5–8 annotated traces), error log completed | `docs/trace_gallery.md`, `ERROR_LOG.md` final |
| 15 | 25–26 Dec | Final checks, tests green, submission (PDF/GitHub link), demo video | Submitted project |

## 17. AI Assistance Disclosure

As required by Part E5.3 of the brief, I disclose the AI assistance used in this project.
I used an AI assistant (Muse, by Meta) during Day 1 to help analyse the project brief,
identify candidate deliberate errors for `ERROR_LOG.md`, structure this specification, and
draft documentation. The architectural decisions recorded here — the hybrid reasoning
pattern, the corrected reliability hierarchy, the free-stack and mock-mode strategy, and the
evaluation corrections — are decisions I reviewed, adopted, and can explain and defend.
All AI-assisted material is validated against the brief's requirements before inclusion, and
code produced with AI assistance in later days will be tested, understood, and cited in the
README in the same way. I understand that in any viva or code review I may be asked to
explain any part of this submission without AI assistance, and I am building it so that I can.

## 18. Conclusion

ARA-1 is designed around one principle: **an autonomous research agent earns trust through
evidence discipline, not fluency.** The planner makes its intentions inspectable, the tool
registry grounds every claim in a retrievable source, the memory layers make research
cumulative instead of repetitive, the synthesis engine resolves disagreement explicitly
instead of hiding it, the error-handling subsystem degrades honestly instead of failing
silently, and the evaluation framework measures all of it — including two places where the
brief's own numbers needed correcting. The free, mock-capable stack means the whole system
can be run and checked by any reviewer. The next step is Day 2: turning the twelve tool
definitions in Section 6 into schemas, a registry, and tests.
