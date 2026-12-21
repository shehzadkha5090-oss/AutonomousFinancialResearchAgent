"""Day 6 tests: three-layer memory (spec Section 7).

Stdlib only, no network, no chromadb/sentence-transformers needed:
the hashing embedder and local JSON store are the bare-clone path,
and they are what these tests pin. Chroma/MiniLM share the same
interface and are exercised only when installed.
"""

import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from memory.chunking import (
    chunk_document, chunk_filing, chunk_news, chunk_transcript)
from memory.context_manager import (
    ContextManager, estimate_tokens, extract_verbatim, summarise_step)
from memory.embeddings import (
    EMBEDDING_DIM, HashingEmbedder, cosine_similarity, get_embedder)
from memory.episodic import EpisodicLog
from memory.vector_store import LocalVectorStore, MemoryTools


def make_store(**kwargs):
    return LocalVectorStore(embedder=HashingEmbedder(),
                            in_memory=True, **kwargs)


class TestEmbeddings(unittest.TestCase):
    def test_dimension_matches_minilm_spec(self):
        self.assertEqual(len(HashingEmbedder().embed("Azure revenue")),
                         EMBEDDING_DIM)
        self.assertEqual(EMBEDDING_DIM, 384)

    def test_deterministic_and_normalised(self):
        embedder = HashingEmbedder()
        first = embedder.embed("Microsoft Azure cloud revenue growth")
        self.assertEqual(first, embedder.embed(
            "Microsoft Azure cloud revenue growth"))
        self.assertAlmostEqual(cosine_similarity(first, first), 1.0,
                               places=6)

    def test_related_text_scores_higher_than_unrelated(self):
        embedder = HashingEmbedder()
        query = embedder.embed("Azure cloud revenue growth")
        related = embedder.embed("Azure cloud revenue grew strongly")
        unrelated = embedder.embed("banana bread recipe oven temperature")
        self.assertGreater(cosine_similarity(query, related),
                           cosine_similarity(query, unrelated))

    def test_empty_text_is_honest_zero_vector(self):
        self.assertTrue(all(v == 0.0
                            for v in HashingEmbedder().embed("the and of")))
        self.assertEqual(cosine_similarity([0.0, 0.0], [1.0, 0.0]), 0.0)

    def test_fallback_embedder_is_labelled(self):
        self.assertIn("fallback", get_embedder(prefer_model=False).name)


class TestChunking(unittest.TestCase):
    def test_filing_chunks_by_section(self):
        text = ("Business\n\nMicrosoft builds cloud software.\n\n"
                "Risk Factors\n\nCompetition could harm margins.\n\n"
                "Cybersecurity incidents could disrupt Azure.")
        chunks = chunk_filing(text)
        sections = [c.section for c in chunks]
        self.assertIn("Risk Factors", sections)
        risk = [c for c in chunks if c.section == "Risk Factors"][0]
        self.assertIn("Competition", risk.text)

    def test_transcript_keeps_question_with_answer(self):
        text = ("Analyst: How did Azure perform this quarter?\n"
                "CFO: Azure revenue grew 31% year over year.\n"
                "CEO: We remain confident in cloud demand.")
        chunks = chunk_transcript(text)
        qa = [c for c in chunks if "How did Azure" in c.text]
        self.assertEqual(len(qa), 1)
        self.assertIn("grew 31%", qa[0].text)

    def test_news_headline_attached_to_chunks(self):
        chunks = chunk_news("First paragraph.\n\nSecond paragraph.",
                            headline="Azure outage hits customers")
        self.assertTrue(all(c.text.startswith("Azure outage")
                            for c in chunks))

    def test_financial_data_is_one_structured_chunk(self):
        payload = json.dumps({"revenue": 331840000000})
        chunks = chunk_document(payload, "financial_data")
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].section, "structured_json")

    def test_long_text_chunks_are_bounded(self):
        text = "\n\n".join(["Revenue grew strongly. " * 40] * 6)
        chunks = chunk_document(text, "report", max_chars=500)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(c.text) <= 500 for c in chunks))
        self.assertEqual([c.index for c in chunks],
                         list(range(len(chunks))))

    def test_empty_content_no_chunks(self):
        self.assertEqual(chunk_document("   ", "note"), [])


