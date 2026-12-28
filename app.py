"""FastAPI application for Customer Product Review Search (Phase 2)."""

import re

from fastapi import FastAPI, Query
from fastapi.staticfiles import StaticFiles

from query_reformulation import expand_query
from src.query_parser import SearchEngine, parse_query
from src.preprocessing.preprocessing import preprocess_text, tokenize


app = FastAPI(title="Customer Product Review Search")

engine = SearchEngine()

# Lookup table containing complete reviews (initialized once at startup)
documents = engine.df.set_index("doc_id")


def clean_review_text(text):
    """Clean HTML line breaks and collapse whitespace for safe display."""
    text = re.sub(r"<br\s*/?>", " ", str(text), flags=re.I)
    return re.sub(r"\s+", " ", text).strip()


def _extract_positive_boolean_terms(query):
    """Extract only positive (non-negated) query terms for Boolean highlighting."""
    cleaned = re.sub(r"\bNOT\s+\S+", " ", query, flags=re.I)
    cleaned = re.sub(r"\b(AND|OR)\b", " ", cleaned, flags=re.I)
    return set(preprocess_text(cleaned).split())


def get_query_terms(query, mode):
    """Extract normalized searchable query terms for snippet/highlight matching."""
    if mode == "boolean":
        return _extract_positive_boolean_terms(query)
    if mode == "proximity":
        cleaned = re.sub(r"\bNEAR/\d+\b", " ", query, flags=re.I)
        return set(tokenize(cleaned))
    if mode == "phrase":
        return set(tokenize(query))
    return set(preprocess_text(query).split())


def normalize_word(word, mode):
    """Normalize a single surface word according to the active retrieval mode."""
    if mode in {"phrase", "proximity"}:
        return set(tokenize(word))
    return set(preprocess_text(word).split())


def _find_phrase_span_in_text(text, phrase_tokens):
    """Find the character span of the first exact contiguous phrase match in text."""
    if not phrase_tokens:
        return None
    word_matches = list(re.finditer(r"[a-zA-Z0-9]+(?:'[a-zA-Z]+)?", text))
    flat_tokens = []
    for m in word_matches:
        for tok in tokenize(m.group(0)):
            flat_tokens.append((tok, m.start(), m.end()))

    n = len(phrase_tokens)
    for i in range(len(flat_tokens) - n + 1):
        if all(flat_tokens[i + j][0] == phrase_tokens[j] for j in range(n)):
            return (flat_tokens[i][1], flat_tokens[i + n - 1][2])
    return None


def _find_proximity_span_in_text(text, term1, term2, distance):
    """Find the character span of a valid proximity match (1 <= |p2 - p1| <= k)."""
    word_matches = list(re.finditer(r"[a-zA-Z0-9]+(?:'[a-zA-Z]+)?", text))
    flat_tokens = []
    for m in word_matches:
        for tok in tokenize(m.group(0)):
            flat_tokens.append((tok, m.start(), m.end()))

    pos1 = [i for i, item in enumerate(flat_tokens) if item[0] == term1]
    pos2 = [i for i, item in enumerate(flat_tokens) if item[0] == term2]
    best = None
    best_dist = None
    for p1 in pos1:
        for p2 in pos2:
            d = abs(p2 - p1)
            if 1 <= d <= distance and (best_dist is None or d < best_dist):
                best_dist = d
                lo, hi = min(p1, p2), max(p1, p2)
                best = (flat_tokens[lo][1], flat_tokens[hi][2])
    return best


