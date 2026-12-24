"""Day 14 testing regressions (retail/consumer + vague, 24 Dec).

The live vague-query cases exposed three ways an ambiguous query
could be silently treated as precise, pinned offline here:

1. "What is happening in US retail?" resolved "US" as a bare ticker,
   so no disambiguation ran and the agent fetched company evidence
   for a geography. US/UK/EU are geography, never tickers.
2. "Should I invest in it?" resolved the pronoun "I" as a ticker.
   Bare "I"/"A" are English; they are tickers only parenthesised,
   as in "Agilent (A)". The trailing pronoun "it?" also escaped
   the padded-substring pronoun check.
3. "How are biotech companies doing?" substring-matched the "tech"
   segment scope and assumed Microsoft/Apple/Alphabet/NVIDIA.
   Segment keywords now match whole words (with plural/agent
   variants), so an unmapped segment stays honestly unresolved.
"""

import unittest

from agent.disambiguation import analyze_and_disambiguate


class TestDay14VagueQueries(unittest.TestCase):
    def test_us_is_geography_not_a_ticker(self):
        analysis, disambiguation = analyze_and_disambiguate(
            "What is happening in US retail?")
        self.assertEqual(analysis.tickers, [])
        self.assertTrue(analysis.is_ambiguous)
        self.assertTrue(disambiguation.needed)
        self.assertEqual(disambiguation.assumed_tickers,
                         ["WMT", "COST", "TGT", "HD"])

    def test_pronoun_i_is_not_a_ticker(self):
        analysis, disambiguation = analyze_and_disambiguate(
            "Should I invest in it?")
        self.assertEqual(analysis.tickers, [])
        self.assertTrue(analysis.is_ambiguous)
        self.assertTrue(disambiguation.needed)
        self.assertEqual(disambiguation.assumed_tickers, [])
        self.assertTrue(any("pronoun" in reason
                            for reason in analysis.ambiguity_reasons))

    def test_parenthesised_single_letter_still_a_ticker(self):
        analysis, disambiguation = analyze_and_disambiguate(
            "Analyse Agilent (A) revenue growth and risks")
        self.assertEqual(analysis.tickers, ["A"])
        self.assertFalse(disambiguation.needed)

    def test_biotech_does_not_assume_big_tech(self):
        analysis, disambiguation = analyze_and_disambiguate(
            "How are biotech companies doing?")
        self.assertTrue(disambiguation.needed)
        self.assertEqual(disambiguation.assumed_tickers, [])

    def test_segment_variants_still_match(self):
        for query, assumed in [
                ("How are the retail companies doing?",
                 ["WMT", "COST", "TGT", "HD"]),
                ("Compare the big retailers",
                 ["WMT", "COST", "TGT", "HD"]),
                ("How are technology companies doing?",
                 ["MSFT", "AAPL", "GOOGL", "NVDA"]),
                ("How are pharmaceutical companies doing?",
                 ["LLY", "PFE", "JNJ", "MRK"]),
                ("Tell me about the banks",
                 ["JPM", "BAC", "WFC", "C"])]:
            with self.subTest(query=query):
                _, disambiguation = analyze_and_disambiguate(query)
                self.assertEqual(disambiguation.assumed_tickers,
                                 assumed)

    def test_precise_retail_query_needs_no_assumptions(self):
        analysis, disambiguation = analyze_and_disambiguate(
            "Analyse Walmart (WMT) revenue growth, profitability "
            "and key risks")
        self.assertEqual(analysis.tickers, ["WMT"])
        self.assertFalse(disambiguation.needed)
        self.assertEqual(disambiguation.assumed_tickers, [])


if __name__ == "__main__":
    unittest.main()
