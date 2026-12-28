
from pathlib import Path
from collections import Counter

import pandas as pd

from fastapi import APIRouter
from pydantic import BaseModel


EVALUATION_DIR = (
    Path(__file__).resolve().parent
    / "src"
    / "evaluation"
)

QUERIES_FILE = (
    EVALUATION_DIR / "reformulated_queries.csv"
)


class ComparisonRequest(BaseModel):
    original_query: str
    reformulated_query: str


def create_reformulation_router(engine):

    router = APIRouter(
        prefix="/api/reformulation",
        tags=["Query Reformulation"]
    )

    # Load the team's predefined query pairs
    @router.get("/queries")
    def get_queries():

        queries = pd.read_csv(
            QUERIES_FILE,
            dtype=str,
            encoding="utf-8-sig"
        ).fillna("")

        return {
            "status": "ok",
            "queries": queries.to_dict(
                orient="records"
            )
        }

    # Compare original and reformulated queries
    @router.post("/compare")
    def compare_queries(request: ComparisonRequest):

        original = request.original_query.strip()

        reformulated = (
            request.reformulated_query.strip()
        )

        if not original or not reformulated:

            return {
                "status": "error",
                "message": "Both queries are required."
            }

        # Run the existing search engine
        original_result = engine.search(
            query=original,
            mode="keyword",
            top_k=5
        )

        reformulated_result = engine.search(
            query=reformulated,
            mode="keyword",
            top_k=5
        )

        for result in [
            original_result,
            reformulated_result
        ]:

            if result["status"] != "ok":

                return {
                    "status": "error",
                    "message": result["message"]
                }

        # Identify added and removed terms
        original_terms = Counter(
            original.lower().split()
        )

        reformulated_terms = Counter(
            reformulated.lower().split()
        )

        added_terms = list(
            (reformulated_terms - original_terms)
            .elements()
        )

        removed_terms = list(
            (original_terms - reformulated_terms)
            .elements()
        )

        # Original document rankings
        original_ranks = {
            item["doc_id"]: rank
            for rank, item in enumerate(
                original_result["results"],
                start=1
            )
        }

        # Reformulated document rankings
        reformulated_ranks = {
            item["doc_id"]: rank
            for rank, item in enumerate(
                reformulated_result["results"],
                start=1
            )
        }

        # Calculate changes in top-five rankings
        for rank, item in enumerate(
            reformulated_result["results"],
            start=1
        ):

            previous_rank = original_ranks.get(
                item["doc_id"]
            )

            item["previous_rank"] = previous_rank

            item["rank"] = rank

            item["rank_change"] = (
                previous_rank - rank
                if previous_rank is not None
                else None
            )

        for rank, item in enumerate(
            original_result["results"],
            start=1
        ):

            item["rank"] = rank

            item["in_reformulated_top5"] = (
                item["doc_id"] in reformulated_ranks
            )

        shared_documents = (
            set(original_ranks)
            & set(reformulated_ranks)
        )

        return {
            "status": "ok",
            "original_query": original,
            "reformulated_query": reformulated,
            "added_terms": added_terms,
            "removed_terms": removed_terms,
            "shared_documents_count": len(
                shared_documents
            ),
            "original": original_result,
            "reformulated": reformulated_result
        }

    return router
