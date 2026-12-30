"""Evaluate Controlled Synonym Expansion against Original Queries (Phase 2, Steps 1 & 3).

Uses the exact same:
  - Corpus: data/processed/documents.csv
  - Ranker: TF-IDF + Cosine Similarity (SearchEngine in src/query_parser.py)
  - Queries: src/evaluation/queries.csv (5 information needs)
  - Human relevance judgments: src/evaluation/step1_judgments_reviewed.csv
  - Cutoff: Top-K = 5 (Precision@5 denominator is strictly 5)

Preserves all original team evaluation files untouched and writes separate outputs:
  - src/evaluation/synonym_queries.csv
  - src/evaluation/synonym_comparison_results.csv
  - src/evaluation/synonym_comparison_metrics.csv
  - src/evaluation/synonym_unjudged_review.csv (human review template with empty relevance field)

Optional extended-pool recomputation after human review (writes separate extended files):
    python synonym_evaluation.py --extended-judgments src/evaluation/synonym_unjudged_review.csv

Standard run from the project root:
    python synonym_evaluation.py
"""

import argparse
from pathlib import Path
import re
import pandas as pd

from query_reformulation import expand_query
from src.query_parser import SearchEngine


PROJECT_ROOT = Path(__file__).resolve().parent
EVALUATION_DIR = PROJECT_ROOT / "src" / "evaluation"

QUERIES_FILE = EVALUATION_DIR / "queries.csv"
JUDGMENTS_FILE = EVALUATION_DIR / "step1_judgments_reviewed.csv"

SYNONYM_QUERIES_FILE = EVALUATION_DIR / "synonym_queries.csv"
SYNONYM_RESULTS_FILE = EVALUATION_DIR / "synonym_comparison_results.csv"
SYNONYM_METRICS_FILE = EVALUATION_DIR / "synonym_comparison_metrics.csv"
UNJUDGED_REVIEW_FILE = EVALUATION_DIR / "synonym_unjudged_review.csv"

EXTENDED_RESULTS_FILE = EVALUATION_DIR / "synonym_extended_results.csv"
EXTENDED_METRICS_FILE = EVALUATION_DIR / "synonym_extended_metrics.csv"

TOP_K = 5


def _clean_review_text(text: str) -> str:
    cleaned = re.sub(r"<br\s*/?>", " ", str(text or ""), flags=re.I)
    return re.sub(r"\s+", " ", cleaned).strip()


def load_judgments(base_path=JUDGMENTS_FILE, extended_path=None):
    """Load base reviewed judgments and optionally merge human-completed extended judgments."""
    base = pd.read_csv(
        base_path,
        dtype={"query_id": str, "doc_id": str},
        encoding="utf-8-sig",
    )
    base["query_id"] = base["query_id"].str.strip()
    base["doc_id"] = base["doc_id"].str.strip()
    base["relevance"] = base["relevance"].astype(int)

    if extended_path is None:
        return base

    ext_path = Path(extended_path)
    if not ext_path.exists():
        raise FileNotFoundError(f"Extended judgments file not found: {ext_path}")

    ext = pd.read_csv(ext_path, dtype=str, encoding="utf-8-sig").fillna("")
    if not {"query_id", "doc_id", "relevance"}.issubset(ext.columns):
        raise ValueError("Extended judgments CSV must contain query_id, doc_id, and relevance columns.")

    ext["query_id"] = ext["query_id"].str.strip()
    ext["doc_id"] = ext["doc_id"].str.strip()
    ext["relevance"] = ext["relevance"].str.strip()

    # Keep only rows that a human reviewer actually labeled with 0 or 1.
    labeled = ext[ext["relevance"].isin({"0", "1"})].copy()
    if labeled.empty:
        return base

    labeled["relevance"] = labeled["relevance"].astype(int)
    merged = pd.concat(
        [base[["query_id", "doc_id", "relevance"]], labeled[["query_id", "doc_id", "relevance"]]],
        ignore_index=True,
    )
    # Preserve original team judgments first; only add newly judged pairs.
    merged = merged.drop_duplicates(subset=["query_id", "doc_id"], keep="first")
    return merged