class TestVectorStore(unittest.TestCase):
    def test_store_and_search_roundtrip(self):
        store = make_store()
        result = store.store(
            "Microsoft Azure cloud revenue grew strongly in FY2026.",
            {"ticker": "MSFT", "source_type": "report",
             "date": "2026-12-15", "verified": True})
        self.assertTrue(result["stored"])
        hits = store.search("Azure cloud revenue growth", top_k=3)
        self.assertEqual(len(hits), 1)
        self.assertGreater(hits[0]["similarity_score"], 0)
        self.assertEqual(hits[0]["metadata"]["ticker"], "MSFT")
        self.assertTrue(hits[0]["metadata"]["verified"])

    def test_unverified_by_default(self):
        store = make_store()
        store.store("Some unverified claim about margins.",
                    {"ticker": "MSFT", "source_type": "note"})
        hit = store.search("unverified claim margins")[0]
        self.assertFalse(hit["metadata"]["verified"])

    def test_duplicate_not_stored_twice(self):
        store = make_store()
        args = ("Apple services revenue reached a record.",
                {"ticker": "AAPL", "source_type": "report"})
        first, second = store.store(*args), store.store(*args)
        self.assertTrue(first["stored"])
        self.assertFalse(second["stored"])
        self.assertTrue(second["duplicate"])
        self.assertEqual(first["document_id"], second["document_id"])
        self.assertEqual(store.count(), 1)

    def test_metadata_filter_ticker_and_source(self):
        store = make_store()
        store.store("Azure cloud growth report.",
                    {"ticker": "MSFT", "source_type": "report"})
        store.store("Azure cloud growth news.",
                    {"ticker": "AAPL", "source_type": "news"})
        hits = store.search("Azure cloud growth",
                            filter={"ticker": "msft"})
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["metadata"]["source_type"], "report")

    def test_empty_memory_search_is_empty_not_invented(self):
        self.assertEqual(make_store().search("anything"), [])

    def test_stale_flag_for_old_memory(self):
        store = make_store()
        old = (date.today() - timedelta(days=200)).isoformat()
        store.store("Old Microsoft guidance from long ago.",
                    {"ticker": "MSFT", "source_type": "news",
                     "date": old})
        hit = store.search("Microsoft guidance")[0]
        self.assertTrue(hit["stale"])
        self.assertGreaterEqual(hit["age_days"], 199)

    def test_persistence_across_instances(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = LocalVectorStore(persist_dir=tmp,
                                     embedder=HashingEmbedder())
            first.store("Persistent finding about Apple margins.",
                        {"ticker": "AAPL", "source_type": "report"})
            second = LocalVectorStore(persist_dir=tmp,
                                      embedder=HashingEmbedder())
            self.assertEqual(second.count(), 1)
            self.assertEqual(
                len(second.search("Apple margins finding")), 1)
            # Atomic write leaves no temp files behind.
            self.assertEqual([p.suffix for p in Path(tmp).iterdir()],
                             [".json"])

    def test_delete_removes_document(self):
        store = make_store()
        doc = store.store("Delete me later please.",
                          {"source_type": "note"})["document_id"]
        self.assertEqual(store.delete(doc), 1)
        self.assertEqual(store.count(), 0)
        self.assertEqual(store.delete(doc), 0)

    def test_backend_labelled_not_chroma(self):
        self.assertIn("not Chroma", make_store().backend)


class TestMemoryTools(unittest.TestCase):
    def test_handlers_label_backend_and_hits(self):
        tools = MemoryTools(store=make_store())
        stored = tools.vector_db_store({
            "content": "Microsoft free cash flow was $66.99bn in FY2026.",
            "metadata": {"ticker": "MSFT", "date": "2026-12-15",
                         "source_type": "report"}})
        self.assertTrue(stored["stored"])
        self.assertIn("backend", stored)
        found = tools.vector_db_search(
            {"query": "Microsoft free cash flow", "top_k": 5})
        self.assertEqual(found["memory_hits"], 1)
        self.assertIn("age_days", found["chunks"][0])

    def test_empty_search_note_says_research_externally(self):
        tools = MemoryTools(store=make_store())
        found = tools.vector_db_search({"query": "unknown topic"})
        self.assertEqual(found["memory_hits"], 0)
        self.assertIn("research externally", found["note"])

    def test_live_registry_memory_tools_are_real(self):
        from tools import build_live_registry
        registry = build_live_registry(memory_store=make_store())
        envelope = registry.call("vector_db_search",
                                 {"query": "Microsoft", "top_k": 5})
        self.assertFalse(envelope["mock"])
        # Day 7: no stubs remain in the live registry. Calculator is
        # local, so this stays network-free.
        calc = registry.call("calculation_engine", {
            "calculation_type": "margin",
            "inputs": {"profit": 1, "revenue": 4}})
        self.assertFalse(calc["mock"])


class TestContextManager(unittest.TestCase):
    def test_budget_fractions_match_spec(self):
        manager = ContextManager(max_tokens=10000)
        self.assertEqual(manager.budget("primary"), 4000)
        self.assertEqual(manager.budget("supporting"), 3000)
        self.assertEqual(manager.budget("system"), 2000)
        self.assertEqual(manager.budget("generation"), 1000)

    def test_summarise_keeps_figures_and_dates_verbatim(self):
        text = ("The company talked at length about many things. " * 30
                + "Revenue was $331.84bn for the year ended 2026-06-30, "
                  "gross margin 67.9% [SEC EDGAR 10-K]. "
                + "More narrative followed about the future. " * 30)
        summary = summarise_step(text, max_chars=400)
        self.assertLess(len(summary), len(text))
        self.assertIn("$331.84bn", summary)
        self.assertIn("2026-06-30", summary)

    def test_extract_verbatim(self):
        found = extract_verbatim(
            "Revenue $114.48bn on 2026-09-26, margin 47.9%.")
        self.assertIn("2026-09-26", found["dates"])
        self.assertTrue(any("114.48" in f for f in found["figures"]))

    def test_over_budget_entry_is_summarised(self):
        manager = ContextManager(max_tokens=1000, query="MSFT profile")
        entry = manager.add("primary", "filing", "word " * 5000)
        self.assertTrue(entry.summarised)
        self.assertLessEqual(manager.usage()["total_used"], 1000)

    def test_large_output_only_relevant_chunks_enter(self):
        manager = ContextManager(max_tokens=32000)
        text = "\n\n".join(
            ["Banana bread needs ripe bananas and an oven."] * 3
            + ["Azure cloud revenue growth accelerated sharply."] * 3)
        entries = manager.add_large_output(
            "filing", text, "Azure cloud revenue growth", max_chunks=2)
        self.assertLessEqual(len(entries), 2)
        self.assertIn("Azure", manager.assemble())

    def test_assemble_primary_first_and_token_estimate(self):
        manager = ContextManager(query="Apple earnings")
        manager.add("supporting", "news", "Headline context.")
        manager.complete_step("financials", "Revenue $114.48bn.")
        assembled = manager.assemble()
        self.assertLess(assembled.index("[primary]"),
                        assembled.index("[supporting]"))
        self.assertEqual(estimate_tokens(""), 0)
        self.assertGreater(estimate_tokens("hello world"), 0)


class TestEpisodicLog(unittest.TestCase):
    def test_record_and_stats(self):
        log = EpisodicLog(in_memory=True)
        log.record("Microsoft profile", "company_profile",
                   tools_used=["sec_filing_search", "financial_data_api"],
                   memory_hits=2, external_calls=4)
        log.record("Apple earnings", "earnings",
                   tools_used=["financial_data_api"],
                   tools_failed=["earnings_transcript"],
                   errors=["transcript_unavailable"],
                   fallbacks=["filing_instead_of_transcript"])
        stats = log.stats()
        self.assertEqual(stats["episodes"], 2)
        self.assertEqual(
            stats["tool_reliability"]["financial_data_api"]["used"], 2)
        self.assertEqual(
            stats["tool_reliability"]["earnings_transcript"]
            ["success_rate"], 0.0)
        self.assertEqual(stats["recurring_errors"],
                         {"transcript_unavailable": 1})
        # AB-4 corrected formula: hits / external calls.
        self.assertEqual(log.episodes()[0]["memory_utilisation"], 0.5)

    def test_jsonl_persistence_and_corrupt_line_tolerance(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "episodes.jsonl"
            log = EpisodicLog(path=path)
            log.record("Tesla risks", "risk_analysis",
                       tools_used=["sec_filing_search"])
            with path.open("a", encoding="utf-8") as handle:
                handle.write("{not json\n")
            reloaded = EpisodicLog(path=path)
            self.assertEqual(len(reloaded.episodes()), 1)
            self.assertEqual(reloaded.corrupt_lines, 1)
            self.assertEqual(
                len(reloaded.episodes(query_type="risk_analysis")), 1)
            self.assertEqual(
                len(reloaded.episodes(query_type="earnings")), 0)


if __name__ == "__main__":
    unittest.main()
