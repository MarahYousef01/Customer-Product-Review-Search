# Step 1 – Retrieval Effectiveness Evaluation

## Dataset and retrieval setup
- Collection: the existing Customer Product Review Search corpus (`data/processed/documents.csv`).
- Ranker: the project's existing TF-IDF vectorizer and cosine-similarity `ranked_search()` function in `src/ranked_search.py`.
- Cutoff: top 5 results for every run.
- Comparison: each original query is compared with its reformulated version using the same corpus, ranker, cutoff, and relevance-judgment file.

## Information needs and queries
The five information needs and original queries are recorded in `queries.csv`. Their paired reformulations are recorded in `reformulated_queries.csv`.

## Relevance rule and pool-based recall
A document is relevant (1) only when its review text directly addresses the information need for that query. A document is non-relevant (0) when it does not address that need, even if it shares a word with the query. The evaluation pool is the set of document IDs listed for each query in `step1_judgments_reviewed.csv`. The document review notes record the basis for each label. Recall@5 is therefore pool-based: its denominator is the judged-relevant documents in that query's reviewed pool, not an asserted exhaustive count over the entire corpus. The team should confirm these labels as a group before final submission and identify the reviewers in the report.

## Metrics
- Precision@5 = relevant retrieved documents in the top five / 5. The denominator remains 5 even if fewer than five results are returned.
- Recall@5 (pool-based) = relevant retrieved documents in the top five / judged-relevant documents in that query's pool.
- F1@5 = harmonic mean of Precision@5 and Recall@5.
- Mean metrics are arithmetic means across the five queries, reported separately for Original and Reformulated runs.

## Reproducibility
Run from the project root:

```bash
python src/evaluation/reformulated_evaluation.py
```

The script writes `comparison_results.csv` (ranked top-five IDs and relevance flags) and `comparison_metrics.csv` (per-query metrics and means). Existing team files are read but not overwritten.
