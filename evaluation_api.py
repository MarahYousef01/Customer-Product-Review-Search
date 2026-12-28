"""Retrieval Evaluation API router (Phase 2, Steps 1 & 3).

Supports two strictly isolated evaluation views:
  1. experiment="team" (DEFAULT / PRIMARY):
     Uses the team's original saved evaluation files untouched:
       - reformulated_queries.csv
       - comparison_results.csv
       - comparison_metrics.csv
       - step1_judgments_reviewed.csv
  2. experiment="synonym" (SEPARATE AUTOMATIC EXPANSION EXPERIMENT — EXTENDED POOL):
     Uses the Controlled Synonym Expansion extended-pool evaluation files:
       - synonym_queries.csv
       - synonym_extended_results.csv
       - synonym_extended_metrics.csv
       - Merged judgments: step1_judgments_reviewed.csv + synonym_unjudged_review.csv
         (14 AI-assisted judgments pending project-owner confirmation)
"""

from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Query

from synonym_evaluation import load_judgments


EVALUATION_DIR = Path(__file__).resolve().parent / "src" / "evaluation"

EXPERIMENTS = {
    "team": {
        "label": "Manual Query Reformulation",
        "method": "Manual Query Reformulation",
        "queries_file": "reformulated_queries.csv",
        "metrics_file": "comparison_metrics.csv",
        "results_file": "comparison_results.csv",
        "judgments_file": "step1_judgments_reviewed.csv",
        "extended_judgments_file": None,
        "judgments_note": "Evaluated using the reviewed pool-based relevance judgments.",
    },
    "synonym": {
        "label": "Automatic Synonym Expansion",
        "method": "Automatic Controlled Synonym Expansion",
        "queries_file": "synonym_queries.csv",
        "metrics_file": "synonym_extended_metrics.csv",
        "results_file": "synonym_extended_results.csv",
        "judgments_file": "step1_judgments_reviewed.csv",
        "extended_judgments_file": "synonym_unjudged_review.csv",
        "judgments_note": (
            "Evaluated using the extended pool-based relevance judgments "
            "(includes AI-assisted annotations for newly retrieved documents)."
        ),
    },
}


