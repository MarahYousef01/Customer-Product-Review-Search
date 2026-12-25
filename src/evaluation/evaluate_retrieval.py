
from pathlib import Path
import sys
import pandas as pd


# ============================================================
# 1. PROJECT PATHS AND IMPORTS
# ============================================================

SRC_DIR = Path(__file__).resolve().parent.parent

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ranked_search import ranked_search

EVALUATION_DIR = Path(__file__).resolve().parent

QUERIES_FILE = EVALUATION_DIR / "queries.csv"
JUDGMENTS_FILE = EVALUATION_DIR / "judgments.csv"
RESULTS_FILE = EVALUATION_DIR / "baseline_results.csv"
METRICS_FILE = EVALUATION_DIR / "baseline_metrics.csv"


# ============================================================
# 2. LOAD INPUT FILES
# ============================================================

queries = pd.read_csv(QUERIES_FILE)
judgments = pd.read_csv(JUDGMENTS_FILE)

required_query_columns = {
    "query_id", "original_query", "information_need"
}

required_judgment_columns = {
    "query_id", "doc_id", "relevance"
}

if not required_query_columns.issubset(queries.columns):
    raise ValueError("Invalid queries.csv columns.")

if not required_judgment_columns.issubset(judgments.columns):
    raise ValueError("Invalid judgments.csv columns.")

if not set(judgments["relevance"].dropna().unique()).issubset({0, 1}):
    raise ValueError("Relevance must contain only 0 or 1.")

if judgments.duplicated(["query_id", "doc_id"]).any():
    raise ValueError("Duplicate query/document judgments found.")

print("\nRETRIEVAL EFFECTIVENESS EVALUATION")
print("=" * 60)


# ============================================================
# 3. BASELINE RETRIEVAL
# ============================================================

all_results = []

for _, row in queries.iterrows():

    query_id = row["query_id"]
    query = row["original_query"]

    print(f"\nQuery: {query_id} - {query}")

    results = ranked_search(query, top_k=5)

    if results.empty:
        print("No results found.")
        continue

    print(results.to_string(index=False))

    for _, result in results.iterrows():

        all_results.append({
            "query_id": query_id,
            "query": query,
            "Rank": int(result["Rank"]),
            "doc_id": result["doc_id"],
            "title": result["title"],
            "Similarity Score": result["Similarity Score"]
        })


# ============================================================
# 4. SAVE BASELINE RESULTS
# ============================================================

if not all_results:
    raise RuntimeError("No baseline results were retrieved.")

results_df = pd.DataFrame(all_results)

results_df.to_csv(
    RESULTS_FILE,
    index=False,
    encoding="utf-8"
)

print("\nBaseline results saved:", RESULTS_FILE)


# ============================================================
# 5. CALCULATE PRECISION@5, RECALL@5 AND F1@5
# ============================================================

metrics = []

for _, query_row in queries.iterrows():

    query_id = query_row["query_id"]
    query = query_row["original_query"]

    # Retrieved documents
    retrieved = results_df[
        results_df["query_id"] == query_id
    ]

    retrieved_ids = set(retrieved["doc_id"])

    # Judged documents for this query
    query_judgments = judgments[
        judgments["query_id"] == query_id
    ]

    relevant_ids = set(
        query_judgments.loc[
            query_judgments["relevance"] == 1,
            "doc_id"
        ]
    )

    if query_judgments.empty:
        raise ValueError(
            f"No relevance judgments found for {query_id}"
        )

    # Relevant documents among retrieved results
    relevant_retrieved = retrieved_ids.intersection(
        relevant_ids
    )

    true_positives = len(relevant_retrieved)

    # Precision@5 always uses 5 as denominator
    precision = true_positives / 5

    # Recall uses the total judged relevant documents
    recall = (
        true_positives / len(relevant_ids)
        if relevant_ids else 0
    )

    # F1 score
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall > 0 else 0
    )

    metrics.append({
        "query_id": query_id,
        "query": query,
        "Relevant Retrieved": true_positives,
        "Total Judged Relevant": len(relevant_ids),
        "Precision@5": round(precision, 4),
        "Recall@5": round(recall, 4),
        "F1@5": round(f1, 4)
    })


# ============================================================
# 6. CALCULATE MEAN METRICS
# ============================================================

metrics_df = pd.DataFrame(metrics)

mean_row = {
    "query_id": "MEAN",
    "query": "All Queries",
    "Relevant Retrieved": "",
    "Total Judged Relevant": "",
    "Precision@5": round(metrics_df["Precision@5"].mean(), 4),
    "Recall@5": round(metrics_df["Recall@5"].mean(), 4),
    "F1@5": round(metrics_df["F1@5"].mean(), 4)
}

metrics_df = pd.concat(
    [metrics_df, pd.DataFrame([mean_row])],
    ignore_index=True
)


# ============================================================
# 7. DISPLAY AND SAVE EVALUATION
# ============================================================

print("\n" + "=" * 75)
print("BASELINE EVALUATION METRICS")
print("=" * 75)

print(metrics_df.to_string(index=False))

metrics_df.to_csv(
    METRICS_FILE,
    index=False,
    encoding="utf-8"
)

print("\nEvaluation completed successfully!")
print("Metrics saved to:", METRICS_FILE)

print("\nNOTE:")
print("Recall is pool-based and depends on the judged documents.")
