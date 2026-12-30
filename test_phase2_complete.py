"""Comprehensive Phase 2 Test Suite for Customer Product Review Search.

Covers:
  - Controlled Synonym Expansion (query_reformulation.py)
  - Search API: 4 modes, Top-K cutoff vs. pagination, reformulation toggle, validation
  - Reformulation API: auto-expand, presets, side-by-side comparison
  - Text & Index API: document inspection, controlled preprocessing comparison,
    multi-document term postings, step-by-step phrase search trace, reload verification
  - Compression API: gzip ratio, space saving, byte/index equality, phrase consistency
  - Evaluation API & CSV alignment: 5 queries, Precision@5, Recall@5(pool), F1@5,
    mean metrics, unjudged tracking, consistency with expand_query()

Run safely from repository root (no overwrites to team reports or historical files):
    python -m unittest test_positions test_query_parser test_phase2_complete -v
"""

import unittest
from pathlib import Path

import pandas as pd

import app as web_app
from compression_api import create_compression_router
from evaluation_api import create_evaluation_router
from query_reformulation import expand_query, list_synonym_rules
from reformulation_api import ComparisonRequest, create_reformulation_router
from text_index_api import create_text_index_router


def _get_endpoint(router, path):
    for route in router.routes:
        if getattr(route, "path", None) == path:
            return staticmethod(route.endpoint)
    raise KeyError(f"Route {path} not found")


class ControlledSynonymExpansionTests(unittest.TestCase):
    def test_supported_phrase_and_term_expansion(self):
        res = expand_query("battery life")
        self.assertTrue(res["expanded"])
        self.assertEqual(res["original_query"], "battery life")
        self.assertEqual(res["added_terms"], ["runtime", "endurance"])
        self.assertEqual(res["revised_query"], "battery life runtime endurance")
        self.assertEqual(len(res["applied_rules"]), 1)

    def test_multiple_eligible_terms(self):
        res = expand_query("wireless headphones")
        self.assertTrue(res["expanded"])
        self.assertIn("bluetooth", res["added_terms"])
        self.assertIn("earphones", res["added_terms"])
        self.assertGreaterEqual(len(res["applied_rules"]), 2)

    def test_duplicate_and_stem_prevention(self):
        res = expand_query("battery life runtime")
        self.assertNotIn("runtime", res["added_terms"])
        self.assertIn("endurance", res["added_terms"])

    def test_case_normalization(self):
        lower = expand_query("laptop backpack")
        upper = expand_query("LAPTOP BACKPACK")
        self.assertEqual(lower["added_terms"], upper["added_terms"])

    def test_unsupported_and_empty_queries(self):
        unsupported = expand_query("qwertyxyz nonexistent")
        self.assertFalse(unsupported["expanded"])
        self.assertEqual(unsupported["revised_query"], "qwertyxyz nonexistent")
        self.assertEqual(unsupported["added_terms"], [])

        empty = expand_query("   ")
        self.assertFalse(empty["expanded"])
        self.assertEqual(empty["revised_query"], "")

    def test_rules_dictionary_non_empty(self):
        rules = list_synonym_rules()
        self.assertGreater(len(rules["phrase_rules"]), 0)
        self.assertGreater(len(rules["term_rules"]), 0)


