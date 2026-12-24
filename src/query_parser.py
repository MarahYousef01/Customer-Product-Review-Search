"""Phase 2, Step 2: Advanced query parsing, validation, and unified search engine.

Supports:
  - Quoted exact phrases:  "battery life"
  - Proximity search:      battery NEAR/3 life   (1 <= |p2 - p1| <= k, either order)
  - Boolean search:        battery AND life | battery OR headphones | battery AND NOT headphones | NOT battery
  - Keyword ranked search: wireless headphones sound quality

Run from repository root:
  python src/query_parser.py
"""

import re
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

if __package__:
    from .positional_index import CSV, load_index, phrase_search
    from .preprocessing.preprocessing import preprocess_text, tokenize
else:
    from positional_index import CSV, load_index, phrase_search
    from preprocessing.preprocessing import preprocess_text, tokenize


VALID_MODES = {"auto", "keyword", "boolean", "phrase", "proximity"}
UPPER_BOOL_OPS = {"AND", "OR", "NOT"}


def _normalize_quotes(text):
    """Convert smart/curly double quotes to standard ASCII double quotes."""
    return text.replace("\u201c", '"').replace("\u201d", '"')


def _make_snippet(text, max_len=200):
    """Return a clean short snippet without cutting words in the middle."""
    clean = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(clean) <= max_len:
        return clean
    return clean[:max_len].rsplit(" ", 1)[0] + "..."


