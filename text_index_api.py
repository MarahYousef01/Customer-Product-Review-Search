
from fastapi import APIRouter

from src.positional_index import (
    tokens,
    phrase_search,
    load_index
)


def create_text_index_router(engine):

    router = APIRouter(
        prefix="/api/text-index",
        tags=["Text and Positional Index"]
    )

    documents = engine.df.set_index("doc_id")

    # Inspect an existing document
    @router.get("/document/{doc_id}")
    def inspect_document(doc_id: str):

        doc_id = doc_id.strip().upper()

        if doc_id not in documents.index:

            return {
                "status": "error",
                "message": "Document ID not found."
            }

        row = documents.loc[doc_id]

        original_text = str(
            row["document_text"]
        )

        processed_text = str(
            row["processed_text"]
        )

        # Use the original positional tokenizer
        token_list = [
            {
                "term": word,
                "position": position
            }
            for position, word in tokens(
                original_text
            )
        ]

        # Extract unique terms
        unique_terms = sorted({
            item["term"]
            for item in token_list
        })

        # Read actual postings from the index
        postings = []

        for term in unique_terms:

            positions = (
                engine.positional_index
                .get(term, {})
                .get(doc_id, [])
            )

            postings.append({
                "term": term,
                "doc_id": doc_id,
                "positions": positions
            })

        return {
            "status": "ok",
            "doc_id": doc_id,
            "title": str(row["title"]),
            "original_text": original_text,
            "processed_text": processed_text,
            "original_token_count": len(token_list),
            "processed_token_count": len(
                processed_text.split()
            ),
            "unique_term_count": len(unique_terms),
            "tokens": token_list,
            "postings": postings
        }

    # Verify phrase search before and after reload
    @router.get("/verify-phrase")
    def verify_phrase(q: str):

        phrase = q.strip()

        if not list(tokens(phrase)):

            return {
                "status": "error",
                "message": "Enter a valid phrase."
            }

        # Search the existing in-memory index
        before = phrase_search(
            engine.positional_index,
            phrase
        )

        # Reload the index using the original function
        reloaded_index = load_index()

        # Search the reloaded index
        after = phrase_search(
            reloaded_index,
            phrase
        )

        # Compare complete result lists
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
                "Phrase search results are identical."
                if verified
                else "Phrase search results differ."
            )
        }

    return router
