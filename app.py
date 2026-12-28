
import re

from fastapi import FastAPI, Query
from fastapi.staticfiles import StaticFiles

from src.query_parser import SearchEngine
from src.preprocessing.preprocessing import preprocess_text, tokenize


app = FastAPI(title="Customer Product Review Search")

engine = SearchEngine()

# Lookup table containing complete reviews
documents = engine.df.set_index("doc_id")


# Clean review text for display
def clean_review_text(text):
    text = re.sub(
        r"<br\s*/?>",
        " ",
        str(text),
        flags=re.I
    )

    return re.sub(r"\s+", " ", text).strip()


# Extract searchable query terms
def get_query_terms(query, mode):

    clean_query = query

    if mode == "boolean":

        clean_query = re.sub(
            r"\bNOT\s+\S+",
            " ",
            clean_query,
            flags=re.I
        )

        clean_query = re.sub(
            r"\b(AND|OR)\b",
            " ",
            clean_query,
            flags=re.I
        )

    elif mode == "proximity":

        clean_query = re.sub(
            r"\bNEAR/\d+\b",
            " ",
            clean_query,
            flags=re.I
        )

    if mode in {"phrase", "proximity"}:
        return set(tokenize(clean_query))

    return set(preprocess_text(clean_query).split())


# Normalize words according to search mode
def normalize_word(word, mode):

    if mode in {"phrase", "proximity"}:
        return set(tokenize(word))

    return set(preprocess_text(word).split())


# Generate query-biased snippets
def make_query_snippet(text, query, mode, max_words=45):

    text = clean_review_text(text)

    query_terms = get_query_terms(query, mode)

    words = text.split()

    if len(words) <= max_words:
        return text

    if not query_terms:
        return " ".join(words[:max_words]) + " ..."

    matches = []

    for word in words:

        processed = normalize_word(word, mode)

        matches.append(processed & query_terms)

    best_start = 0
    best_score = (-1, -1)

    # Find the excerpt containing the most query terms
    for start in range(len(words) - max_words + 1):

        window = matches[start:start + max_words]

        unique_terms = set().union(*window)

        score = (
            len(unique_terms),
            sum(len(item) for item in window)
        )

        if score > best_score:
            best_score = score
            best_start = start

    end = best_start + max_words

    snippet = " ".join(words[best_start:end])

    if best_start > 0:
        snippet = "... " + snippet

    if end < len(words):
        snippet += " ..."

    return snippet


# Identify matching words for frontend highlighting
def get_highlight_terms(text, query, mode):

    query_terms = get_query_terms(query, mode)

    words = re.findall(
        r"[a-zA-Z0-9]+",
        str(text)
    )

    matched_words = set()

    for word in words:

        processed = normalize_word(word, mode)

        if processed & query_terms:
            matched_words.add(word.lower())

    return sorted(matched_words)


# Search API
@app.get("/api/search")
def search(
    q: str,
    mode: str = "keyword",
    top_k: int = Query(5, ge=1, le=100),
    page: int = Query(1, ge=1)
):

    if mode == "ranked":
        mode = "keyword"

    start = (page - 1) * top_k
    end = page * top_k

    # Execute the original search engine
    result = engine.search(
        query=q,
        mode=mode,
        top_k=end
    )

    # Return query validation errors
    if result["status"] != "ok":
        return result

    total = result["total_results"]

    # Paginate search results
    result["results"] = result["results"][start:end]

    # Prepare search results for the frontend
    for item in result["results"]:

        doc_id = item["doc_id"]

        row = documents.loc[doc_id]

        full_review = clean_review_text(
            row["review_text"]
        )

        title = str(item["title"])

        # Complete review
        item["full_review"] = full_review

        # Query-biased snippet
        item["snippet"] = make_query_snippet(
            full_review,
            q,
            result["mode"]
        )

        # Highlight matching words
        item["highlight_terms"] = get_highlight_terms(
            title + " " + full_review,
            q,
            result["mode"]
        )

    # Update document IDs for the current page
    result["doc_ids"] = [
        item["doc_id"]
        for item in result["results"]
    ]

    # Pagination information
    result["page"] = page

    result["page_size"] = top_k

    result["total_pages"] = (
        total + top_k - 1
    ) // top_k

    return result


# Serve frontend files
from reformulation_api import create_reformulation_router

app.include_router(
    create_reformulation_router(engine)
)

from text_index_api import create_text_index_router

app.include_router(
    create_text_index_router(engine)
)

from compression_api import create_compression_router

app.include_router(
    create_compression_router(engine)
)

from evaluation_api import create_evaluation_router

app.include_router(
    create_evaluation_router()
)

app.mount(
    "/",
    StaticFiles(directory="web", html=True),
    name="web"
)