def create_evaluation_router():
    router = APIRouter(
        prefix="/api/evaluation",
        tags=["Retrieval Evaluation"],
    )

    def resolve_experiment(experiment: str):
        key = (experiment or "team").strip().lower()
        if key not in EXPERIMENTS:
            raise ValueError(
                f"Unknown experiment '{experiment}'. Choose 'team' or 'synonym'."
            )
        return key, EXPERIMENTS[key]

    def load_data(experiment: str):
        key, cfg = resolve_experiment(experiment)

        queries = pd.read_csv(
            EVALUATION_DIR / cfg["queries_file"],
            encoding="utf-8-sig",
            dtype=str,
        ).fillna("")

        ext_path = (
            EVALUATION_DIR / cfg["extended_judgments_file"]
            if cfg["extended_judgments_file"]
            else None
        )
        judgments = load_judgments(
            base_path=EVALUATION_DIR / cfg["judgments_file"],
            extended_path=ext_path,
        )

        metrics = pd.read_csv(
            EVALUATION_DIR / cfg["metrics_file"],
            encoding="utf-8-sig",
        )

        results = pd.read_csv(
            EVALUATION_DIR / cfg["results_file"],
            encoding="utf-8-sig",
        )

        return key, cfg, queries, judgments, metrics, results

    def extract_metrics(row):
        return {
            "precision_at_5": float(row["Precision@5"]),
            "recall_at_5_pool": float(row["Recall@5_pool"]),
            "f1_at_5": float(row["F1@5"]),
        }

    def extract_run(query_id, run_type, metrics, results, judgment_map):
        metric_rows = metrics[
            (metrics["query_id"] == query_id)
            & (metrics["run_type"] == run_type)
        ]

        if len(metric_rows) != 1:
            raise ValueError(f"Invalid metrics for {query_id}: {run_type}")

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
                "similarity_score": float(item["similarity_score"]),
                "relevance": relevance,
                "is_judged": relevance is not None,
                "is_relevant": relevance == 1,
            })

        expected_ids = [
            doc_id.strip()
            for doc_id in str(row["top5_doc_ids"]).split("|")
            if doc_id.strip()
        ]
        actual_ids = [item["doc_id"] for item in documents]

        if expected_ids != actual_ids:
            raise ValueError(f"Result IDs differ for {query_id}: {run_type}")

        if len(documents) != int(row["retrieved_count"]):
            raise ValueError(f"Invalid retrieved count for {query_id}")

        relevant_retrieved = sum(item["is_relevant"] for item in documents)
        unjudged_count = sum(not item["is_judged"] for item in documents)
        total_relevant = sum(rel == 1 for rel in judgment_map.values())

        if relevant_retrieved != int(row["relevant_retrieved_count"]):
            raise ValueError(f"Relevance count differs for {query_id}")

        if total_relevant != int(row["total_judged_relevant"]):
            raise ValueError(f"Judged relevant count differs for {query_id}")

        precision = relevant_retrieved / 5
        recall = relevant_retrieved / total_relevant if total_relevant else 0.0
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0.0
        )

        saved_metrics = extract_metrics(row)
        calculated_metrics = {
            "precision_at_5": round(precision, 4),
            "recall_at_5_pool": round(recall, 4),
            "f1_at_5": round(f1, 4),
        }

        for key, value in calculated_metrics.items():
            if abs(saved_metrics[key] - value) > 0.0001:
                raise ValueError(f"Metric mismatch: {query_id}, {run_type}, {key}")

        return {
            "run_type": run_type,
            "query_text": str(row["query_text"]),
            "retrieved_count": len(documents),
            "relevant_retrieved_count": relevant_retrieved,
            "unjudged_count": unjudged_count,
            "total_judged_relevant": total_relevant,
            "metrics": saved_metrics,
            "documents": documents,
        }

    def calculate_changes(original, reformulated):
        return {
            key: round(reformulated[key] - original[key], 4)
            for key in original
        }

    @router.get("/queries")
    def get_queries(experiment: str = Query("team")):
        try:
            key, cfg, queries, _, _, _ = load_data(experiment)
            return {
                "status": "ok",
                "experiment": key,
                "experiment_label": cfg["label"],
                "queries": queries.to_dict(orient="records"),
            }
        except Exception as error:
            return {"status": "error", "message": str(error)}

    @router.get("/summary")
    def get_summary(experiment: str = Query("team")):
        try:
            key, cfg, queries, judgments, metrics, results = load_data(experiment)

            orig_row = metrics[
                (metrics["query_id"] == "MEAN")
                & (metrics["run_type"] == "Original")
            ].iloc[0]
            ref_row = metrics[
                (metrics["query_id"] == "MEAN")
                & (metrics["run_type"] == "Reformulated")
            ].iloc[0]

            original = extract_metrics(orig_row)
            reformulated = extract_metrics(ref_row)

            judged_pairs = set(zip(judgments["query_id"], judgments["doc_id"]))
            unjudged_orig = int(
                sum(
                    (str(r["query_id"]), str(r["doc_id"])) not in judged_pairs
                    for _, r in results[results["run_type"] == "Original"].iterrows()
                )
            )
            unjudged_ref = int(
                sum(
                    (str(r["query_id"]), str(r["doc_id"])) not in judged_pairs
                    for _, r in results[results["run_type"] == "Reformulated"].iterrows()
                )
            )

            return {
                "status": "ok",
                "experiment": key,
                "experiment_label": cfg["label"],
                "method": cfg["method"],
                "query_count": len(queries),
                "top_k": 5,
                "original": original,
                "reformulated": reformulated,
                "changes": calculate_changes(original, reformulated),
                "unjudged_original_total": unjudged_orig,
                "unjudged_reformulated_total": unjudged_ref,
                "recall_type": "Pool-based recall",
                "judgments_source": cfg["judgments_file"],
                "extended_judgments_source": cfg["extended_judgments_file"],
                "judgments_note": cfg["judgments_note"],
                "metrics_source": cfg["metrics_file"],
                "results_source": cfg["results_file"],
            }
        except Exception as error:
            return {"status": "error", "message": str(error)}

    @router.get("/query/{query_id}")
    def evaluate_query(query_id: str, experiment: str = Query("team")):
        try:
            query_id = query_id.strip().upper()
            key, cfg, queries, judgments, metrics, results = load_data(experiment)

            selected = queries[queries["query_id"] == query_id]
            if selected.empty:
                return {"status": "error", "message": "Evaluation query not found."}

            query = selected.iloc[0]
            query_judgments = judgments[judgments["query_id"] == query_id]
            judgment_map = {
                str(row["doc_id"]): int(row["relevance"])
                for _, row in query_judgments.iterrows()
            }
            relevant_ids = sorted(
                doc_id for doc_id, rel in judgment_map.items() if rel == 1
            )

            original = extract_run(query_id, "Original", metrics, results, judgment_map)
            reformulated = extract_run(query_id, "Reformulated", metrics, results, judgment_map)
            changes = calculate_changes(original["metrics"], reformulated["metrics"])

            added_terms = [
                t.strip()
                for t in str(query.get("added_terms", "")).split("|")
                if t.strip()
            ]
            applied_rules = str(query.get("applied_rules", "")).strip()

            return {
                "status": "ok",
                "experiment": key,
                "experiment_label": cfg["label"],
                "method": cfg["method"],
                "query_id": query_id,
                "original_query": str(query["original_query"]),
                "reformulated_query": str(query["reformulated_query"]),
                "added_terms": added_terms,
                "applied_rules": applied_rules,
                "information_need": str(query["information_need"]),
                "relevant_doc_ids": relevant_ids,
                "total_judged_documents": len(judgment_map),
                "total_judged_relevant": len(relevant_ids),
                "original": original,
                "reformulated": reformulated,
                "changes": changes,
                "top_k": 5,
                "recall_type": "Pool-based recall",
                "metrics_source": cfg["metrics_file"],
                "results_source": cfg["results_file"],
                "judgments_note": cfg["judgments_note"],
            }
        except Exception as error:
            return {"status": "error", "message": str(error)}

    return router
