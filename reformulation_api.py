"""Query Reformulation API router (Phase 2, Step 3).

Exposes automatic Controlled Synonym Expansion (shared with Search and Evaluation)
as well as manual and preset side-by-side ranking comparisons.
"""

from collections import Counter
from pathlib import Path
import re

import pandas as pd
from fastapi import APIRouter
from pydantic import BaseModel

from query_reformulation import expand_query, list_synonym_rules


EVALUATION_DIR = Path(__file__).resolve().parent / "src" / "evaluation"
QUERIES_FILE = EVALUATION_DIR / "queries.csv"
HISTORICAL_QUERIES_FILE = EVALUATION_DIR / "reformulated_queries.csv"


class ComparisonRequest(BaseModel):
    original_query: str
    reformulated_query: str


def _clean_snippet(text: str) -> str:
    cleaned = re.sub(r"<br\s*/?>", " ", str(text or ""), flags=re.I)
    return re.sub(r"\s+", " ", cleaned).strip()


def create_reformulation_router(engine):
    router = APIRouter(
        prefix="/api/reformulation",
        tags=["Query Reformulation"],
    )

    @router.get("/rules")
    def get_rules():
        """Return the documented Controlled Synonym Expansion dictionary."""
        return {"status": "ok", **list_synonym_rules()}

    @router.get("/expand")
    def auto_expand(q: str = ""):
        """Automatically expand a user query using Controlled Synonym Expansion."""
        expansion = expand_query(q)
        if not expansion["original_query"]:
            return {
                "status": "error",
                "message": "Please enter a query to expand.",
                **expansion,
            }
        return {"status": "ok", **expansion}

    @router.get("/queries")
    def get_queries():
        """Load the five evaluation queries with automatic Controlled Synonym Expansion
        and preserve the historical manual query pairs as clearly labeled metadata.
        """
        base_queries = pd.read_csv(
            QUERIES_FILE,
            dtype=str,
            encoding="utf-8-sig",
        ).fillna("")

        historical_map = {}
        if HISTORICAL_QUERIES_FILE.exists():
            hist_df = pd.read_csv(
                HISTORICAL_QUERIES_FILE,
                dtype=str,
                encoding="utf-8-sig",
            ).fillna("")
            historical_map = {
                row["query_id"]: row["reformulated_query"]
                for _, row in hist_df.iterrows()
            }

        records = []
        for _, row in base_queries.iterrows():
            qid = row["query_id"]
            original = row["original_query"]
            expansion = expand_query(original)
            records.append({
                "query_id": qid,
                "original_query": original,
                "reformulated_query": expansion["revised_query"],
                "auto_expansion": expansion,
                "historical_reformulated_query": historical_map.get(qid, ""),
                "information_need": row["information_need"],
            })

        return {"status": "ok", "queries": records}

    @router.post("/compare")
    def compare_queries(request: ComparisonRequest):
        """Compare Top-5 ranked retrieval results for original vs. reformulated queries."""
        original = request.original_query.strip()
        reformulated = request.reformulated_query.strip()

        if not original or not reformulated:
            return {
                "status": "error",
                "message": "Both original and reformulated queries are required.",
            }

        original_result = engine.search(query=original, mode="keyword", top_k=5)
        reformulated_result = engine.search(query=reformulated, mode="keyword", top_k=5)

        for result in (original_result, reformulated_result):
            if result["status"] != "ok":
                return {"status": "error", "message": result["message"]}

        # Clean snippets for safe display
        for res in (original_result, reformulated_result):
            for item in res["results"]:
                item["snippet"] = _clean_snippet(item.get("snippet", ""))

        # Identify added and removed terms
        original_terms = Counter(original.lower().split())
        reformulated_terms = Counter(reformulated.lower().split())
        added_terms = list((reformulated_terms - original_terms).elements())
        removed_terms = list((original_terms - reformulated_terms).elements())

        # Check whether the submitted reformulated query matches automatic expansion
        auto_expansion = expand_query(original)
        matches_auto = (
            reformulated.lower() == auto_expansion["revised_query"].lower()
        )

        # Compute rank changes and retention
        original_ranks = {
            item["doc_id"]: rank
            for rank, item in enumerate(original_result["results"], start=1)
        }
        reformulated_ranks = {
            item["doc_id"]: rank
            for rank, item in enumerate(reformulated_result["results"], start=1)
        }

        for rank, item in enumerate(reformulated_result["results"], start=1):
            previous_rank = original_ranks.get(item["doc_id"])
            item["previous_rank"] = previous_rank
            item["rank"] = rank
            item["rank_change"] = (
                previous_rank - rank if previous_rank is not None else None
            )

        for rank, item in enumerate(original_result["results"], start=1):
            item["rank"] = rank
            item["in_reformulated_top5"] = item["doc_id"] in reformulated_ranks

        shared_documents = set(original_ranks) & set(reformulated_ranks)

        return {
            "status": "ok",
            "original_query": original,
            "reformulated_query": reformulated,
            "added_terms": added_terms,
            "removed_terms": removed_terms,
            "matches_auto_expansion": matches_auto,
            "auto_expansion": auto_expansion,
            "shared_documents_count": len(shared_documents),
            "original": original_result,
            "reformulated": reformulated_result,
        }

    return router
