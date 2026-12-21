# Day 11 — Testing: Technology Companies (simple-English notes)

Done 21 Dec 2026. Build is complete; Days 11–15 are testing only,
one segment per day, fixes only — no new features.

## What was tested

Five real problems, run live (real SEC EDGAR data, no API key),
checked mechanically by the new `run_testing.py` harness — status,
every step done, sources cited by tier, no mock evidence, and the
report's revenue figure and growth percentage recomputed from the
retrieved statements and matched against the report text:

| Case | Result | Key figure checked |
|---|---|---|
| Alphabet (GOOGL) risk + profitability | 9/9 checks | revenue $402.84bn, +15.1% |
| Meta (META) earnings | 9/9 checks | revenue $200.97bn, +22.2% |
| AMD vs Intel comparison | 8/11, then **11/11 after fix** | AMD $34.64bn +34.3%; Intel $52.85bn −0.5% |
| Salesforce (CRM) profile | 9/9 checks | revenue $41.52bn, +9.6% |
| Shopify (SHOP) risk (foreign filer) | 9/9 checks | revenue $11.56bn, +30.1% |

Full record: `results/testing_day11.md` (+ `_rerun` file for the
fix verification).

## Bug found and fixed

**The second company vanished from comparison reports.** The agent
gathered Intel's profile, filing and statements, but synthesis ran
for the first ticker only, so Intel never appeared in the report —
a silent omission, the worst kind. Fix: multi-company plans now
synthesise each named company separately (never pooled, so periods
cannot mix) and merge the findings with ticker labels. The primary
company's news sentiment is not borrowed for the others; their
alignment gap is stated. Report evidence lines now also name the
ticker each payload is about. Live re-run: 11/11, report grew from
5,640 to 7,577 chars because Intel is actually in it.

Second fix from the same day: `company_profile` and
`sec_filing_search` downloaded the same multi-MB 10-K twice per run.
The EDGAR client now caches the parsed filing.

## Honest limitations recorded

- **Latency:** 42–46s for single-company live runs, ~220s for the
  comparison — mostly SEC large-payload downloads. Disclosed, not
  hidden; the duplicate-download fix helps only part of it.
- **Sector labels** come from the filed SIC division ("Services"
  for Alphabet/Meta/Salesforce/Shopify), with the exact SIC industry
  beside them. True to the filing, not a market taxonomy, and
  labelled as derived.

## Tests

214/214 offline tests pass (211 + 3 new Day 11 regressions in
`tests/test_day11_technology_testing.py`). Nothing committed or
submitted — local only, per Khurram's rules.

**Next:** Day 12 (22 Dec) — banks/financials segment.
