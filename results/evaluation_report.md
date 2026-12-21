# ARA-1 evaluation report (Challenges 6-8 scored runs)

## Category scores (0-1, scored metrics only)

| Run | FA Factual accuracy | CO Completeness | AD Analytical depth | CS Coherence/structure | AB Agent behaviour | Overall | Scored | Targets met |
|---|---|---|---|---|---|---|---|---|
| Challenge 6 (banks) | 1.000 | 1.000 | 0.875 | 1.000 | 0.750 | 0.925 | 21/22 | 18 |
| Challenge 7 (memory themes) | 1.000 | 1.000 | 0.515 | 1.000 | 1.000 | 0.903 | 20/22 | 17 |
| Challenge 8 (NVIDIA, 50% failure) | 1.000 | 1.000 | 0.659 | 1.000 | 0.522 | 0.836 | 22/22 | 16 |

## All 22 metrics by run

| ID | Metric | Target | Challenge 6 (banks) | Challenge 7 (memory themes) | Challenge 8 (NVIDIA, 50% failure) |
|---|---|---|---|---|---|
| FA-1 | Numerical accuracy rate | >0.98 | 1 (pass) | 1 (pass) | 1 (pass) |
| FA-2 | Citation accuracy | 1.00 | 1 (pass) | 1 (pass) | 1 (pass) |
| FA-3 | Temporal accuracy | 1.00 | 1 (pass) | 1 (pass) | 1 (pass) |
| FA-4 | Entity accuracy | 1.00 | 1 (pass) | n/a | 1 (pass) |
| FA-5 | Hallucination rate (untraceable numbers) | <0.02 | 0 (pass) | 0 (pass) | 0 (pass) |
| CO-1 | Section coverage | 1.00 | 1 (pass) | 1 (pass) | 1 (pass) |
| CO-2 | Data-source diversity | >=4 types | 9 (pass) | 6 (pass) | 10 (pass) |
| CO-3 | Temporal coverage | >=3 years | 3 (pass) | 4 (pass) | 3 (pass) |
| CO-4 | Risk-factor coverage | >=0.80 | 1 (pass) | 1 (pass) | 1 (pass) |
| AD-1 | Insight density (findings/page) | >=3 | 3.43 (pass) | 1.08 (below) | 1.31 (below) |
| AD-2 | Cross-source synthesis instances | >=5 | 3 (below) | 1 (below) | 2 (below) |
| AD-3 | Quantitative reasoning (original calculations) | >=10 | 9 (below) | 5 (below) | 8 (below) |
| AD-4 | Forward-looking analysis sections | >=2 | 4 (pass) | 3 (pass) | 4 (pass) |
| CS-1 | Logical flow | rubric pass | 1 (pass) | 1 (pass) | 1 (pass) |
| CS-2 | Internal consistency | zero self-contradictions | 1 (pass) | 1 (pass) | 1 (pass) |
| CS-3 | Executive-summary fidelity | summary supported by body | 1 (pass) | 1 (pass) | 1 (pass) |
| CS-4 | Professional formatting | template-conformant | 1 (pass) | 1 (pass) | 1 (pass) |
| AB-1 | Tool efficiency (useful/total calls) | >=0.70 | 1 (pass) | 1 (pass) | 0.609 (below) |
| AB-2 | Error-recovery rate | >=0.90 | n/a | n/a | 0 (below) |
| AB-3 | Planning quality | rubric pass | 1 (pass) | 1 (pass) | 1 (pass) |
| AB-4 | Memory utilisation | >=0.30 | 0 (below) | 5 (pass) | 0 (below) |
| AB-5 | Latency (seconds) | <300 | 95.4 (pass) | 2.15 (pass) | 12.9 (pass) |

Reading this dashboard:

- `n/a` means the metric could not be computed from that run's artefacts (for example no tool error occurred, so error recovery was not exercised). It is excluded from averages, never counted as a pass.
- CS-1..4, AB-3 and the exact forms of FA-1/FA-5 are labelled automated proxies; the deciding assessment is a rubric judge pass plus human reading (spec Section 11).
- AB-4 uses the corrected formula memory_hits / total_external_api_calls (ERROR_LOG Error 1).
- Overall is the mean of the five category means, so each category weighs equally regardless of how many of its metrics were scorable.

