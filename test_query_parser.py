"""Tests and report generator for Phase 2, Step 2 (query_parser.py).

Run from repository root:
  python test_query_parser.py
"""

from pathlib import Path
import unittest

from src.positional_index import phrase_search
from src.query_parser import SearchEngine, parse_query, search_proximity


REPORT_FILE = Path(__file__).resolve().parent / "reports" / "query_syntax_report.txt"


class QueryParserUnitTests(unittest.TestCase):
    """Deterministic tests on a tiny synthetic positional index."""

    def setUp(self):
        # D1: battery(0) life(1) is great(3)
        # D2: life(0) of(1) my(2) phone(3) battery(4)  -> reversed, distance = 4
        # D3: battery(0) very(1) long(2) life(3)       -> distance = 3
        self.synth_index = {
            "battery": {"D1": [0], "D2": [4], "D3": [0]},
            "life": {"D1": [1], "D2": [0], "D3": [3]},
            "great": {"D1": [3]},
        }

    def test_phrase_adjacency_and_order(self):
        self.assertEqual(phrase_search(self.synth_index, "battery life"), ["D1"])
        self.assertEqual(phrase_search(self.synth_index, "life battery"), [])

    def test_proximity_boundaries(self):
        self.assertEqual(search_proximity(self.synth_index, "battery", "life", 1), ["D1"])
        self.assertEqual(search_proximity(self.synth_index, "battery", "life", 3), ["D1", "D3"])
        self.assertEqual(
            search_proximity(self.synth_index, "battery", "life", 4),
            ["D1", "D2", "D3"],
        )
        self.assertEqual(search_proximity(self.synth_index, "battery", "great", 2), [])

    def test_empty_and_invalid_syntax(self):
        invalid_cases = [
            "",
            "   ",
            None,
            '"battery life',          # unmatched quote
            '""',                     # empty quotes
            '"   "',                  # whitespace-only quotes
            '"battery" life',         # extra text outside quotes
            '"!@#"',                  # no searchable tokens
            "battery NEAR/ life",     # missing k
            "battery NEAR/0 life",    # k < 1
            "battery NEAR/-2 life",   # negative k
            "battery NEAR/3",         # missing second term
            "don't NEAR/3 work",      # contraction expands to 2 tokens
            "battery AND",            # trailing operator
            "OR battery",             # leading binary operator
            "battery AND OR life",    # consecutive operators
            "NOT",                    # lone NOT
            "battery NOT life",       # missing AND/OR before NOT
        ]
        for query in invalid_cases:
            with self.subTest(query=query):
                parsed = parse_query(query)
                self.assertFalse(parsed["valid"], msg=f"Expected invalid: {query!r}")
                self.assertTrue(parsed["error"])

    def test_auto_mode_quotes_before_boolean(self):
        parsed = parse_query('"not good"')
        self.assertTrue(parsed["valid"])
        self.assertEqual(parsed["mode"], "phrase")

    def test_lowercase_and_stays_keyword_in_auto(self):
        parsed = parse_query("the and of")
        self.assertTrue(parsed["valid"])
        self.assertEqual(parsed["mode"], "keyword")


