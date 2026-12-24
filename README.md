# Customer Product Review Search

**Dataset:** Amazon Reviews 2023 by McAuley Lab  
**Selected category:** Electronics

**Original dataset:** [Amazon Reviews 2023 - McAuley Lab](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023)

This project downloads a sample of Electronics reviews, validates the raw dataset, preprocesses the review text, and prepares a cleaned CSV for search indexing.

## Project structure

```text
Customer-Product-Review-Search/
├── README.md
├── requirements.txt
├── src/
│   ├── data_collection/
│   │   └── download_reviews.py
│   ├── data_quality/
│   │   └── data_check.py
│   └── preprocessing/
│       └── preprocessing.py
├── data/
│   ├── raw/
│   │   └── amazon_reviews_raw.csv
│   └── processed/
│       └── documents.csv
└── reports/
    ├── data_check_report.txt
    └── preprocessing_report.txt
```

## What each part does

- `src/data_collection/download_reviews.py`: downloads a streaming sample of Amazon Electronics reviews and writes the raw CSV to `data/raw/`.
- `src/data_quality/data_check.py`: checks for missing values, duplicates, invalid ratings, malformed timestamps, and other data-quality issues; writes a summary to `reports/data_check_report.txt`.
- `src/preprocessing/preprocessing.py`: lowercases text, removes stop words, applies stemming, removes empty records, and saves the cleaned dataset to `data/processed/documents.csv`.
- `data/raw/amazon_reviews_raw.csv`: raw review dataset after the initial download.
- `data/processed/documents.csv`: final searchable document dataset with original fields plus `document_text`, `processed_text`, and `token_count`.
- `reports/*.txt`: generated quality and preprocessing summaries for auditing and debugging.

## Setup

Install the required libraries:

```bash
python -m pip install -r requirements.txt
```

## Run the workflow in order

### 1. Download the reviews

```bash
python src/data_collection/download_reviews.py
```

### 2. Check the raw data

```bash
python src/data_quality/data_check.py
```

### 3. Preprocess the reviews

```bash
python src/preprocessing/preprocessing.py
```

## Preprocessing pipeline

1. Lowercase text.
2. Preserve negation words such as "not" and "no".
3. Tokenize text into words and numbers.
4. Remove English stop words except negations.
5. Remove single-letter noise.
6. Apply Porter stemming.
7. Drop empty processed documents.

The final dataset keeps the original review information and adds `document_text` and `processed_text`.

## Important for the team

Use the same `data/processed/documents.csv` file for both Boolean Search and Ranked Search.

- Use `doc_id` to identify each document.
- Use `processed_text` to build the inverted index and TF-IDF.
- Keep `document_text` or `review_text` for displaying original review content.

The preprocessing script checks that at least 100 searchable documents remain.
## Phase 2 — Step 2: Advanced Query Syntax (`src/query_parser.py`)

Adds quoted exact-phrase search, proximity search (`NEAR/k`), and query validation while preserving Phase 1 Boolean and TF-IDF ranked search.

### Supported Query Syntax
| Mode | Syntax Example | Notes |
|---|---|---|
| Quoted Exact Phrase | `"battery life"` | Calls `phrase_search` from `src/positional_index.py` to check adjacency in order using zero-based positions (stopwords retained, no stemming). |
| Proximity Search (Ch. 4) | `battery NEAR/3 life` | Uses positional postings; intersects candidate doc IDs first, then checks `1 <= \|pos(term2) - pos(term1)\| <= k` in either order (`k >= 1`). |
| Boolean Search (Phase 1) | `battery AND life`, `battery OR headphones`, `battery AND NOT headphones`, `NOT battery` | Preserves Phase 1 set operations over `processed_text` (`NOT > AND > OR`). Uppercase operators trigger Boolean in `auto` mode; case-insensitive in explicit `boolean` mode. |
| Keyword Ranked Search | `wireless headphones sound quality` | Preserves Phase 1 TF-IDF + cosine similarity ranking over `processed_text` and returns top-`k` results. |

### Recorded Test Results (`reports/query_syntax_report.txt`)
- Exact phrase success: `"battery life"` → `383` matches (includes `R00136`, excludes `R02908`).
- Exact phrase reversed order: `"life battery"` → `4` matches (demonstrates order sensitivity).
- Exact phrase fail: `"smell gasoline"` → `0` matches.
- Proximity success: `battery NEAR/3 life` → `389` matches (includes `R00136`, excludes `R02908` where min distance is `38`).
- Proximity fail: `gasoline NEAR/1 headphones` → `0` matches.
- Boolean (Phase 1): `battery AND life` → `432`, `battery OR headphones` → `2100`, `battery AND NOT headphones` → `1398`.
- Keyword ranked (Phase 1): `wireless headphones sound quality` → `4857` matches; top result `R10809` (`0.5845`).
- Empty & invalid syntax (`""`, `"   "`, `"battery life`, `""`, `battery NEAR/0 life`, `battery AND`): all return `status="error"` with descriptive messages and no crash.

### Run Tests & Web UI Integration
```powershell
python test_query_parser.py
```

```python
from src.query_parser import SearchEngine

engine = SearchEngine()  # initialize once at startup
response = engine.search('"battery life"', mode="auto", top_k=5)
# Keys: status, mode, query, parsed_terms, total_results, doc_ids, results, message
```

AI assistance: Google Gemini helped design, implement, test, and document Step 2 (`src/query_parser.py` and `test_query_parser.py`).