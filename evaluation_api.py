
from pathlib import Path

import pandas as pd
from fastapi import APIRouter


EVALUATION_DIR = (
    Path(__file__).resolve().parent
    / "src"
    / "evaluation"
)


def create_evaluation_router():

    router = APIRouter(
        prefix="/api/evaluation",
        tags=["Retrieval Evaluation"]
    )

    def load_data():

        queries = pd.read_csv(
            EVALUATION_DIR / "reformulated_queries.csv",
            encoding="utf-8-sig",
            dtype=str
        ).fillna("")

        judgments = pd.read_csv(
            EVALUATION_DIR / "step1_judgments_reviewed.csv",
            encoding="utf-8-sig",
            dtype={
                "query_id": str,
                "doc_id": str
            }
        )

        metrics = pd.read_csv(
            EVALUATION_DIR / "comparison_metrics.csv",
            encoding="utf-8-sig"
        )

        results = pd.read_csv(
            EVALUATION_DIR / "comparison_results.csv",
            encoding="utf-8-sig"
        )

        return queries, judgments, metrics, results


    def extract_metrics(row):

        return {
            "precision_at_5": float(
                row["Precision@5"]
            ),
            "recall_at_5_pool": float(
                row["Recall@5_pool"]
            ),
            "f1_at_5": float(
                row["F1@5"]
            )
        }


    def extract_run(
        query_id,
        run_type,
        metrics,
        results,
        judgment_map
    ):

        metric_rows = metrics[
            (metrics["query_id"] == query_id)
            & (metrics["run_type"] == run_type)
        ]

        if len(metric_rows) != 1:

            raise ValueError(
                f"Invalid metrics for {query_id}: {run_type}"
            )

        row = metric_rows.iloc[0]

        retrieved = results[
            (results["query_id"] == query_id)
            & (results["run_type"] == run_type)
        ].sort_values("rank")

        documents = []

        for _, item in retrieved.iterrows():

            doc_id = str(item["doc_id"])

            relevance = judgment_map.get(doc_id)

            documents.append({
                "rank": int(item["rank"]),
                "doc_id": doc_id,
                "title": str(item["title"]),
                "similarity_score": float(
                    item["similarity_score"]
                ),
                "relevance": relevance,
                "is_judged": relevance is not None,
                "is_relevant": relevance == 1
            })

        # Validate retrieved document IDs
        expected_ids = [
            doc_id.strip()
            for doc_id in str(
                row["top5_doc_ids"]
            ).split("|")
            if doc_id.strip()
        ]

        actual_ids = [
            item["doc_id"]
            for item in documents
        ]

        if expected_ids != actual_ids:

            raise ValueError(
                f"Result IDs differ for {query_id}: {run_type}"
            )

        if len(documents) != int(
            row["retrieved_count"]
        ):

            raise ValueError(
                f"Invalid retrieved count for {query_id}"
            )

        relevant_retrieved = sum(
            item["is_relevant"]
            for item in documents
        )

        total_relevant = sum(
            relevance == 1
            for relevance in judgment_map.values()
        )

        if relevant_retrieved != int(
            row["relevant_retrieved_count"]
        ):

            raise ValueError(
                f"Relevance count differs for {query_id}"
            )

        if total_relevant != int(
            row["total_judged_relevant"]
        ):

            raise ValueError(
                f"Judged relevant count differs for {query_id}"
            )

        # Verify saved evaluation metrics
        precision = relevant_retrieved / 5

        recall = (
            relevant_retrieved / total_relevant
            if total_relevant else 0.0
        )

        f1 = (
            2 * precision * recall /
            (precision + recall)
            if precision + recall else 0.0
        )

        saved_metrics = extract_metrics(row)

        calculated_metrics = {
            "precision_at_5": round(precision, 4),
            "recall_at_5_pool": round(recall, 4),
            "f1_at_5": round(f1, 4)
        }

        for key, value in calculated_metrics.items():

            if abs(
                saved_metrics[key] - value
            ) > 0.0001:

                raise ValueError(
                    f"Metric mismatch: {query_id}, "
                    f"{run_type}, {key}"
                )

        return {
            "run_type": run_type,
            "query_text": str(row["query_text"]),
            "retrieved_count": len(documents),
            "relevant_retrieved_count": relevant_retrieved,
            "total_judged_relevant": total_relevant,
            "metrics": saved_metrics,
            "documents": documents
        }


    def calculate_changes(original, reformulated):

        return {
            key: round(
                reformulated[key] - original[key],
                4
            )
            for key in original
        }


    @router.get("/queries")
    def get_queries():

        try:

            queries, _, _, _ = load_data()

            return {
                "status": "ok",
                "queries": queries.to_dict(
                    orient="records"
                )
            }

        except Exception as error:

            return {
                "status": "error",
                "message": str(error)
            }


    @router.get("/summary")
    def get_summary():

        try:

            queries, _, metrics, _ = load_data()

            original = extract_metrics(
                metrics[
                    (metrics["query_id"] == "MEAN")
                    & (metrics["run_type"] == "Original")
                ].iloc[0]
            )

            reformulated = extract_metrics(
                metrics[
                    (metrics["query_id"] == "MEAN")
                    & (metrics["run_type"] == "Reformulated")
                ].iloc[0]
            )

            return {
                "status": "ok",
                "query_count": len(queries),
                "top_k": 5,
                "original": original,
                "reformulated": reformulated,
                "changes": calculate_changes(
                    original,
                    reformulated
                ),
                "recall_type": "Pool-based recall",
                "judgments_source":
                    "step1_judgments_reviewed.csv"
            }

        except Exception as error:

            return {
                "status": "error",
                "message": str(error)
            }


    @router.get("/query/{query_id}")
    def evaluate_query(query_id: str):

        try:

            query_id = query_id.strip().upper()

            queries, judgments, metrics, results = (
                load_data()
            )

            selected = queries[
                queries["query_id"] == query_id
            ]

            if selected.empty:

                return {
                    "status": "error",
                    "message": "Evaluation query not found."
                }

            query = selected.iloc[0]

            query_judgments = judgments[
                judgments["query_id"] == query_id
            ]

            judgment_map = {
                str(row["doc_id"]): int(row["relevance"])
                for _, row in query_judgments.iterrows()
            }

            relevant_ids = sorted([
                doc_id
                for doc_id, relevance
                in judgment_map.items()
                if relevance == 1
            ])

            original = extract_run(
                query_id,
                "Original",
                metrics,
                results,
                judgment_map
            )

            reformulated = extract_run(
                query_id,
                "Reformulated",
                metrics,
                results,
                judgment_map
            )

            changes = calculate_changes(
                original["metrics"],
                reformulated["metrics"]
            )

            return {
                "status": "ok",
                "query_id": query_id,
                "original_query": str(
                    query["original_query"]
                ),
                "reformulated_query": str(
                    query["reformulated_query"]
                ),
                "information_need": str(
                    query["information_need"]
                ),
                "relevant_doc_ids": relevant_ids,
                "total_judged_documents": len(
                    judgment_map
                ),
                "total_judged_relevant": len(
                    relevant_ids
                ),
                "original": original,
                "reformulated": reformulated,
                "changes": changes,
                "top_k": 5,
                "recall_type": "Pool-based recall"
            }

        except Exception as error:

            return {
                "status": "error",
                "message": str(error)
            }

    return router