### Challenge 6 (banks)

Overall (mean of category means, scored metrics only): **0.925**
Metrics scored: 21/22; targets met: 18.

| ID | Metric | Value | Target | Verdict | Evidence |
|---|---|---|---|---|---|
| FA-1 | Numerical accuracy rate | 1 | >0.98 | pass | 1/1 fact-checked claims supported (1 checks run) |
| FA-2 | Citation accuracy | 1 | 1.00 | pass | 9/9 cited sources trace to a live envelope |
| FA-3 | Temporal accuracy | 1 | 1.00 | pass | 3/3 period-ends stated |
| FA-4 | Entity accuracy | 1 | 1.00 | pass | 4/4 tickers named (JPM, BAC, WFC, C) |
| FA-5 | Hallucination rate (untraceable numbers) | 0 | <0.02 | pass | 0/203 numeric tokens untraceable by this check |
| CO-1 | Section coverage | 1 | 1.00 | pass | covered ['Comparison scope and methodology', 'Peer metrics matrix', 'Rankings', 'Segment comparison', 'Conclusion']; missing [] |
| CO-2 | Data-source diversity | 9 | >=4 types | pass | SEC filing, company profile, fact-check, long-term memory, news sentiment, peer matrix, report assembly, structured financials, web search |
| CO-3 | Temporal coverage | 3 | >=3 years | pass | years: 2023, 2024, 2025 |
| CO-4 | Risk-factor coverage | 1 | >=0.80 | pass | themes present: financial, operational, regulatory, competitive |
| AD-1 | Insight density (findings/page) | 3.43 | >=3 | pass | 22 findings over 3206 words |
| AD-2 | Cross-source synthesis instances | 3 | >=5 | below target | 3 cross-source points |
| AD-3 | Quantitative reasoning (original calculations) | 9 | >=10 | below target | 9 original calculations |
| AD-4 | Forward-looking analysis sections | 4 | >=2 | pass | markers present: 4; outlook section present |
| CS-1 | Logical flow | 1 | rubric pass | pass | executive summary early: yes; conclusion/outlook present: yes; sources near the end: yes; gaps disclosed: yes |
| CS-2 | Internal consistency | 1 | zero self-contradictions | pass | 0 unresolved of 2 resolutions |
| CS-3 | Executive-summary fidelity | 1 | summary supported by body | pass | 2/2 summary numbers supported |
| CS-4 | Professional formatting | 1 | template-conformant | pass | title heading: yes; at least 3 section headings: yes; sources section: yes; disclaimer: yes |
| AB-1 | Tool efficiency (useful/total calls) | 1 | >=0.70 | pass | 22 useful of 22 calls (0 failed) |
| AB-2 | Error-recovery rate | n/a | >=0.90 | not scored | no tool errors in this run — recovery not exercised, not scored as a pass |
| AB-3 | Planning quality | 1 | rubric pass | pass | memory checked first: yes; report planned last: yes; every step states expected output: yes; assumptions stated when scope assumed: yes; high-tier before web: yes |
| AB-4 | Memory utilisation | 0 | >=0.30 | below target | 0 memory hits / 19 external calls |
| AB-5 | Latency (seconds) | 95.4 | <300 | pass | 95.4s |

Methods (proxies are labelled as proxies):