def run_synonym_evaluation(engine=None, save_files=True, extended_judgments_path=None):
    """Execute evaluation of Original vs. Controlled Synonym Expansion runs."""
    if engine is None:
        engine = SearchEngine()

    queries = pd.read_csv(QUERIES_FILE, dtype={"query_id": str}, encoding="utf-8-sig").fillna("")
    judgments = load_judgments(JUDGMENTS_FILE, extended_path=extended_judgments_path)
    docs_lookup = engine.df.set_index("doc_id")

    synonym_query_rows = []
    result_rows = []
    metric_rows = []
    unjudged_review_rows = []
    seen_unjudged = set()

    for _, q in queries.iterrows():
        qid = str(q["query_id"]).strip()
        original = str(q["original_query"]).strip()
        info_need = str(q["information_need"]).strip()

        expansion = expand_query(original)
        revised = expansion["revised_query"]
        added_terms = " | ".join(expansion["added_terms"])
        applied_rules = " ; ".join(
            f"{r['trigger']} -> {', '.join(r['added_terms'])}"
            for r in expansion["applied_rules"]
        )

        synonym_query_rows.append({
            "query_id": qid,
            "original_query": original,
            "reformulated_query": revised,
            "added_terms": added_terms,
            "applied_rules": applied_rules,
            "information_need": info_need,
        })

        qj = judgments[judgments["query_id"] == qid]
        judgment_map = {
            str(r["doc_id"]): int(r["relevance"])
            for _, r in qj.iterrows()
        }
        relevant_ids = {doc_id for doc_id, rel in judgment_map.items() if rel == 1}
        if not relevant_ids:
            raise ValueError(f"{qid} must have at least one judged relevant document.")

        for run_type, query_text in [("Original", original), ("Reformulated", revised)]:
            search_res = engine.search(query=query_text, mode="keyword", top_k=TOP_K)
            if search_res["status"] != "ok":
                raise ValueError(f"Search failed for {qid} ({run_type}): {search_res['message']}")

            docs = search_res["results"]
            retrieved_ids = [d["doc_id"] for d in docs]
            relevant_retrieved_ids = [d for d in retrieved_ids if d in relevant_ids]
            unjudged_ids = [d for d in retrieved_ids if d not in judgment_map]

            tp = len(relevant_retrieved_ids)
            precision = tp / TOP_K
            recall = tp / len(relevant_ids) if relevant_ids else 0.0
            f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

            for rank, doc in enumerate(docs, start=1):
                doc_id = doc["doc_id"]
                rel = judgment_map.get(doc_id)
                if rel is None:
                    rel_status = "Unjudged"
                    if (qid, doc_id) not in seen_unjudged:
                        seen_unjudged.add((qid, doc_id))
                        row_doc = docs_lookup.loc[doc_id]
                        unjudged_review_rows.append({
                            "query_id": qid,
                            "information_need": info_need,
                            "doc_id": doc_id,
                            "title": _clean_review_text(row_doc["title"]),
                            "full_review": _clean_review_text(row_doc["review_text"]),
                            "relevance": "",
                        })
                elif rel == 1:
                    rel_status = "Relevant"
                else:
                    rel_status = "Non-relevant"

                result_rows.append({
                    "query_id": qid,
                    "run_type": run_type,
                    "query_text": query_text,
                    "rank": rank,
                    "doc_id": doc_id,
                    "title": doc["title"],
                    "similarity_score": float(doc["score"]),
                    "is_judged": int(rel is not None),
                    "is_judged_relevant": int(rel == 1),
                    "relevance_status": rel_status,
                })

            metric_rows.append({
                "query_id": qid,
                "run_type": run_type,
                "query_text": query_text,
                "retrieved_count": len(retrieved_ids),
                "top5_doc_ids": " | ".join(retrieved_ids),
                "relevant_retrieved_count": tp,
                "unjudged_count": len(unjudged_ids),
                "total_judged_relevant": len(relevant_ids),
                "relevant_retrieved_doc_ids": " | ".join(relevant_retrieved_ids),
                "unjudged_doc_ids": " | ".join(unjudged_ids),
                "Precision@5": round(precision, 4),
                "Recall@5_pool": round(recall, 4),
                "F1@5": round(f1, 4),
            })

    syn_queries_df = pd.DataFrame(synonym_query_rows)
    results_df = pd.DataFrame(result_rows)
    metrics_df = pd.DataFrame(metric_rows)
    unjudged_df = pd.DataFrame(
        unjudged_review_rows,
        columns=["query_id", "information_need", "doc_id", "title", "full_review", "relevance"],
    )

    mean_rows = []
    for run_type in ["Original", "Reformulated"]:
        subset = metrics_df[metrics_df["run_type"] == run_type]
        mean_rows.append({
            "query_id": "MEAN",
            "run_type": run_type,
            "query_text": "Mean across five queries",
            "retrieved_count": "",
            "top5_doc_ids": "",
            "relevant_retrieved_count": "",
            "unjudged_count": int(subset["unjudged_count"].sum()),
            "total_judged_relevant": "",
            "relevant_retrieved_doc_ids": "",
            "unjudged_doc_ids": "",
            "Precision@5": round(float(subset["Precision@5"].mean()), 4),
            "Recall@5_pool": round(float(subset["Recall@5_pool"].mean()), 4),
            "F1@5": round(float(subset["F1@5"].mean()), 4),
        })

    metrics_out = pd.concat([metrics_df, pd.DataFrame(mean_rows)], ignore_index=True)

    if save_files:
        if extended_judgments_path is None:
            syn_queries_df.to_csv(SYNONYM_QUERIES_FILE, index=False, encoding="utf-8-sig")
            results_df.to_csv(SYNONYM_RESULTS_FILE, index=False, encoding="utf-8-sig")
            metrics_out.to_csv(SYNONYM_METRICS_FILE, index=False, encoding="utf-8-sig")
            unjudged_df.to_csv(UNJUDGED_REVIEW_FILE, index=False, encoding="utf-8-sig")
        else:
            results_df.to_csv(EXTENDED_RESULTS_FILE, index=False, encoding="utf-8-sig")
            metrics_out.to_csv(EXTENDED_METRICS_FILE, index=False, encoding="utf-8-sig")

    return syn_queries_df, results_df, metrics_out, unjudged_df


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate Controlled Synonym Expansion against original queries."
    )
    parser.add_argument(
        "--extended-judgments",
        default=None,
        help="Optional path to human-completed synonym_unjudged_review.csv for extended-pool recomputation.",
    )
    args = parser.parse_args()

    syn_q, _, metrics_out, unjudged_df = run_synonym_evaluation(
        save_files=True,
        extended_judgments_path=args.extended_judgments,
    )

    mode_label = (
        "EXTENDED JUDGMENT POOL" if args.extended_judgments else "ORIGINAL REVIEWED POOL"
    )
    print(f"\nCONTROLLED SYNONYM EXPANSION EVALUATION ({mode_label}, TOP-K = 5)")
    print("=" * 76)
    for _, row in syn_q.iterrows():
        print(f"\n{row['query_id']}: {row['original_query']}  -->  {row['reformulated_query']}")
        print(f"  Rules: {row['applied_rules']}")
        sub = metrics_out[metrics_out["query_id"] == row["query_id"]]
        for _, m in sub.iterrows():
            print(
                f"  {m['run_type']:12s}: P@5={m['Precision@5']:.4f} | "
                f"R@5(pool)={m['Recall@5_pool']:.4f} | F1@5={m['F1@5']:.4f} | "
                f"unjudged={m['unjudged_count']} | top5={m['top5_doc_ids']}"
            )
    print("\nMEAN METRICS")
    print(
        metrics_out[metrics_out["query_id"] == "MEAN"][
            ["run_type", "Precision@5", "Recall@5_pool", "F1@5", "unjudged_count"]
        ].to_string(index=False)
    )
    if args.extended_judgments is None:
        print(f"\nHuman review CSV generated: {UNJUDGED_REVIEW_FILE} ({len(unjudged_df)} unjudged pairs)")
    else:
        print(f"\nExtended metrics saved:\n  - {EXTENDED_RESULTS_FILE}\n  - {EXTENDED_METRICS_FILE}")


if __name__ == "__main__":
    main()