class _BooleanParser:
    """Recursive-descent parser for Boolean queries (precedence: NOT > AND > OR)."""

    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def consume(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse(self):
        node = self.parse_or()
        if self.peek() is not None:
            unexpected = self.peek()
            if unexpected == "NOT":
                raise ValueError(
                    "Invalid Boolean syntax: use 'AND NOT' or 'OR NOT' before NOT "
                    "(e.g., battery AND NOT headphones)."
                )
            raise ValueError(
                f"Invalid Boolean syntax: unexpected token '{unexpected}'. "
                "Use AND or OR between search terms."
            )
        return node

    def parse_or(self):
        node = self.parse_and()
        while self.peek() == "OR":
            self.consume()
            right = self.parse_and()
            node = ("OR", node, right)
        return node

    def parse_and(self):
        node = self.parse_not()
        while self.peek() == "AND":
            self.consume()
            right = self.parse_not()
            node = ("AND", node, right)
        return node

    def parse_not(self):
        tok = self.peek()
        if tok is None:
            raise ValueError(
                "Invalid Boolean syntax: incomplete expression (missing search term)."
            )
        if tok == "NOT":
            self.consume()
            if self.peek() is None:
                raise ValueError(
                    "Invalid Boolean syntax: missing search term after 'NOT'."
                )
            if self.peek() in UPPER_BOOL_OPS:
                raise ValueError(
                    f"Invalid Boolean syntax: unexpected operator '{self.peek()}' after 'NOT'."
                )
            return ("NOT", ("TERM", self.consume()))
        if tok in {"AND", "OR"}:
            raise ValueError(
                f"Invalid Boolean syntax: unexpected operator '{tok}'."
            )
        return ("TERM", self.consume())


def _parse_phrase_input(q, require_quotes):
    """Validate and parse a phrase query."""
    if q.count('"') % 2 != 0:
        return {
            "valid": False,
            "mode": "phrase",
            "raw_query": q,
            "error": 'Invalid syntax: unmatched quotation mark ("). '
                     'Example: "battery life"',
        }

    if '"' in q:
        match = re.fullmatch(r'"([^"]*)"', q)
        if not match:
            return {
                "valid": False,
                "mode": "phrase",
                "raw_query": q,
                "error": 'Invalid syntax: enter a single quoted phrase at a time. '
                         'Example: "battery life"',
            }
        phrase_text = match.group(1).strip()
    elif require_quotes:
        return {
            "valid": False,
            "mode": "phrase",
            "raw_query": q,
            "error": 'Invalid phrase syntax: wrap the phrase in double quotes. '
                     'Example: "battery life"',
        }
    else:
        phrase_text = q

    if not phrase_text:
        return {
            "valid": False,
            "mode": "phrase",
            "raw_query": q,
            "error": "Invalid syntax: quoted phrase cannot be empty.",
        }

    terms = tokenize(phrase_text)
    if not terms:
        return {
            "valid": False,
            "mode": "phrase",
            "raw_query": q,
            "error": "Invalid phrase: no searchable words or numbers found inside quotes.",
        }

    return {
        "valid": True,
        "mode": "phrase",
        "raw_query": q,
        "phrase_text": phrase_text,
        "terms": terms,
        "error": None,
    }


def _parse_proximity_input(q):
    """Validate and parse a proximity query: term1 NEAR/k term2."""
    if '"' in q:
        return {
            "valid": False,
            "mode": "proximity",
            "raw_query": q,
            "error": "Invalid proximity syntax: do not use quotes with NEAR/k. "
                     "Example: battery NEAR/3 life",
        }

    match = re.fullmatch(r"(\S+)\s+NEAR/(\d+)\s+(\S+)", q, flags=re.IGNORECASE)
    if not match:
        return {
            "valid": False,
            "mode": "proximity",
            "raw_query": q,
            "error": "Invalid proximity syntax. Use: term1 NEAR/k term2 "
                     "(k must be a positive integer). Example: battery NEAR/3 life",
        }

    raw_t1, k_str, raw_t2 = match.groups()
    distance = int(k_str)
    if distance < 1:
        return {
            "valid": False,
            "mode": "proximity",
            "raw_query": q,
            "error": "Invalid proximity distance: k in NEAR/k must be >= 1.",
        }

    t1_tokens = tokenize(raw_t1)
    t2_tokens = tokenize(raw_t2)
    if len(t1_tokens) != 1 or len(t2_tokens) != 1:
        return {
            "valid": False,
            "mode": "proximity",
            "raw_query": q,
            "error": "Invalid proximity syntax: each side of NEAR/k must be a single "
                     "searchable word or number token. Example: battery NEAR/3 life",
        }

    return {
        "valid": True,
        "mode": "proximity",
        "raw_query": q,
        "term1": t1_tokens[0],
        "term2": t2_tokens[0],
        "terms": [t1_tokens[0], t2_tokens[0]],
        "distance": distance,
        "error": None,
    }


def _parse_boolean_input(q, case_insensitive_ops):
    """Validate and parse a Boolean query into an AST."""
    if '"' in q:
        return {
            "valid": False,
            "mode": "boolean",
            "raw_query": q,
            "error": 'Invalid Boolean syntax: quotes are not supported inside Boolean mode. '
                     'Use exact phrase mode for "battery life".',
        }

    raw_tokens = q.split()
    tokens = [
        tok.upper() if case_insensitive_ops and tok.upper() in UPPER_BOOL_OPS else tok
        for tok in raw_tokens
    ]
    try:
        ast = _BooleanParser(tokens).parse()
    except ValueError as exc:
        return {
            "valid": False,
            "mode": "boolean",
            "raw_query": q,
            "error": str(exc),
        }

    return {
        "valid": True,
        "mode": "boolean",
        "raw_query": q,
        "ast": ast,
        "terms": [t for t in tokens if t not in UPPER_BOOL_OPS],
        "error": None,
    }


def parse_query(raw_query, mode="auto"):
    """Validate and parse a user query without requiring the index to be loaded.

    In 'auto' mode, quotes trigger phrase search, NEAR/ triggers proximity,
    uppercase AND/OR/NOT trigger Boolean search, and anything else runs
    keyword (TF-IDF ranked) search.
    """
    selected_mode = (mode or "auto").strip().lower()
    if selected_mode not in VALID_MODES:
        return {
            "valid": False,
            "mode": None,
            "raw_query": "" if raw_query is None else str(raw_query),
            "error": f"Unknown search mode '{mode}'. Choose from: {', '.join(sorted(VALID_MODES))}.",
        }

    if raw_query is None or not isinstance(raw_query, str) or not raw_query.strip():
        return {
            "valid": False,
            "mode": None if selected_mode == "auto" else selected_mode,
            "raw_query": "" if raw_query is None else str(raw_query),
            "error": "Query cannot be empty. Please enter a keyword, phrase, Boolean, or proximity query.",
        }

    q = _normalize_quotes(raw_query.strip())

    # Explicit modes (useful for the Step 6 web interface dropdown)
    if selected_mode == "phrase":
        return _parse_phrase_input(q, require_quotes=False)
    if selected_mode == "proximity":
        return _parse_proximity_input(q)
    if selected_mode == "boolean":
        return _parse_boolean_input(q, case_insensitive_ops=True)
    if selected_mode == "keyword":
        return {
            "valid": True,
            "mode": "keyword",
            "raw_query": q,
            "terms": tokenize(q),
            "error": None,
        }

    # Auto-detection mode (check quotes BEFORE Boolean so "not good" stays a phrase)
    if '"' in q:
        return _parse_phrase_input(q, require_quotes=True)

    if re.search(r"\bNEAR\s*/", q, flags=re.IGNORECASE):
        return _parse_proximity_input(q)

    if any(tok in UPPER_BOOL_OPS for tok in q.split()):
        return _parse_boolean_input(q, case_insensitive_ops=False)

    return {
        "valid": True,
        "mode": "keyword",
        "raw_query": q,
        "terms": tokenize(q),
        "error": None,
    }


def search_proximity(positional_index, term1, term2, max_distance):
    """Return sorted doc IDs where term1 and term2 appear within max_distance positions.

    Definition (either order): 1 <= |pos(term2) - pos(term1)| <= max_distance.
    Follows Step 5 rule: intersect candidate document IDs before checking positions.
    """
    if isinstance(max_distance, bool) or not isinstance(max_distance, int) or max_distance < 1:
        raise ValueError("max_distance must be a positive integer (>= 1).")

    postings1 = positional_index.get(term1, {})
    postings2 = positional_index.get(term2, {})
    if not postings1 or not postings2:
        return []

    candidate_docs = set(postings1.keys()) & set(postings2.keys())
    matches = []

    for doc_id in sorted(candidate_docs):
        pos1_list = postings1[doc_id]
        pos2_list = postings2[doc_id]
        found = False
        for p1 in pos1_list:
            for p2 in pos2_list:
                if 1 <= abs(p2 - p1) <= max_distance:
                    found = True
                    break
            if found:
                break
        if found:
            matches.append(doc_id)

    return matches


class SearchEngine:
    """Unified Phase 2 engine combining positional, Boolean, and TF-IDF ranked search."""

    def __init__(self, csv_path=CSV):
        self.csv_path = csv_path
        self.df = pd.read_csv(csv_path, dtype={"doc_id": str}, encoding="utf-8-sig")
        self.df["doc_id"] = self.df["doc_id"].fillna("").astype(str).str.strip()
        self.df["title"] = self.df["title"].fillna("").astype(str)
        self.df["review_text"] = self.df["review_text"].fillna("").astype(str)
        self.df["processed_text"] = self.df["processed_text"].fillna("").astype(str)

        # Lookup table for fast result formatting (doc_id, title, snippet)
        self._doc_map = {
            row.doc_id: {
                "doc_id": row.doc_id,
                "title": row.title,
                "snippet": _make_snippet(row.review_text),
            }
            for row in self.df.itertuples(index=False)
        }
        self.all_docs = set(self._doc_map.keys())

        # Step 4/5: Rama's saved positional index (loaded once at startup)
        self.positional_index = load_index()

        # Phase 1-compatible inverted index built from processed_text
        self.inverted_index = {}
        for doc_id, proc_text in zip(self.df["doc_id"], self.df["processed_text"]):
            for term in set(proc_text.split()):
                self.inverted_index.setdefault(term, set()).add(doc_id)

        # Phase 1-compatible TF-IDF model (same settings as src/ranked_search.py)
        self.vectorizer = TfidfVectorizer(
            tokenizer=str.split,
            token_pattern=None,
            lowercase=False,
        )
        self.tfidf_matrix = self.vectorizer.fit_transform(self.df["processed_text"])

    def _format_exact_results(self, doc_ids):
        return [
            {**self._doc_map[doc_id], "score": None}
            for doc_id in doc_ids
            if doc_id in self._doc_map
        ]

    def _eval_boolean(self, node):
        kind = node[0]
        if kind == "TERM":
            tokens = preprocess_text(node[1]).split()
            if not tokens:
                return set()
            result = set(self.inverted_index.get(tokens[0], set()))
            for tok in tokens[1:]:
                result &= self.inverted_index.get(tok, set())
            return result
        if kind == "NOT":
            return self.all_docs - self._eval_boolean(node[1])
        if kind == "AND":
            return self._eval_boolean(node[1]) & self._eval_boolean(node[2])
        if kind == "OR":
            return self._eval_boolean(node[1]) | self._eval_boolean(node[2])
        raise ValueError(f"Unsupported Boolean AST node: {kind}")

    def _ranked_search(self, query, top_k=5):
        processed_query = preprocess_text(query)
        if not processed_query.strip():
            return [], 0

        query_vector = self.vectorizer.transform([processed_query])
        if query_vector.nnz == 0:
            return [], 0

        scores = cosine_similarity(query_vector, self.tfidf_matrix).ravel()
        valid_indices = np.flatnonzero(scores > 0)
        order = np.lexsort((valid_indices, -scores[valid_indices]))
        top_indices = valid_indices[order[:top_k]]

        results = []
        for idx in top_indices:
            doc_id = self.df.iloc[idx]["doc_id"]
            results.append({
                **self._doc_map[doc_id],
                "score": round(float(scores[idx]), 4),
            })
        return results, int(len(valid_indices))

    def search(self, query, mode="auto", top_k=5):
        """Parse, validate, and execute a query. Returns a unified dict for UI/tests."""
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
            return {
                "status": "error",
                "mode": None,
                "query": "" if query is None else str(query),
                "parsed_terms": [],
                "total_results": 0,
                "doc_ids": [],
                "results": [],
                "message": "Invalid top_k: must be a positive integer.",
            }

        parsed = parse_query(query, mode=mode)
        if not parsed["valid"]:
            return {
                "status": "error",
                "mode": parsed["mode"],
                "query": parsed["raw_query"],
                "parsed_terms": [],
                "total_results": 0,
                "doc_ids": [],
                "results": [],
                "message": parsed["error"],
            }

        active_mode = parsed["mode"]

        if active_mode == "phrase":
            # Uses Rama's positional phrase_search directly
            doc_ids = phrase_search(self.positional_index, parsed["phrase_text"])
            results = self._format_exact_results(doc_ids)
            return {
                "status": "ok",
                "mode": active_mode,
                "query": parsed["raw_query"],
                "parsed_terms": parsed["terms"],
                "total_results": len(doc_ids),
                "doc_ids": doc_ids,
                "results": results,
                "message": (
                    f"Found {len(doc_ids)} exact phrase match(es)."
                    if doc_ids
                    else "No reviews contain that exact phrase in order."
                ),
            }

        if active_mode == "proximity":
            doc_ids = search_proximity(
                self.positional_index,
                parsed["term1"],
                parsed["term2"],
                parsed["distance"],
            )
            results = self._format_exact_results(doc_ids)
            return {
                "status": "ok",
                "mode": active_mode,
                "query": parsed["raw_query"],
                "parsed_terms": parsed["terms"],
                "distance": parsed["distance"],
                "total_results": len(doc_ids),
                "doc_ids": doc_ids,
                "results": results,
                "message": (
                    f"Found {len(doc_ids)} proximity match(es) within distance {parsed['distance']}."
                    if doc_ids
                    else f"No reviews contain both terms within distance {parsed['distance']}."
                ),
            }

        if active_mode == "boolean":
            doc_ids = sorted(self._eval_boolean(parsed["ast"]))
            results = self._format_exact_results(doc_ids)
            return {
                "status": "ok",
                "mode": active_mode,
                "query": parsed["raw_query"],
                "parsed_terms": parsed["terms"],
                "total_results": len(doc_ids),
                "doc_ids": doc_ids,
                "results": results,
                "message": (
                    f"Found {len(doc_ids)} Boolean match(es)."
                    if doc_ids
                    else "No reviews matched the Boolean query."
                ),
            }

        # Keyword (TF-IDF ranked search)
        results, total_matching = self._ranked_search(parsed["raw_query"], top_k=top_k)
        doc_ids = [item["doc_id"] for item in results]
        return {
            "status": "ok",
            "mode": active_mode,
            "query": parsed["raw_query"],
            "parsed_terms": parsed["terms"],
            "total_results": total_matching,
            "doc_ids": doc_ids,
            "results": results,
            "message": (
                f"Showing top {len(results)} of {total_matching} ranked match(es)."
                if results
                else "No matching reviews found for the keyword query."
            ),
        }


def main():
    engine = SearchEngine()
    samples = [
        ('"battery life"', "auto"),
        ("battery NEAR/3 life", "auto"),
        ("battery AND life", "auto"),
        ("wireless headphones sound quality", "auto"),
        ("", "auto"),
        ('"battery life', "auto"),
    ]
    for query, mode in samples:
        res = engine.search(query, mode=mode, top_k=3)
        print(f"\nQuery: {query!r} | status={res['status']} | mode={res['mode']}")
        print(f"  message: {res['message']}")
        if res["results"]:
            for r in res["results"][:3]:
                score_txt = f" (score={r['score']})" if r["score"] is not None else ""
                print(f"  - {r['doc_id']}: {r['title']}{score_txt}")


if __name__ == "__main__":
    main()