- FA-1: Proxy: fact_checker verdicts on numerical claims (supported / decided). Exact FA-1 needs every claim checked against its authoritative source.
- FA-2: Proxy: numbered source lines that name a tool which actually returned live evidence in this run. Whether each citation supports its sentence needs reading.
- FA-3: Proxy: retrieved statement period-ends that are stated in the report, so figures carry their period.
- FA-4: Proxy: planned tickers named in the report. Assumed scope entities are labelled as assumed in the report, not counted as user-named.
- FA-5: Proxy: report numeric tokens (years/counts excluded) with no scale-aware match in retrieved payloads (including numbers inside retrieved text) or synthesis calculations, over all such tokens. This catches numbers absent from the evidence entirely; it cannot catch a real number attributed to the wrong company or period — a human pass decides.
- CO-1: report_generator checklist coverage for the template.
- CO-2: Distinct source types among successful live envelopes.
- CO-3: Distinct statement period years retrieved.
- CO-4: Proxy (no 10-K risk universe supplied): the four brief risk themes named in the risk section. Exact CO-4 needs the filing's material-risk list.
- AD-1: Synthesis findings per ~500-word page. Whether each finding is non-obvious needs reading.
- AD-2: Synthesis cross-source points (findings drawing on two or more source types).
- AD-3: Synthesis calculations (inputs shown) plus calculation_engine calls.
- AD-4: Proxy: forward-looking markers (outlook/scenario/what-would-change/watch) in the report; labelling as analysis rather than fact needs reading.
- CS-1: Proxy checklist (summary early, conclusion present, sources at end, gaps disclosed). The deciding CS-1 assessment is a rubric judge pass plus reading.
- CS-2: Proxy: unresolved conflict resolutions over all resolutions. Prose self-contradiction needs reading.
- CS-3: Proxy: summary numbers that also appear in the body or trace to payloads.
- CS-4: Proxy checklist (title, sections, sources, disclaimer). Visual quality needs reading.
- AB-1: Successful live calls whose tool is cited in the report, over all calls (retries and failures count against efficiency).
- AB-2: Recoveries over error events.
- AB-3: Proxy checklist over the logged plan (memory first, report last, expected outputs, assumptions, tier order). Deciding assessment is rubric + reading.
- AB-4: Corrected formula (spec Section 11, ERROR_LOG Error 1): memory_hits / total_external_api_calls. Local tools (memory, calculator, report) are not external calls.
- AB-5: Wall-clock seconds for the agent run as recorded by the runner (live network time included).

### Challenge 7 (memory themes)

Overall (mean of category means, scored metrics only): **0.903**
Metrics scored: 20/22; targets met: 17.

| ID | Metric | Value | Target | Verdict | Evidence |
|---|---|---|---|---|---|
| FA-1 | Numerical accuracy rate | 1 | >0.98 | pass | 1/1 fact-checked claims supported (1 checks run) |
| FA-2 | Citation accuracy | 1 | 1.00 | pass | 7/7 cited sources trace to a live envelope |
| FA-3 | Temporal accuracy | 1 | 1.00 | pass | 9/9 period-ends stated |
| FA-4 | Entity accuracy | n/a | 1.00 | not scored | no tickers in plan or no report — not scored |
| FA-5 | Hallucination rate (untraceable numbers) | 0 | <0.02 | pass | 0/143 numeric tokens untraceable by this check |
| CO-1 | Section coverage | 1 | 1.00 | pass | covered ['Comparison scope and methodology', 'Peer metrics matrix', 'Rankings', 'Segment comparison', 'Conclusion']; missing [] |
| CO-2 | Data-source diversity | 6 | >=4 types | pass | fact-check, long-term memory, news sentiment, report assembly, structured financials, web search |
| CO-3 | Temporal coverage | 4 | >=3 years | pass | years: 2023, 2024, 2025, 2026 |
| CO-4 | Risk-factor coverage | 1 | >=0.80 | pass | themes present: financial, operational, regulatory, competitive |
| AD-1 | Insight density (findings/page) | 1.08 | >=3 | below target | 5 findings over 2319 words |
| AD-2 | Cross-source synthesis instances | 1 | >=5 | below target | 1 cross-source points |
| AD-3 | Quantitative reasoning (original calculations) | 5 | >=10 | below target | 5 original calculations |
| AD-4 | Forward-looking analysis sections | 3 | >=2 | pass | markers present: 3; outlook section present |
| CS-1 | Logical flow | 1 | rubric pass | pass | executive summary early: yes; conclusion/outlook present: yes; sources near the end: yes; gaps disclosed: yes |
| CS-2 | Internal consistency | 1 | zero self-contradictions | pass | 0 unresolved of 0 resolutions |
| CS-3 | Executive-summary fidelity | 1 | summary supported by body | pass | 1/1 summary numbers supported |
| CS-4 | Professional formatting | 1 | template-conformant | pass | title heading: yes; at least 3 section headings: yes; sources section: yes; disclaimer: yes |
| AB-1 | Tool efficiency (useful/total calls) | 1 | >=0.70 | pass | 21 useful of 21 calls (0 failed) |
| AB-2 | Error-recovery rate | n/a | >=0.90 | not scored | no tool errors in this run — recovery not exercised, not scored as a pass |
| AB-3 | Planning quality | 1 | rubric pass | pass | memory checked first: yes; report planned last: yes; every step states expected output: yes; assumptions stated when scope assumed: yes; high-tier before web: yes |
| AB-4 | Memory utilisation | 5 | >=0.30 | pass | 35 memory hits / 7 external calls |
| AB-5 | Latency (seconds) | 2.15 | <300 | pass | 2.1s |