class QueryParserIntegrationTests(unittest.TestCase):
    """Integration tests against the real Phase 1/2 dataset and positional index."""

    @classmethod
    def setUpClass(cls):
        cls.engine = SearchEngine()

    def test_real_phrase_success_and_non_adjacent_doc(self):
        res = self.engine.search('"battery life"')
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["mode"], "phrase")
        self.assertGreater(res["total_results"], 0)
        # From Phase2.md recorded run: R00136=[23],[24], R02908=[495],[457]
        self.assertIn("R00136", res["doc_ids"])
        self.assertNotIn("R02908", res["doc_ids"])

    def test_real_proximity_success_and_out_of_range_doc(self):
        res = self.engine.search("battery NEAR/3 life")
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["mode"], "proximity")
        self.assertIn("R00136", res["doc_ids"])
        self.assertNotIn("R02908", res["doc_ids"])  # distance = 38 > 3

    def test_real_boolean_queries(self):
        r_and = self.engine.search("battery AND life")
        r_or = self.engine.search("battery OR headphones")
        r_batt = self.engine.search("battery", mode="boolean")
        r_head = self.engine.search("headphones", mode="boolean")
        r_and_not = self.engine.search("battery AND NOT headphones")
        r_not = self.engine.search("NOT battery")

        for r in (r_and, r_or, r_batt, r_head, r_and_not, r_not):
            self.assertEqual(r["status"], "ok")
            self.assertEqual(r["mode"], "boolean")

        self.assertEqual(
            set(r_and_not["doc_ids"]),
            set(r_batt["doc_ids"]) - set(r_head["doc_ids"]),
        )
        self.assertEqual(
            set(r_or["doc_ids"]),
            set(r_batt["doc_ids"]) | set(r_head["doc_ids"]),
        )
        self.assertEqual(
            set(r_not["doc_ids"]),
            self.engine.all_docs - set(r_batt["doc_ids"]),
        )

    def test_real_keyword_ranked_search(self):
        res = self.engine.search("wireless headphones sound quality", top_k=5)
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["mode"], "keyword")
        self.assertEqual(len(res["results"]), 5)
        scores = [r["score"] for r in res["results"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertIn("R10809", res["doc_ids"])

    def test_real_empty_and_invalid_do_not_crash(self):
        for bad in ["", "   ", '"battery life', '""', "battery NEAR/0 life", "battery AND"]:
            res = self.engine.search(bad)
            self.assertEqual(res["status"], "error")
            self.assertEqual(res["results"], [])
            self.assertTrue(res["message"])

    def test_explicit_modes_for_web_ui(self):
        res_phrase = self.engine.search("battery life", mode="phrase")
        self.assertEqual(res_phrase["status"], "ok")
        self.assertIn("R00136", res_phrase["doc_ids"])

        res_bool_lower = self.engine.search("battery and life", mode="boolean")
        self.assertEqual(res_bool_lower["status"], "ok")
        self.assertEqual(res_bool_lower["mode"], "boolean")

        res_bad_mode = self.engine.search("battery", mode="wildcard")
        self.assertEqual(res_bad_mode["status"], "error")


def _min_distance(pos1, pos2):
    return min((abs(p2 - p1) for p1 in pos1 for p2 in pos2 if p1 != p2), default=None)


def generate_report():
    engine = SearchEngine()
    idx = engine.positional_index
    lines = [
        "CUSTOMER PRODUCT REVIEW SEARCH - PHASE 2 STEP 2",
        "QUERY SYNTAX, PROXIMITY, AND VALIDATION REPORT",
        "=" * 60,
        "",
        "Supported Query Modes:",
        '  1. Quoted Exact Phrase:  "battery life"',
        "  2. Proximity (NEAR/k):   battery NEAR/3 life   (1 <= |p2 - p1| <= k, either order)",
        "  3. Boolean (Phase 1):    battery AND life | battery OR headphones | battery AND NOT headphones | NOT battery",
        "  4. Keyword TF-IDF:       wireless headphones sound quality",
        "",
        "Positional Verification (Real Documents):",
    ]

    for doc_id in ("R00136", "R02908"):
        p_batt = idx.get("battery", {}).get(doc_id, [])
        p_life = idx.get("life", {}).get(doc_id, [])
        dist = _min_distance(p_batt, p_life)
        lines.append(
            f"  {doc_id}: battery={p_batt}, life={p_life}, min_distance={dist}"
        )

    demo_queries = [
        ("Phrase (success)", '"battery life"', "auto"),
        ("Phrase (test reversed order)", '"life battery"', "auto"),
        ("Phrase (guaranteed fail)", '"smell gasoline"', "auto"),
        ("Proximity (success)", "battery NEAR/3 life", "auto"),
        ("Proximity (fail - far/missing)", "gasoline NEAR/1 headphones", "auto"),
        ("Boolean AND", "battery AND life", "auto"),
        ("Boolean OR", "battery OR headphones", "auto"),
        ("Boolean AND NOT", "battery AND NOT headphones", "auto"),
        ("Keyword ranked (top 5)", "wireless headphones sound quality", "auto"),
        ("Empty query", "", "auto"),
        ("Whitespace query", "   ", "auto"),
        ("Invalid unmatched quote", '"battery life', "auto"),
        ("Invalid empty quotes", '""', "auto"),
        ("Invalid NEAR syntax", "battery NEAR/0 life", "auto"),
        ("Invalid Boolean syntax", "battery AND", "auto"),
    ]

    lines.extend(["", "Query Execution Log:", "-" * 60])
    for label, query, mode in demo_queries:
        res = engine.search(query, mode=mode, top_k=5)
        lines.append(f"[{label}] query={query!r}")
        lines.append(
            f"  status={res['status']} | mode={res['mode']} | total_results={res['total_results']}"
        )
        lines.append(f"  message: {res['message']}")
        if res["results"]:
            sample_ids = [
                f"{r['doc_id']}({r['score']})" if r["score"] is not None else r["doc_id"]
                for r in res["results"][:5]
            ]
            lines.append(f"  sample: {', '.join(sample_ids)}")
        lines.append("")

    report_text = "\n".join(lines)
    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text(report_text, encoding="utf-8")
    print(report_text)
    print(f"\nReport saved to: {REPORT_FILE}")


if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = unittest.TestSuite([
        loader.loadTestsFromTestCase(QueryParserUnitTests),
        loader.loadTestsFromTestCase(QueryParserIntegrationTests),
    ])
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    print("\n" + "=" * 60)
    generate_report()
    raise SystemExit(0 if result.wasSuccessful() else 1)