class SearchApiTopKPaginationReformulationTests(unittest.TestCase):
    def test_top_k_cutoffs_and_pagination(self):
        r5 = web_app.search(q="battery life", mode="keyword", top_k=5, page=1, page_size=5, reformulate=False)
        r10 = web_app.search(q="battery life", mode="keyword", top_k=10, page=1, page_size=5, reformulate=False)
        r20 = web_app.search(q="battery life", mode="keyword", top_k=20, page=4, page_size=5, reformulate=False)

        self.assertEqual(r5["status"], "ok")
        self.assertEqual(r5["selected_results"], 5)
        self.assertEqual(r5["total_pages"], 1)
        self.assertGreater(r5["total_results"], 5)

        self.assertEqual(r10["selected_results"], 10)
        self.assertEqual(r10["total_pages"], 2)
        self.assertEqual(len(r10["results"]), 5)

        self.assertEqual(r20["selected_results"], 20)
        self.assertEqual(r20["total_pages"], 4)
        self.assertEqual(r20["page"], 4)
        self.assertEqual(len(r20["results"]), 5)

    def test_out_of_range_page_rejected_cleanly(self):
        res = web_app.search(q="battery life", mode="keyword", top_k=5, page=2, page_size=5, reformulate=False)
        self.assertEqual(res["status"], "error")
        self.assertIn("exceeds available pages", res["message"])

    def test_fewer_matches_than_top_k(self):
        res = web_app.search(q="gasoline smell", mode="keyword", top_k=50, page=1, page_size=5, reformulate=False)
        self.assertEqual(res["status"], "ok")
        self.assertLessEqual(res["selected_results"], 50)
        self.assertEqual(res["selected_results"], min(50, res["total_results"]))

    def test_reformulation_toggle_enabled_vs_disabled(self):
        disabled = web_app.search(q="laptop backpack", mode="keyword", top_k=5, page=1, page_size=5, reformulate=False)
        enabled = web_app.search(q="laptop backpack", mode="keyword", top_k=5, page=1, page_size=5, reformulate=True)

        self.assertFalse(disabled["reformulation"]["applied"])
        self.assertEqual(disabled["executed_query"], "laptop backpack")

        self.assertTrue(enabled["reformulation"]["applied"])
        self.assertTrue(enabled["reformulation"]["expanded"])
        self.assertEqual(enabled["executed_query"], expand_query("laptop backpack")["revised_query"])

    def test_exact_modes_ignore_ranked_top_k_and_reformulation(self):
        phrase = web_app.search(q='"battery life"', mode="phrase", top_k=5, page=1, page_size=5, reformulate=True)
        self.assertEqual(phrase["status"], "ok")
        self.assertEqual(phrase["mode"], "phrase")
        self.assertFalse(phrase["reformulation"]["applied"])
        self.assertIsNone(phrase["top_k"])
        self.assertEqual(phrase["selected_results"], phrase["total_results"])
        self.assertIsNone(phrase["results"][0]["score"])
        self.assertEqual(phrase["results"][0]["highlight_phrases"], ["battery life"])

        prox = web_app.search(q="battery NEAR/3 life", mode="proximity", top_k=5, page=1, page_size=5, reformulate=True)
        self.assertEqual(prox["status"], "ok")
        self.assertEqual(prox["mode"], "proximity")
        self.assertFalse(prox["reformulation"]["applied"])
        self.assertIsNone(prox["results"][0]["score"])

        boolean = web_app.search(q="battery AND NOT headphones", mode="boolean", top_k=5, page=1, page_size=5, reformulate=False)
        self.assertEqual(boolean["status"], "ok")
        self.assertNotIn("headphones", boolean["results"][0]["highlight_terms"])

    def test_validation_and_no_match(self):
        for q, mode in [
            ("", "keyword"),
            ("   ", "keyword"),
            ('"unmatched', "phrase"),
            ("battery NEAR/0 life", "proximity"),
            ("battery AND", "boolean"),
        ]:
            res = web_app.search(q=q, mode=mode, top_k=5, page=1, page_size=5, reformulate=False)
            self.assertEqual(res["status"], "error")

        no_match = web_app.search(q="zzzxxyyqqq", mode="keyword", top_k=5, page=1, page_size=5, reformulate=False)
        self.assertEqual(no_match["status"], "ok")
        self.assertEqual(no_match["total_results"], 0)
        self.assertEqual(no_match["selected_results"], 0)


class ReformulationApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.router = create_reformulation_router(web_app.engine)
        cls.expand_ep = _get_endpoint(cls.router, "/api/reformulation/expand")
        cls.queries_ep = _get_endpoint(cls.router, "/api/reformulation/queries")
        cls.compare_ep = _get_endpoint(cls.router, "/api/reformulation/compare")

    def test_expand_and_compare_consistency(self):
        exp = self.expand_ep(q="phone charger")
        self.assertEqual(exp["status"], "ok")
        self.assertTrue(exp["expanded"])

        comp = self.compare_ep(
            ComparisonRequest(
                original_query="phone charger",
                reformulated_query=exp["revised_query"],
            )
        )
        self.assertEqual(comp["status"], "ok")
        self.assertTrue(comp["matches_auto_expansion"])
        self.assertEqual(len(comp["original"]["results"]), 5)
        self.assertEqual(len(comp["reformulated"]["results"]), 5)

    def test_presets_match_five_evaluation_queries(self):
        presets = self.queries_ep()
        self.assertEqual(presets["status"], "ok")
        self.assertEqual(len(presets["queries"]), 5)
        for item in presets["queries"]:
            self.assertEqual(
                item["reformulated_query"],
                expand_query(item["original_query"])["revised_query"],
            )


class TextIndexAndPreprocessingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.router = create_text_index_router(web_app.engine)
        cls.compare_ep = _get_endpoint(cls.router, "/api/text-index/preprocessing-compare")
        cls.term_ep = _get_endpoint(cls.router, "/api/text-index/term/{term}")
        cls.trace_ep = _get_endpoint(cls.router, "/api/text-index/phrase-trace")
        cls.verify_ep = _get_endpoint(cls.router, "/api/text-index/verify-phrase")

    def test_controlled_preprocessing_comparison(self):
        res = self.compare_ep(doc_id="R05569", q="the battery of the phone is not bad")
        self.assertEqual(res["status"], "ok")
        self.assertGreater(
            res["retained"]["document_token_count"],
            res["removed"]["document_token_count"],
        )
        self.assertGreater(
            res["retained"]["query_token_count"],
            res["removed"]["query_token_count"],
        )
        self.assertIn("not", res["preserved_negations_query"])
        self.assertIn("not", res["removed"]["query_tokens"])
        self.assertIn("the", res["removed_query_stopwords"])

    def test_multi_document_term_postings_and_pagination(self):
        res = self.term_ep(term="battery", page=1, page_size=10)
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["normalized_term"], "battery")
        self.assertGreater(res["document_frequency"], 100)
        self.assertEqual(len(res["postings"]), 10)

        missing = self.term_ep(term="zzzxxyyqqq", page=1, page_size=10)
        self.assertEqual(missing["status"], "ok")
        self.assertEqual(missing["document_frequency"], 0)

    def test_phrase_trace_and_reload_verification(self):
        trace = self.trace_ep(q="battery life", sample_limit=8)
        self.assertEqual(trace["status"], "ok")
        self.assertEqual(trace["normalized_tokens"], ["battery", "life"])
        self.assertTrue(trace["matches_production_search"])
        self.assertGreater(trace["candidate_count"], 0)
        self.assertGreater(trace["final_match_count"], 0)
        self.assertGreater(len(trace["adjacency_checks"]), 0)

        no_match = self.trace_ep(q="smell gasoline", sample_limit=8)
        self.assertEqual(no_match["status"], "ok")
        self.assertEqual(no_match["final_match_count"], 0)

        verify = self.verify_ep(q="battery life")
        self.assertEqual(verify["status"], "ok")
        self.assertTrue(verify["verified"])
        self.assertEqual(verify["before_doc_ids"], verify["after_doc_ids"])


class CompressionApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.router = create_compression_router(web_app.engine)
        cls.metrics_ep = _get_endpoint(cls.router, "/api/compression/metrics")

    def test_compression_metrics_and_lossless_verification(self):
        res = self.metrics_ep(refresh=True)
        self.assertEqual(res["status"], "ok")
        self.assertTrue(res["bytes_identical"])
        self.assertTrue(res["index_identical"])
        self.assertTrue(res["lossless"])
        self.assertTrue(res["phrase_test"]["verified"])
        self.assertGreater(res["original_size_bytes"], res["compressed_size_bytes"])

        expected_ratio = round(res["original_size_bytes"] / res["compressed_size_bytes"], 3)
        expected_saved = round((1 - res["compressed_size_bytes"] / res["original_size_bytes"]) * 100, 2)
        self.assertAlmostEqual(res["compression_ratio"], expected_ratio, places=3)
        self.assertAlmostEqual(res["space_saved_percent"], expected_saved, places=2)


class EvaluationApiAndAlignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.router = create_evaluation_router()
        cls.queries_ep = _get_endpoint(cls.router, "/api/evaluation/queries")
        cls.summary_ep = _get_endpoint(cls.router, "/api/evaluation/summary")
        cls.query_ep = _get_endpoint(cls.router, "/api/evaluation/query/{query_id}")

    def test_primary_team_evaluation_matches_saved_csv(self):
        qres = self.queries_ep(experiment="team")
        self.assertEqual(qres["status"], "ok")
        self.assertEqual(qres["experiment"], "team")
        self.assertEqual(len(qres["queries"]), 5)

        summary = self.summary_ep(experiment="team")
        self.assertEqual(summary["status"], "ok")
        self.assertEqual(summary["experiment"], "team")
        self.assertEqual(summary["metrics_source"], "comparison_metrics.csv")

        df = pd.read_csv(Path("src/evaluation/comparison_metrics.csv"), encoding="utf-8-sig")
        orig_mean = df[(df["query_id"] == "MEAN") & (df["run_type"] == "Original")].iloc[0]
        ref_mean = df[(df["query_id"] == "MEAN") & (df["run_type"] == "Reformulated")].iloc[0]

        self.assertAlmostEqual(summary["original"]["f1_at_5"], float(orig_mean["F1@5"]), places=4)
        self.assertAlmostEqual(summary["reformulated"]["f1_at_5"], float(ref_mean["F1@5"]), places=4)

    def test_synonym_experiment_uses_extended_pool_and_zero_unjudged(self):
        qres = self.queries_ep(experiment="synonym")
        self.assertEqual(qres["status"], "ok")
        self.assertEqual(qres["experiment"], "synonym")
        self.assertEqual(len(qres["queries"]), 5)

        for q in qres["queries"]:
            expected_rev = expand_query(q["original_query"])["revised_query"]
            self.assertEqual(q["reformulated_query"], expected_rev)

            detail = self.query_ep(query_id=q["query_id"], experiment="synonym")
            self.assertEqual(detail["status"], "ok")
            self.assertEqual(detail["experiment"], "synonym")
            self.assertEqual(detail["top_k"], 5)
            self.assertEqual(len(detail["original"]["documents"]), 5)
            self.assertEqual(len(detail["reformulated"]["documents"]), 5)
            self.assertEqual(detail["original"]["unjudged_count"], 0)
            self.assertEqual(detail["reformulated"]["unjudged_count"], 0)

        summary = self.summary_ep(experiment="synonym")
        self.assertEqual(summary["status"], "ok")
        self.assertEqual(summary["experiment"], "synonym")
        self.assertEqual(summary["metrics_source"], "synonym_extended_metrics.csv")
        self.assertEqual(summary["unjudged_original_total"], 0)
        self.assertEqual(summary["unjudged_reformulated_total"], 0)

        ext_df = pd.read_csv(Path("src/evaluation/synonym_extended_metrics.csv"), encoding="utf-8-sig")
        orig_mean = ext_df[(ext_df["query_id"] == "MEAN") & (ext_df["run_type"] == "Original")].iloc[0]
        ref_mean = ext_df[(ext_df["query_id"] == "MEAN") & (ext_df["run_type"] == "Reformulated")].iloc[0]
        self.assertAlmostEqual(summary["original"]["f1_at_5"], float(orig_mean["F1@5"]), places=4)
        self.assertAlmostEqual(summary["reformulated"]["f1_at_5"], float(ref_mean["F1@5"]), places=4)

    def test_experiment_isolation_and_query_switching(self):
        # Default experiment must be 'team'
        default_summary = self.summary_ep(experiment="team")
        synonym_summary = self.summary_ep(experiment="synonym")
        self.assertNotEqual(default_summary["metrics_source"], synonym_summary["metrics_source"])
        self.assertEqual(default_summary["metrics_source"], "comparison_metrics.csv")
        self.assertEqual(synonym_summary["metrics_source"], "synonym_extended_metrics.csv")

        # Switching across Q1..Q5 preserves strict experiment isolation
        for qid in ["Q1", "Q2", "Q3", "Q4", "Q5"]:
            team_q = self.query_ep(query_id=qid, experiment="team")
            syn_q = self.query_ep(query_id=qid, experiment="synonym")
            self.assertEqual(team_q["experiment"], "team")
            self.assertEqual(syn_q["experiment"], "synonym")
            self.assertEqual(team_q["metrics_source"], "comparison_metrics.csv")
            self.assertEqual(syn_q["metrics_source"], "synonym_extended_metrics.csv")
            self.assertNotEqual(team_q["reformulated_query"], syn_q["reformulated_query"])

    def test_extended_judgments_review_csv_and_loader(self):
        review_path = Path("src/evaluation/synonym_unjudged_review.csv")
        self.assertTrue(review_path.exists())
        review_df = pd.read_csv(review_path, dtype=str, encoding="utf-8-sig").fillna("")
        self.assertEqual(
            list(review_df.columns),
            ["query_id", "information_need", "doc_id", "title", "full_review", "relevance"],
        )
        self.assertEqual(len(review_df), 14)
        self.assertTrue(review_df["relevance"].isin({"0", "1"}).all())

        from synonym_evaluation import load_judgments
        base_df = load_judgments()
        ext_df = load_judgments(extended_path=review_path)
        self.assertEqual(len(ext_df), len(base_df) + 14)


if __name__ == "__main__":
    unittest.main()
