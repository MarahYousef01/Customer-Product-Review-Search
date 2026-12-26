"""Compare original and reformulated queries using the project's existing TF-IDF ranker.

Run from the project root:
    python src/evaluation/reformulated_evaluation.py

This script does not modify the team's existing evaluation files. It writes:
    comparison_results.csv
    comparison_metrics.csv
"""
from pathlib import Path
import sys
import pandas as pd

# Resolve paths from this file so the script can be run from the project root.
EVALUATION_DIR = Path(__file__).resolve().parent
SRC_DIR = EVALUATION_DIR.parent
PROJECT_ROOT = SRC_DIR.parent

# ranked_search.py reads data/processed/documents.csv using a relative path.
# Temporarily use the project root as the working directory for that import/use.
import os
os.chdir(PROJECT_ROOT)
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ranked_search import ranked_search

QUERIES_FILE = EVALUATION_DIR / "queries.csv"
REFORMULATED_FILE = EVALUATION_DIR / "reformulated_queries.csv"
JUDGMENTS_FILE = EVALUATION_DIR / "step1_judgments_reviewed.csv"
RESULTS_FILE = EVALUATION_DIR / "comparison_results.csv"
METRICS_FILE = EVALUATION_DIR / "comparison_metrics.csv"

TOP_K = 5


def load_inputs():
    queries = pd.read_csv(QUERIES_FILE, dtype={"query_id": str})
    reformulated = pd.read_csv(REFORMULATED_FILE, dtype={"query_id": str})
    judgments = pd.read_csv(JUDGMENTS_FILE, dtype={"query_id": str, "doc_id": str})

    required_q = {"query_id", "original_query", "information_need"}
    required_r = {"query_id", "original_query", "reformulated_query", "information_need"}
    required_j = {"query_id", "doc_id", "relevance"}
    if not required_q.issubset(queries.columns):
        raise ValueError(f"queries.csv must contain: {sorted(required_q)}")
    if not required_r.issubset(reformulated.columns):
        raise ValueError(f"reformulated_queries.csv must contain: {sorted(required_r)}")
    if not required_j.issubset(judgments.columns):
        raise ValueError(f"judgments.csv must contain: {sorted(required_j)}")
    if set(judgments["relevance"].dropna().unique()) - {0, 1}:
        raise ValueError("reviewed relevance file values must be 0 or 1.")
    if judgments.duplicated(["query_id", "doc_id"]).any():
        raise ValueError("Duplicate query/document judgments found.")
    if set(queries.query_id) != set(reformulated.query_id):
        raise ValueError("Original and reformulated query IDs must match.")
    if not reformulated.reformulated_query.fillna("").str.strip().ne("").all():
        raise ValueError("Every reformulated query must be non-empty.")

    for qid in queries.query_id:
        qj = judgments[judgments.query_id == qid]
        if qj.empty or not (qj.relevance == 1).any():
            raise ValueError(f"{qid} must have at least one judged relevant document.")
    return queries, reformulated, judgments


def retrieve_run(query_id, query_text, run_type, judgments):
    ranked = ranked_search(query_text, top_k=TOP_K)
    qj = judgments[judgments.query_id == query_id]
    relevant_ids = set(qj.loc[qj.relevance == 1, "doc_id"].astype(str))
    retrieved_ids = ranked.doc_id.astype(str).tolist() if not ranked.empty else []
    relevant_retrieved_ids = [doc_id for doc_id in retrieved_ids if doc_id in relevant_ids]
    tp = len(relevant_retrieved_ids)

    # The assignment explicitly requires a denominator of 5, even if <5 docs return.
    precision = tp / TOP_K
    # Pool-based recall: denominator is the relevant documents judged for this query.
    recall = tp / len(relevant_ids) if relevant_ids else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

    result_rows = []
    for _, row in ranked.iterrows():
        doc_id = str(row.doc_id)
        result_rows.append({
            "query_id": query_id,
            "run_type": run_type,
            "query_text": query_text,
            "rank": int(row["Rank"]),
            "doc_id": doc_id,
            "title": row["title"],
            "similarity_score": float(row["Similarity Score"]),
            "is_judged_relevant": int(doc_id in relevant_ids),
        })

    metric_row = {
        "query_id": query_id,
        "run_type": run_type,
        "query_text": query_text,
        "retrieved_count": len(retrieved_ids),
        "top5_doc_ids": " | ".join(retrieved_ids),
        "relevant_retrieved_count": tp,
        "total_judged_relevant": len(relevant_ids),
        "relevant_retrieved_doc_ids": " | ".join(relevant_retrieved_ids),
        "Precision@5": round(precision, 4),
        "Recall@5_pool": round(recall, 4),
        "F1@5": round(f1, 4),
    }
    return result_rows, metric_row


def main():
    queries, reformulated, judgments = load_inputs()
    result_rows, metric_rows = [], []
    reformulated_by_id = reformulated.set_index("query_id")

    print("\nORIGINAL vs REFORMULATED QUERY EVALUATION")
    print("=" * 72)
    for _, q in queries.iterrows():
        qid = q.query_id
        original = str(q.original_query)
        revised = str(reformulated_by_id.loc[qid, "reformulated_query"])
        print(f"\n{qid}: {original}  -->  {revised}")
        for run_type, query_text in [("Original", original), ("Reformulated", revised)]:
            rows, metric = retrieve_run(qid, query_text, run_type, judgments)
            result_rows.extend(rows)
            metric_rows.append(metric)
            print(f"  {run_type}: P@5={metric['Precision@5']:.4f}, "
                  f"R@5(pool)={metric['Recall@5_pool']:.4f}, F1@5={metric['F1@5']:.4f}")
            print(f"  Top IDs: {metric['top5_doc_ids'] or '(no results)'}")

    results_df = pd.DataFrame(result_rows)
    metrics_df = pd.DataFrame(metric_rows)

    # Mean is reported separately for each run type across the five queries.
    mean_rows = []
    for run_type in ["Original", "Reformulated"]:
        subset = metrics_df[metrics_df.run_type == run_type]
        mean_rows.append({
            "query_id": "MEAN",
            "run_type": run_type,
            "query_text": "Mean across five queries",
            "retrieved_count": "",
            "top5_doc_ids": "",
            "relevant_retrieved_count": "",
            "total_judged_relevant": "",
            "relevant_retrieved_doc_ids": "",
            "Precision@5": round(subset["Precision@5"].mean(), 4),
            "Recall@5_pool": round(subset["Recall@5_pool"].mean(), 4),
            "F1@5": round(subset["F1@5"].mean(), 4),
        })
    metrics_out = pd.concat([metrics_df, pd.DataFrame(mean_rows)], ignore_index=True)

    results_df.to_csv(RESULTS_FILE, index=False, encoding="utf-8-sig")
    metrics_out.to_csv(METRICS_FILE, index=False, encoding="utf-8-sig")

    print("\nMEAN METRICS")
    print(metrics_out[metrics_out.query_id == "MEAN"][
        ["run_type", "Precision@5", "Recall@5_pool", "F1@5"]
    ].to_string(index=False))
    print("\nSaved files:")
    print(f"- {RESULTS_FILE}")
    print(f"- {METRICS_FILE}")
    print("\nRecall note: Recall is pool-based and uses only the judged relevant IDs in step1_judgments_reviewed.csv.")
    print("The same corpus, relevance judgments, TF-IDF/cosine ranker and cutoff (5) were used for both runs.")


if __name__ == "__main__":
    main()
