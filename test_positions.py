import csv
import unittest
from src.positional_index import CSV, build_index, load_index, phrase_search, tokens
from src.preprocessing.preprocessing import preprocess_text


class SearchTests(unittest.TestCase):
    def test_phrases(self):
        idx = build_index([dict(doc_id="A", document_text="battery of the phone good good")])
        for phrase, expected in [("battery phone", []), ("battery of the phone", ["A"]),
                                 ("GOOD good", ["A"]), ("good good good", []),
                                 ("", []), ("phone battery", []), ("missing", [])]:
            with self.subTest(phrase=phrase):
                self.assertEqual(phrase_search(idx, phrase), expected)

    def test_corpus(self):
        with CSV.open(encoding="utf-8-sig", newline="") as source:
            rows = list(csv.DictReader(source))
        index = build_index(rows)
        self.assertEqual(index, load_index())
        expected = sorted(r["doc_id"] for r in rows if " battery life " in
                          " " + " ".join(w for _, w in tokens(r["document_text"])) + " ")
        self.assertTrue(expected)
        self.assertEqual(phrase_search(index, "battery life"), expected)
        for row in rows[:100]:
            self.assertEqual(preprocess_text(row["document_text"]), row["processed_text"])


if __name__ == "__main__":
    unittest.main()
