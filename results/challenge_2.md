# Challenge 2 - Earnings Analysis: Apple Inc. (AAPL)

Generated 2026-12-15T06:18:18.520320+00:00 by ARA-1 (Day 5 live tools). Query: "Analyse Apple's latest quarterly earnings". Agent status: completed; plan steps: 7; tool calls in agent run: 7.

## Latest quarter versus a year earlier (SEC EDGAR XBRL, Tier 1)

| Line item | 2026-09-26 | 2026-06-27 | 2026-03-28 | 2025-12-27 |
|---|---|---|---|---|
| revenue | $114.48bn | $109.42bn | $111.18bn | $143.76bn |
| gross profit | $54.82bn | $54.77bn | $54.78bn | $69.23bn |
| research and development | $11.73bn | $11.73bn | $11.42bn | $10.89bn |
| selling general administrative | $7.46bn | $7.35bn | $7.48bn | $7.49bn |
| operating income | $35.63bn | $35.70bn | $35.88bn | $50.85bn |
| net income | $30.71bn | $29.79bn | $29.58bn | $42.10bn |
| eps diluted | n/a (not reported) | $2.02 | $2.01 | $2.84 |

Latest reported quarter ended **2026-09-26** (Form 10-K, filed 2026-11-03).

Note: Q4 is not XBRL-tagged standalone in the 10-K; these items are derived as fiscal-year value minus nine-month year-to-date value from the Q3 10-Q, both retrieved from EDGAR. Derived items: revenue, cost_of_revenue, gross_profit, research_and_development, selling_general_administrative, operating_income, net_income. Diluted EPS is not derived (share-count weighting), so it shows as not reported for this quarter.

### Year-on-year change (2026-09-26 vs 2025-09-27, original calculations)

- Revenue $114.48bn vs $102.47bn: **11.7%**.
- Operating income $35.63bn vs $32.43bn: **9.9%**.
- Net income $30.71bn vs $27.47bn: **11.8%**.
- Diluted EPS for the latest quarter is not XBRL-tagged standalone and is not derived (see note above).
- Gross margin **47.9%** vs **47.2%** a year earlier; net margin **26.8%** vs **26.8%**.

Source: https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json (concepts: {'revenue': 'RevenueFromContractWithCustomerExcludingAssessedTax', 'cost_of_revenue': 'CostOfGoodsAndServicesSold', 'gross_profit': 'GrossProfit', 'research_and_development': 'ResearchAndDevelopmentExpense', 'selling_general_administrative': 'SellingGeneralAndAdministrativeExpense', 'operating_income': 'OperatingIncomeLoss', 'net_income': 'NetIncomeLoss', 'eps_diluted': 'EarningsPerShareDiluted'}).

## Filing

Latest Form 10-K filed 2026-11-03 for the period ended 2026-09-26 (accession 0000320193-26-000026, Tier 1): https://www.sec.gov/Archives/edgar/data/320193/000032019326000026/aapl-20260926.htm

## News tone and coverage

Overall tone of the 5 most recent headlines (last 30 days, scored locally by builtin_finance_lexicon): **positive** (mean compound score 0.308). Tier 4 context only - tone is not evidence for any figure.