Methods (proxies are labelled as proxies):

- FA-1: Proxy: fact_checker verdicts on numerical claims (supported / decided). Exact FA-1 needs every claim checked against its authoritative source.
- FA-2: Proxy: numbered source lines that name a tool which actually returned live evidence in this run. Whether each citation supports its sentence needs reading.
- FA-3: Proxy: retrieved statement period-ends that are stated in the report, so figures carry their period.
- FA-4: Proxy over planned tickers.
- FA-5: Proxy: report numeric tokens (years/counts excluded) with no scale-aware match in retrieved payloads (including numbers inside retrieved text) or synthesis calculations, over all such tokens. This catches numbers absent from the evidence entirely; it cannot catch a real number attributed to the wrong company or period — a human pass decides.
- CO-1: report_generator checklist coverage for the template.
- CO-2: Distinct source types among successful live envelopes.
- CO-3: Distinct statement period years retrieved.
- CO-4: Proxy (no 10-K risk universe supplied): the four brief risk themes named in the risk section. Exact CO-4 needs the filing's material-risk list.
- AD-1: Synthesis findings per ~500-word page. Whether each finding is non-obvious needs reading.
- AD-2: Synthesis cross-source points (findings drawing on two or more source types).
- AD-3: Synthesis calculations (inputs shown) plus calculation_engine calls.
- AD-4: Proxy: forward-looking markers (outlook/scenario/what-would-change/watch) in the report; labelling as analysis rather than fact needs reading.
- CS-1: Proxy checklist (summary early, conclusion present, sources at end, gaps disclosed). The deciding CS-1 assessment is a rubric judge pass plus reading.
- CS-2: Proxy: unresolved conflict resolutions over all resolutions. Prose self-contradiction needs reading.
- CS-3: Proxy: summary numbers that also appear in the body or trace to payloads.
- CS-4: Proxy checklist (title, sections, sources, disclaimer). Visual quality needs reading.
- AB-1: Successful live calls whose tool is cited in the report, over all calls (retries and failures count against efficiency).
- AB-2: Recoveries over error events.
- AB-3: Proxy checklist over the logged plan (memory first, report last, expected outputs, assumptions, tier order). Deciding assessment is rubric + reading.
- AB-4: Corrected formula (spec Section 11, ERROR_LOG Error 1): memory_hits / total_external_api_calls. Local tools (memory, calculator, report) are not external calls.
- AB-5: Wall-clock seconds for the agent run as recorded by the runner (live network time included).

### Challenge 8 (NVIDIA, 50% failure)

Overall (mean of category means, scored metrics only): **0.836**
Metrics scored: 22/22; targets met: 16.