def _snippet_around_span(text, span, max_words=45):
    """Build a word-boundary snippet centered around a character span."""
    words = list(re.finditer(r"\S+", text))
    if len(words) <= max_words:
        return text

    start_char, end_char = span
    start_idx = 0
    for i, m in enumerate(words):
        if m.end() >= start_char:
            start_idx = i
            break

    win_start = max(0, start_idx - max_words // 3)
    win_end = min(len(words), win_start + max_words)
    if win_end - win_start < max_words:
        win_start = max(0, win_end - max_words)

    snippet = " ".join(m.group(0) for m in words[win_start:win_end])
    if win_start > 0:
        snippet = "... " + snippet
    if win_end < len(words):
        snippet += " ..."
    return snippet


def make_query_snippet(text, query, mode, parsed_info=None, max_words=45):
    """Generate a query-dependent snippet tailored to the active retrieval mode."""
    text = clean_review_text(text)
    words = text.split()

    if mode == "phrase" and parsed_info and parsed_info.get("terms"):
        span = _find_phrase_span_in_text(text, parsed_info["terms"])
        if span is not None:
            return _snippet_around_span(text, span, max_words=max_words), True

    if mode == "proximity" and parsed_info and parsed_info.get("term1"):
        span = _find_proximity_span_in_text(
            text,
            parsed_info["term1"],
            parsed_info["term2"],
            parsed_info["distance"],
        )
        if span is not None:
            return _snippet_around_span(text, span, max_words=max_words), True

    if len(words) <= max_words:
        query_terms = get_query_terms(query, mode)
        has_body_match = any(normalize_word(w, mode) & query_terms for w in words)
        return text, has_body_match

    query_terms = get_query_terms(query, mode)
    if not query_terms:
        return " ".join(words[:max_words]) + " ...", False

    matches = [normalize_word(word, mode) & query_terms for word in words]
    best_start = 0
    best_score = (-1, -1)

    for start in range(len(words) - max_words + 1):
        window = matches[start:start + max_words]
        unique_terms = set().union(*window)
        score = (len(unique_terms), sum(len(item) for item in window))
        if score > best_score:
            best_score = score
            best_start = start

    end = best_start + max_words
    snippet = " ".join(words[best_start:end])
    if best_start > 0:
        snippet = "... " + snippet
    if end < len(words):
        snippet += " ..."

    return snippet, best_score[0] > 0


def get_highlight_terms(text, query, mode):
    """Identify matching surface words in text for safe frontend highlighting."""
    query_terms = get_query_terms(query, mode)
    if not query_terms:
        return []
    words = re.findall(r"[a-zA-Z0-9]+", str(text))
    matched_words = set()
    for word in words:
        if normalize_word(word, mode) & query_terms:
            matched_words.add(word.lower())
    return sorted(matched_words)


@app.get("/api/search")
def search(
    q: str = "",
    mode: str = "keyword",
    top_k: int = Query(10, ge=1, le=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(5, ge=1, le=50),
    reformulate: bool = Query(False),
):
    """Unified search endpoint supporting Ranked (with Top-K & optional synonym expansion),
    Boolean, Exact Phrase, and Proximity modes with independent pagination.
    """
    normalized_mode = (mode or "keyword").strip().lower()
    if normalized_mode == "ranked":
        normalized_mode = "keyword"

    parsed_original = parse_query(q, mode=normalized_mode)
    if not parsed_original["valid"]:
        return {
            "status": "error",
            "mode": parsed_original["mode"],
            "query": parsed_original["raw_query"],
            "parsed_terms": [],
            "total_results": 0,
            "selected_results": 0,
            "doc_ids": [],
            "results": [],
            "page": page,
            "page_size": page_size,
            "total_pages": 0,
            "top_k": top_k if normalized_mode == "keyword" else None,
            "reformulation": {
                "requested": reformulate,
                "applied": False,
                "expanded": False,
                "original_query": parsed_original["raw_query"],
                "revised_query": parsed_original["raw_query"],
                "added_terms": [],
                "applied_rules": [],
                "method": "Controlled Synonym Expansion",
                "message": "Query validation failed before reformulation.",
            },
            "message": parsed_original["error"],
        }

    active_mode = parsed_original["mode"]
    executed_query = q
    reformulation_info = {
        "requested": reformulate,
        "applied": False,
        "expanded": False,
        "original_query": parsed_original["raw_query"],
        "revised_query": parsed_original["raw_query"],
        "added_terms": [],
        "applied_rules": [],
        "method": "Controlled Synonym Expansion",
        "message": (
            "Query reformulation is disabled."
            if not reformulate
            else "Query reformulation applies to ranked search only."
        ),
    }

    if reformulate and active_mode == "keyword":
        expansion = expand_query(q)
        executed_query = expansion["revised_query"]
        reformulation_info = {
            "requested": True,
            "applied": True,
            **expansion,
        }

    # Execute retrieval: Top-K cutoff applies strictly to ranked search.
    engine_top_k = top_k if active_mode == "keyword" else 1
    result = engine.search(
        query=executed_query,
        mode=active_mode,
        top_k=engine_top_k,
    )

    if result["status"] != "ok":
        result["reformulation"] = reformulation_info
        return result

    total_matching = result["total_results"]
    all_selected = result["results"]
    selected_count = len(all_selected)
    total_pages = (
        (selected_count + page_size - 1) // page_size
        if selected_count > 0
        else 0
    )

    if selected_count > 0 and page > total_pages:
        return {
            "status": "error",
            "mode": active_mode,
            "query": parsed_original["raw_query"],
            "executed_query": executed_query,
            "parsed_terms": result.get("parsed_terms", []),
            "total_results": total_matching,
            "selected_results": selected_count,
            "doc_ids": [],
            "results": [],
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "top_k": top_k if active_mode == "keyword" else None,
            "reformulation": reformulation_info,
            "message": f"Requested page {page} exceeds available pages ({total_pages}).",
        }

    start = (page - 1) * page_size
    end = start + page_size
    page_items = all_selected[start:end]

    # Generate snippets and highlights ONLY for displayed page items.
    for item in page_items:
        doc_id = item["doc_id"]
        row = documents.loc[doc_id]
        full_review = clean_review_text(row["review_text"])
        title = clean_review_text(item["title"])

        snippet, matched_in_body = make_query_snippet(
            full_review,
            executed_query,
            active_mode,
            parsed_info=parsed_original,
        )

        # Accurately identify whether match occurred in title when body lacks exact match.
        match_location = "body"
        if not matched_in_body:
            if active_mode == "phrase":
                if _find_phrase_span_in_text(title, parsed_original.get("terms", [])):
                    match_location = "title"
                else:
                    match_location = "title_body_boundary"
            elif active_mode == "proximity":
                if _find_proximity_span_in_text(
                    title,
                    parsed_original.get("term1", ""),
                    parsed_original.get("term2", ""),
                    parsed_original.get("distance", 1),
                ):
                    match_location = "title"
                else:
                    match_location = "title_body_boundary"
            else:
                match_location = "title"

        item["title"] = title
        item["full_review"] = full_review
        item["snippet"] = snippet
        item["match_location"] = match_location

        if active_mode == "phrase":
            item["highlight_phrases"] = [parsed_original["phrase_text"]]
            item["highlight_terms"] = []
        else:
            item["highlight_phrases"] = []
            item["highlight_terms"] = get_highlight_terms(
                title + " " + full_review,
                executed_query,
                active_mode,
            )

    result["query"] = parsed_original["raw_query"]
    result["executed_query"] = executed_query
    result["results"] = page_items
    result["doc_ids"] = [item["doc_id"] for item in page_items]
    result["total_results"] = total_matching
    result["selected_results"] = selected_count
    result["top_k"] = top_k if active_mode == "keyword" else None
    result["page"] = page if selected_count > 0 else 1
    result["page_size"] = page_size
    result["total_pages"] = total_pages
    result["reformulation"] = reformulation_info

    return result


# Include modular API routers
from reformulation_api import create_reformulation_router
app.include_router(create_reformulation_router(engine))

from text_index_api import create_text_index_router
app.include_router(create_text_index_router(engine))

from compression_api import create_compression_router
app.include_router(create_compression_router(engine))

from evaluation_api import create_evaluation_router
app.include_router(create_evaluation_router())

# Serve static frontend files
app.mount("/", StaticFiles(directory="web", html=True), name="web")