- [This Will Be Apple's Stock Price by the End of 2027, According to Wall Street (Hint: It May Shock You)](http://www.bing.com/news/apiclick.aspx?ref=FexRss&aid=&tid=6b20dba9bc5a4614911a90b4bfc7516f&url=https%3a%2f%2fwww.fool.com%2finvesting%2f2026%2f12%2f13%2fapple-stock-price-end-2027-wall-street-hint-it-may-shock-you%2f&c=15453100745190921087&mkt=en-us) - The Motley Fool, 2026-12-13, score 0.0
- [Is Now a Good Time to Buy Apple (AAPL) Stock?](http://www.bing.com/news/apiclick.aspx?ref=FexRss&aid=&tid=6b20dba9bc5a4614911a90b4bfc7516f&url=https%3a%2f%2fwww.msn.com%2fen-us%2fnews%2fother%2fis-now-a-good-time-to-buy-apple-aapl-stock%2far-AA2jxhZ4&c=419870499830767762&mkt=en-us) - The Motley Fool on MSN, 2026-12-14, score 0.4588
- [Apple Hits $4.96T at 37x Earnings—Meta’s 3.64B Users Cost Half as Much](http://www.bing.com/news/apiclick.aspx?ref=FexRss&aid=&tid=6b20dba9bc5a4614911a90b4bfc7516f&url=https%3a%2f%2ffinance.yahoo.com%2fmarkets%2fstocks%2farticles%2fapple-hits-4-96t-37x-121549350.html&c=17993814134799938093&mkt=en-us) - Yahoo Finance, 2026-12-14, score 0.4215
- [Is Apple Stock High On Profit Or Fewer Shares?](http://www.bing.com/news/apiclick.aspx?ref=FexRss&aid=&tid=6b20dba9bc5a4614911a90b4bfc7516f&url=https%3a%2f%2ffinance.yahoo.com%2fmarkets%2fstocks%2farticles%2fapple-stock-high-profit-fewer-121607955.html&c=3423765377061000986&mkt=en-us) - Yahoo Finance, 2026-12-14, score 0.6597
- [Apple stock overvalued? Morningstar flags AAPL and Take-Two shares to sell](http://www.bing.com/news/apiclick.aspx?ref=FexRss&aid=&tid=6b20dba9bc5a4614911a90b4bfc7516f&url=https%3a%2f%2finvezz.com%2fnews%2f2026%2f12%2f10%2fapple-stock-overvalued-morningstar-flags-aapl-and-take-two-shares-to-sell%2f&c=17464906631123052849&mkt=en-us) - Invezz, 2026-12-10, score 0.0

Provider: bing_news_rss_degraded_no_key (Tier 4; snippets are context, never a source for numbers).

- [Apple Stock Could Outperform Again In 2027 Despite Smartphone Market Pressure, Citi Says — Raises AAPL Price Target](http://www.bing.com/news/apiclick.aspx?ref=FexRss&aid=&tid=6b20dbab0f8d4b52a06561200c4a690a&url=https%3a%2f%2ffinance.yahoo.com%2fmarkets%2fstocks%2farticles%2fapple-stock-could-outperform-again-131619026.html&c=1754547117565311516&mkt=en-us) - Phone demand “should remain comparatively resilient,” with the broader smartphone market expected to return to growth in 2028, according to Citi. (Yahoo Finance, 2026-12-14)
- [This Will Be Apple's Stock Price by the End of 2027, According to Wall Street (Hint: It May Shock You)](http://www.bing.com/news/apiclick.aspx?ref=FexRss&aid=&tid=6b20dbab0f8d4b52a06561200c4a690a&url=https%3a%2f%2fwww.fool.com%2finvesting%2f2026%2f12%2f13%2fapple-stock-price-end-2027-wall-street-hint-it-may-shock-you%2f&c=15453100745190921087&mkt=en-us) - At a price-to-earnings ratio of 39.4, the stock is expensive for a company projected to raise the bottom line at a mid-single-digit pace. Here's one way to see it. Even if EPS soared 25% in fiscal ... (The Motley Fool, 2026-12-13)
- [Prediction: Apple Stock Will Be Worth This Much by the End of 2027](http://www.bing.com/news/apiclick.aspx?ref=FexRss&aid=&tid=6b20dbab0f8d4b52a06561200c4a690a&url=https%3a%2f%2fwww.msn.com%2fen-us%2fmoney%2ftechnology%2fprediction-apple-stock-will-be-worth-this-much-by-the-end-of-2027%2far-AA2iVeVa&c=1465132409805554832&mkt=en-us) - Is Apple stock priced for perfection, or can it crush analysts' expectations and head higher in 2027? (The Motley Fool on MSN, 2026-12-05)
- [Apple Retreats 4% Despite Earnings Beat as Memory Costs Squeeze Margin Outlook; Microsoft Dips, Meta Holds Steady](http://www.bing.com/news/apiclick.aspx?ref=FexRss&aid=&tid=6b20dbab0f8d4b52a06561200c4a690a&url=https%3a%2f%2f247wallst.com%2finvesting%2f2026%2f11%2f03%2fapple-retreats-4-despite-earnings-beat-as-memory-costs-squeeze-margin-outlook-microsoft-dips-meta-holds-steady%2f&c=15751568792557527906&mkt=en-us) - Apple fell 4% after beating Q4 estimates, with Ternus warning that memory pricing is "unprecedented" and guiding December gross margins to a range of 45% to 46%, which came in below the 46% consensus. (24/7 Wall St, 2026-11-03)
- [Apple (AAPL) Stock Price Prediction: Apple Holds Up After Earnings, But Momentum Has Yet to Reassert](http://www.bing.com/news/apiclick.aspx?ref=FexRss&aid=&tid=6b20dbab0f8d4b52a06561200c4a690a&url=https%3a%2f%2fblockchain.news%2fnews%2f20261123-price-prediction-aapl-apple-holds-up-after-earnings-but&c=11827386504020690545&mkt=en-us) - Apple (AAPL) is trading at $346.81, just below its short-term averages and inside a low-volume pullback, while the latest earnings print showed ... (Blockchain News, 2026-11-22)

## Sentiment-fact alignment (preliminary, Day 5)

The tone above is Tier 4 and the figures are Tier 1; where they diverge, the filing wins and the divergence itself is the finding (spec Section 9.3). Full synthesis with the conflict resolver is Day 8.

## Evidence and methodology

- vector_db_search: Long-term memory / Chroma (mock) (tier 2, MOCK - not cited, retrieved 2026-12-15T06:18:07.193056+00:00)
- company_profile: yfinance profile (mock) (tier 2, MOCK - not cited, retrieved 2026-12-15T06:18:07.193137+00:00)
- financial_data_api: SEC EDGAR XBRL company facts (live) (tier 1, live, retrieved 2026-12-15T06:18:09.870531+00:00)
- sec_filing_search: SEC EDGAR (live) (tier 1, live, retrieved 2026-12-15T06:18:13.031555+00:00)
- news_sentiment: Bing News headlines, local scoring (live) (tier 4, live, retrieved 2026-12-15T06:18:14.039195+00:00)
- web_search: Web search via bing_news_rss_degraded_no_key (live) (tier 4, live, retrieved 2026-12-15T06:18:15.276294+00:00)
- report_generator: Local report templating (mock) (tier 2, MOCK - not cited, retrieved 2026-12-15T06:18:15.276599+00:00)
- financial_data_api: SEC EDGAR XBRL company facts (live) (tier 1, live, retrieved 2026-12-15T06:18:15.282866+00:00)
- sec_filing_search: SEC EDGAR (live) (tier 1, live, retrieved 2026-12-15T06:18:13.031555+00:00)
- news_sentiment: Bing News headlines, local scoring (live) (tier 4, live, retrieved 2026-12-15T06:18:16.916303+00:00)
- web_search: Web search via bing_news_rss_degraded_no_key (live) (tier 4, live, retrieved 2026-12-15T06:18:18.520299+00:00)

Plan executed by the agent:
1. Check long-term memory for prior research on this query -> vector_db_search [done]
2. Company profile for AAPL -> company_profile [done]
3. Financial statements for AAPL -> financial_data_api [done]
4. Latest 10-K filing for AAPL (Tier 1 evidence) -> sec_filing_search [done]
5. Recent news sentiment -> news_sentiment [done]
6. Recent developments via web search -> web_search [done]
7. Assemble the research report from gathered evidence -> report_generator [done]

## Data gaps (disclosed, never invented)

- Analyst consensus estimates: no free source is wired (spec Section 15 records this limitation), so no beat/miss versus consensus is claimed. The comparison below is versus the same quarter a year earlier, from Apple's own filings.
- Earnings call transcript: earnings_transcript tool is Day 7 - management commentary is not summarised here rather than reconstructed from news snippets.
- Company profile/executives: Day 7 tool, as in Challenge 1.

## Disclaimer

Research exercise only - not investment advice.
