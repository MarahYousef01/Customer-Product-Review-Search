"""Text Processing and Positional Index API router (Phase 2, Steps 4 and 5).

Provides:
  - Document inspection (raw text, processed text, positional tokens, document postings)
  - Controlled preprocessing comparison (stopwords retained vs. removed on a real doc + query)
  - Multi-document positional postings explorer with pagination
  - Step-by-step phrase search trace using the production positional index
  - Index persistence & reload verification
"""

from fastapi import APIRouter, Query

from src.positional_index import load_index, phrase_search, tokens
from src.preprocessing.preprocessing import (
    NEGATION_WORDS,
    STOP_WORDS,
    preprocess_text,
    tokenize,
)


def create_text_index_router(engine):
    router = APIRouter(
        prefix="/api/text-index",
        tags=["Text and Positional Index"],
    )

    documents = engine.df.set_index("doc_id")

    @router.get("/document/{doc_id}")
    def inspect_document(doc_id: str):
        """Inspect a real document's raw text, preprocessed text, tokens, and positions."""
        doc_id = doc_id.strip().upper()

        if doc_id not in documents.index:
            return {"status": "error", "message": f"Document ID '{doc_id}' not found."}

        row = documents.loc[doc_id]
        original_text = str(row["document_text"])
        processed_text = str(row["processed_text"])

        token_list = [
            {"term": word, "position": position}
            for position, word in tokens(original_text)
        ]
        unique_terms = sorted({item["term"] for item in token_list})

        postings = [
            {
                "term": term,
                "doc_id": doc_id,
                "positions": engine.positional_index.get(term, {}).get(doc_id, []),
            }
            for term in unique_terms
        ]

        return {
            "status": "ok",
            "doc_id": doc_id,
            "title": str(row["title"]),
            "original_text": original_text,
            "processed_text": processed_text,
            "original_token_count": len(token_list),
            "processed_token_count": len(processed_text.split()),
            "unique_term_count": len(unique_terms),
            "tokens": token_list,
            "postings": postings,
        }

    @router.get("/preprocessing-compare")
    def compare_preprocessing(
        doc_id: str = Query("R05569"),
        q: str = Query("battery of the phone is not bad"),
    ):
        """Controlled preprocessing experiment: retaining vs. removing stopwords
        on a real dataset document and a user-entered query (all other settings fixed).
        """
        clean_doc_id = doc_id.strip().upper()
        clean_query = q.strip()

        if clean_doc_id not in documents.index:
            return {"status": "error", "message": f"Document ID '{clean_doc_id}' not found."}
        if not clean_query:
            return {"status": "error", "message": "Please enter a query for the preprocessing comparison."}

        row = documents.loc[clean_doc_id]
        doc_text = str(row["document_text"])

        # Same pipeline, only remove_stopwords toggled (False vs. True).
        doc_retained = preprocess_text(doc_text, remove_stopwords=False).split()
        doc_removed = preprocess_text(doc_text, remove_stopwords=True).split()
        query_retained = preprocess_text(clean_query, remove_stopwords=False).split()
        query_removed = preprocess_text(clean_query, remove_stopwords=True).split()

        raw_doc_tokens = tokenize(doc_text)
        raw_query_tokens = tokenize(clean_query)

        removed_doc_stopwords = sorted({t for t in raw_doc_tokens if t in STOP_WORDS})
        removed_query_stopwords = sorted({t for t in raw_query_tokens if t in STOP_WORDS})
        single_letter_doc = sorted({t for t in raw_doc_tokens if len(t) == 1 and not t.isdigit()})
        single_letter_query = sorted({t for t in raw_query_tokens if len(t) == 1 and not t.isdigit()})
        preserved_negations_doc = sorted({t for t in raw_doc_tokens if t in NEGATION_WORDS})
        preserved_negations_query = sorted({t for t in raw_query_tokens if t in NEGATION_WORDS})

        matches_retained = sorted(set(doc_retained) & set(query_retained))
        matches_removed = sorted(set(doc_removed) & set(query_removed))

        all_present_retained = bool(query_retained) and set(query_retained).issubset(set(doc_retained))
        all_present_removed = bool(query_removed) and set(query_removed).issubset(set(doc_removed))

        if all_present_removed and not all_present_retained:
            effect = (
                "Removing stopwords eliminated high-frequency function words from the query, "
                "causing all remaining content terms to match this document. Retaining stopwords "
                "kept those function words as required tokens."
            )
        elif matches_retained != matches_removed:
            effect = (
                f"Removing stopwords reduced document tokens from {len(doc_retained)} to {len(doc_removed)} "
                f"and query tokens from {len(query_retained)} to {len(query_removed)}, removing "
                f"stopword-only overlaps while keeping content-bearing and negation terms."
            )
        else:
            effect = (
                f"Removing stopwords reduced document tokens from {len(doc_retained)} to {len(doc_removed)} "
                f"and query tokens from {len(query_retained)} to {len(query_removed)} without changing "
                f"the matched terms for this query."
            )

        return {
            "status": "ok",
            "doc_id": clean_doc_id,
            "title": str(row["title"]),
            "original_document_text": doc_text,
            "original_query": clean_query,
            "retained": {
                "remove_stopwords": False,
                "document_tokens": doc_retained,
                "document_token_count": len(doc_retained),
                "query_tokens": query_retained,
                "query_token_count": len(query_retained),
                "matching_terms": matches_retained,
                "all_query_terms_present": all_present_retained,
            },
            "removed": {
                "remove_stopwords": True,
                "document_tokens": doc_removed,
                "document_token_count": len(doc_removed),
                "query_tokens": query_removed,
                "query_token_count": len(query_removed),
                "matching_terms": matches_removed,
                "all_query_terms_present": all_present_removed,
            },
            "removed_document_stopwords": removed_doc_stopwords,
            "removed_query_stopwords": removed_query_stopwords,
            "single_letter_filtered_document": single_letter_doc,
            "single_letter_filtered_query": single_letter_query,
            "original_positional_token_count": len(raw_doc_tokens),
            "preserved_negations_document": preserved_negations_doc,
            "preserved_negations_query": preserved_negations_query,
            "negation_words": sorted(NEGATION_WORDS),
            "explanation": (
                effect
                + f" Note on token counts: original positional tokenization keeps all {len(raw_doc_tokens)} "
                "alphanumeric tokens (including stopwords and single-letter tokens) at 0-based positions for "
                "exact phrase/proximity search, whereas the ranked/Boolean preprocessing pipeline always filters single-letter "
                "alphabetic noise (while keeping digits), applies Porter stemming, and preserves negations "
                "(no, not, nor, never) in both settings."
            ),
        }

    @router.get("/term/{term}")
    def inspect_term_postings(
        term: str,
        page: int = Query(1, ge=1),
        page_size: int = Query(10, ge=1, le=50),
    ):
        """Inspect multi-document positional postings for a normalized term with pagination."""
        term_tokens = tokenize(term)
        if len(term_tokens) != 1:
            return {
                "status": "error",
                "message": "Enter a single searchable term (word or number) to inspect its postings.",
            }

        normalized = term_tokens[0]
        postings_map = engine.positional_index.get(normalized, {})
        all_doc_ids = sorted(postings_map.keys())
        df = len(all_doc_ids)
        total_occurrences = sum(len(pos) for pos in postings_map.values())
        total_pages = (df + page_size - 1) // page_size if df > 0 else 0

        if df > 0 and page > total_pages:
            return {
                "status": "error",
                "message": f"Requested page {page} exceeds available pages ({total_pages}).",
            }

        start = (page - 1) * page_size
        page_doc_ids = all_doc_ids[start:start + page_size]
        entries = [
            {"doc_id": doc_id, "positions": postings_map[doc_id]}
            for doc_id in page_doc_ids
        ]

        return {
            "status": "ok",
            "raw_term": term,
            "normalized_term": normalized,
            "document_frequency": df,
            "total_occurrences": total_occurrences,
            "page": page if df > 0 else 1,
            "page_size": page_size,
            "total_pages": total_pages,
            "postings": entries,
        }

    @router.get("/phrase-trace")
    def trace_phrase(
        q: str = Query("battery life"),
        sample_limit: int = Query(8, ge=1, le=20),
    ):
        """Step-by-step phrase search trace using the production positional index."""
        raw_phrase = q.strip().strip('"').strip()
        words = [w for _, w in tokens(raw_phrase)]
        if not words:
            return {
                "status": "error",
                "message": "Enter a valid phrase with at least one searchable word or number.",
            }

        postings_per_term = [engine.positional_index.get(w, {}) for w in words]

        term_summaries = []
        for idx, (word, pmap) in enumerate(zip(words, postings_per_term)):
            doc_ids = sorted(pmap.keys())
            term_summaries.append({
                "position_offset": idx,
                "term": word,
                "document_frequency": len(doc_ids),
                "sample_doc_ids": doc_ids[:8],
            })

        candidates = sorted(set(postings_per_term[0]).intersection(*postings_per_term[1:]))

        matched_docs = []
        matching_samples = []
        non_matching_samples = []

        for doc_id in candidates:
            starts = set(postings_per_term[0][doc_id])
            for offset, posting in enumerate(postings_per_term[1:], start=1):
                starts.intersection_update(p - offset for p in posting[doc_id])
            matched_starts = sorted(starts)
            is_match = bool(matched_starts)
            if is_match:
                matched_docs.append(doc_id)

            check_entry = {
                "doc_id": doc_id,
                "term_positions": [
                    {"term": w, "offset": i, "positions": p[doc_id]}
                    for i, (w, p) in enumerate(zip(words, postings_per_term))
                ],
                "matched_starts": matched_starts,
                "matched": is_match,
            }
            if is_match and len(matching_samples) < max(1, sample_limit // 2):
                matching_samples.append(check_entry)
            elif not is_match and len(non_matching_samples) < max(1, sample_limit // 2):
                non_matching_samples.append(check_entry)

        adjacency_checks = (matching_samples + non_matching_samples)[:sample_limit]

        # Cross-check against production phrase_search to guarantee exact equivalence.
        production_matches = phrase_search(engine.positional_index, raw_phrase)

        return {
            "status": "ok",
            "original_phrase": raw_phrase,
            "normalized_tokens": words,
            "term_postings": term_summaries,
            "candidate_count": len(candidates),
            "candidate_sample": candidates[:12],
            "adjacency_checks": adjacency_checks,
            "adjacency_sample_note": (
                f"Showing {len(adjacency_checks)} sample candidate(s) out of {len(candidates)} intersected document(s)."
                if len(candidates) > len(adjacency_checks)
                else f"Showing all {len(candidates)} intersected candidate document(s)."
            ),
            "final_match_count": len(production_matches),
            "final_match_sample": production_matches[:20],
            "matches_production_search": matched_docs == production_matches,
        }

    @router.get("/verify-phrase")
    def verify_phrase(q: str):
        """Verify phrase search returns identical document IDs before and after index reload."""
        phrase = q.strip().strip('"').strip()
        if not list(tokens(phrase)):
            return {"status": "error", "message": "Enter a valid phrase."}

        before = phrase_search(engine.positional_index, phrase)
        reloaded_index = load_index()
        after = phrase_search(reloaded_index, phrase)
        verified = before == after

        return {
            "status": "ok",
            "phrase": phrase,
            "verified": verified,
            "before_count": len(before),
            "after_count": len(after),
            "before_doc_ids": before,
            "after_doc_ids": after,
            "message": (
                "Phrase search results are identical before and after index reload."
                if verified
                else "Phrase search results differ after reload."
            ),
        }

    return router