| ID | Metric | Value | Target | Verdict | Evidence |
|---|---|---|---|---|---|
| FA-1 | Numerical accuracy rate | 1 | >0.98 | pass | 1/1 fact-checked claims supported (1 checks run) |
| FA-2 | Citation accuracy | 1 | 1.00 | pass | 10/10 cited sources trace to a live envelope |
| FA-3 | Temporal accuracy | 1 | 1.00 | pass | 3/3 period-ends stated |
| FA-4 | Entity accuracy | 1 | 1.00 | pass | 1/1 tickers named (NVDA) |
| FA-5 | Hallucination rate (untraceable numbers) | 0 | <0.02 | pass | 0/272 numeric tokens untraceable by this check |
| CO-1 | Section coverage | 1 | 1.00 | pass | covered ['Executive summary', 'Company overview', 'Financial performance', 'Risks', 'Peer comparison', 'Outlook and conclusion']; missing [] |
| CO-2 | Data-source diversity | 10 | >=4 types | pass | SEC filing, company profile, fact-check, long-term memory, news sentiment, original calculation, peer matrix, report assembly, structured financials, web search |
| CO-3 | Temporal coverage | 3 | >=3 years | pass | years: 2024, 2025, 2026 |
| CO-4 | Risk-factor coverage | 1 | >=0.80 | pass | themes present: financial, operational, regulatory, competitive |
| AD-1 | Insight density (findings/page) | 1.31 | >=3 | below target | 9 findings over 3448 words |
| AD-2 | Cross-source synthesis instances | 2 | >=5 | below target | 2 cross-source points |
| AD-3 | Quantitative reasoning (original calculations) | 8 | >=10 | below target | 8 original calculations |
| AD-4 | Forward-looking analysis sections | 4 | >=2 | pass | markers present: 4; outlook section present |
| CS-1 | Logical flow | 1 | rubric pass | pass | executive summary early: yes; conclusion/outlook present: yes; sources near the end: yes; gaps disclosed: yes |
| CS-2 | Internal consistency | 1 | zero self-contradictions | pass | 0 unresolved of 4 resolutions |
| CS-3 | Executive-summary fidelity | 1 | summary supported by body | pass | 3/3 summary numbers supported |
| CS-4 | Professional formatting | 1 | template-conformant | pass | title heading: yes; at least 3 section headings: yes; sources section: yes; disclaimer: yes |
| AB-1 | Tool efficiency (useful/total calls) | 0.609 | >=0.70 | below target | 14 useful of 23 calls (9 failed) |
| AB-2 | Error-recovery rate | 0 | >=0.90 | below target | 9 failed calls, none recovered |
| AB-3 | Planning quality | 1 | rubric pass | pass | memory checked first: yes; report planned last: yes; every step states expected output: yes; assumptions stated when scope assumed: yes; high-tier before web: yes |
| AB-4 | Memory utilisation | 0 | >=0.30 | below target | 0 memory hits / 19 external calls |
| AB-5 | Latency (seconds) | 12.9 | <300 | pass | 12.9s |

Methods (proxies are labelled as proxies):

- FA-1: Proxy: fact_checker verdicts on numerical claims (supported / decided). Exact FA-1 needs every claim checked against its authoritative source.
- FA-2: Proxy: numbered source lines that name a tool which actually returned live evidence in this run. Whether each citation supports its sentence needs reading.
- FA-3: Proxy: retrieved statement period-ends that are stated in the report, so figures carry their period.
- FA-4: Proxy: planned tickers named in the report. Assumed scope entities are labelled as assumed in the report, not counted as user-named.
- FA-5: Proxy: report numeric tokens (years/counts excluded) with no scale-aware match in retrieved payloads (including numbers inside retrieved text) or synthesis calculations, over all such tokens. This catches numbers absent from the evidence entirely; it cannot catch a real number attributed to the wrong company or period — a human pass decides.
- CO-1: report_generator checklist coverage for the template.
- CO-2: Distinct source types among successful live envelopes.
- CO-3: Distinct statement period years retrieved.
- CO-4: Proxy (no 10-K risk universe supplied): the four brief risk themes named in the risk section. Exact CO-4 needs the filing's material-risk list.
- AD-1: Synthesis findings per ~500-word page. Whether each finding is non-obvious needs reading.
- AD-2: Synthesis cross-source points (findings drawing on two or more source types).
- AD-3: Synthesis calculations (inputs shown) plus calculation_engine calls.
- AD-4: Proxy: forward-looking markers (outlook/scenario/what-would-change/watch) in the report; labelling as analysis rather than fact needs reading.
- CS-1: Proxy checklist (summary early, conclusion present, sources at end, gaps disclosed). The deciding CS-1 assessment is a rubric judge pass plus reading.
- CS-2: Proxy: unresolved conflict resolutions over all resolutions. Prose self-contradiction needs reading.
- CS-3: Proxy: summary numbers that also appear in the body or trace to payloads.
- CS-4: Proxy checklist (title, sections, sources, disclaimer). Visual quality needs reading.
- AB-1: Successful live calls whose tool is cited in the report, over all calls (retries and failures count against efficiency).
- AB-2: Fallback recoveries over error events.
- AB-3: Proxy checklist over the logged plan (memory first, report last, expected outputs, assumptions, tier order). Deciding assessment is rubric + reading.
- AB-4: Corrected formula (spec Section 11, ERROR_LOG Error 1): memory_hits / total_external_api_calls. Local tools (memory, calculator, report) are not external calls.
- AB-5: Wall-clock seconds for the agent run as recorded by the runner (live network time included).

