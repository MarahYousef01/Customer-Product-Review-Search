# Customer Product Review Search

A Python-based Information Retrieval (IR) system and web application built for **Information Retrieval Systems (902333)** using **Amazon Electronics customer product reviews**.

**Dataset:** [Amazon Reviews 2023 — McAuley Lab (Electronics)](https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023)

---

## 1. Project Overview

The system implements the complete Phase 1 and Phase 2 IR pipeline over the same Amazon Electronics corpus and document IDs (`R00001`–`R20000`):

- **Text Preprocessing & Controlled Comparison**: Lowercasing, contraction negation handling (`n't` → `not`), tokenization, English stopword removal preserving negations (`no`, `not`, `nor`, `never`), Porter stemming, plus an interactive controlled comparison of retaining vs. removing stopwords.
- **Indexing**: Inverted index, TF-IDF vector space model, and persistent zero-based **Positional Index** (`data/processed/positional_index.json`) with save/reload equivalence verification.
- **Search Modes**:
  - **Ranked Search** (TF-IDF + Cosine Similarity) with user-selectable **Top-K cutoff** (`5`, `10`, `20`, `50`), independent pagination, and optional **Controlled Synonym Expansion**.
  - **Boolean Search** (`AND`, `OR`, `NOT` with precedence `NOT > AND > OR`).
  - **Exact Phrase Search** (`"battery life"`) via positional adjacency in order.
  - **Proximity Search** (`battery NEAR/3 life`) checking `1 <= |pos(term2) - pos(term1)| <= k` in either order.
- **Query Reformulation (Chapter 5)**: Deterministic, domain-specific **Controlled Synonym Expansion** (`query_reformulation.py`) shared across Search, Reformulation, and Evaluation.
- **Index Compression**: Lossless `gzip` compression (level 6) of `positional_index.json` with byte-level, structure-level, and phrase-retrieval verification.
- **Retrieval Evaluation**: Five Electronics information needs evaluated at Top-K = 5 using `Precision@5` (fixed denominator 5), pool-based `Recall@5`, and `F1@5` against reviewed human relevance judgments (`src/evaluation/step1_judgments_reviewed.csv`).
- **Web Interface**: Six-page responsive FastAPI + HTML5/CSS3/Vanilla JS web application.

---

## 2. Project Structure

```text
Customer-Product-Review-Search/
├── app.py                              # FastAPI entrypoint, Search API, static file serving
├── query_reformulation.py              # Shared Controlled Synonym Expansion module (Ch. 5)
├── reformulation_api.py                # /api/reformulation/* endpoints
├── text_index_api.py                   # /api/text-index/* (doc inspect, preprocessing compare, postings, phrase trace, reload)
├── compression_api.py                  # /api/compression/metrics (gzip + lossless checks)
├── evaluation_api.py                   # /api/evaluation/* endpoints
├── synonym_evaluation.py               # Reproducible evaluation runner for Controlled Synonym Expansion
├── test_positions.py                   # Positional index & reload tests
├── test_query_parser.py                # Query parser, syntax, and engine tests
├── test_phase2_complete.py             # Comprehensive Phase 2 API, reformulation, Top-K & evaluation tests
├── requirements.txt
├── README.md
├── Phase2.md
├── src/
│   ├── data_collection/download_reviews.py
│   ├── data_quality/data_check.py
│   ├── preprocessing/preprocessing.py
│   ├── inverted_index.py
│   ├── boolean_search.py
│   ├── ranked_search.py
│   ├── positional_index.py
│   ├── query_parser.py
│   └── evaluation/
│       ├── queries.csv
│       ├── step1_judgments_reviewed.csv
│       ├── synonym_queries.csv
│       ├── synonym_comparison_results.csv
│       ├── synonym_comparison_metrics.csv
│       ├── reformulated_queries.csv        # Preserved historical manual pairs
│       ├── comparison_results.csv          # Preserved historical comparison results
│       ├── comparison_metrics.csv          # Preserved historical comparison metrics
│       ├── evaluate_retrieval.py
│       ├── reformulated_evaluation.py
│       └── step1_methodology.md
├── data/
│   ├── raw/amazon_reviews_raw.csv
│   └── processed/
│       ├── documents.csv
│       └── positional_index.json
├── reports/
│   ├── data_check_report.txt
│   ├── preprocessing_report.txt
│   └── query_syntax_report.txt
└── web/
    ├── index.html                      # Home
    ├── search.html                     # Search (4 modes, Top-K, reformulation toggle, pagination)
    ├── reformulation.html              # Query Reformulation & side-by-side comparison
    ├── text-index.html                 # Text, Preprocessing Comparison, Postings, Phrase Trace & Reload
    ├── compression.html                # Compression metrics & lossless verification
    ├── evaluation.html                 # Evaluation metrics, top-5 relevance cards & charts
    ├── css/style.css
    ├── js/
    └── FRONTEND_GUIDE.md
```

---

## 3. Setup & Running the Application

### Quick Start on Windows (One-Click Launcher)

Double-click **`run.bat`** in the repository root (or run `.\run.bat` in PowerShell / Command Prompt).

`run.bat` automatically:
1. Sets the working directory to the repository root.
2. Verifies Python 3.9+ is installed.
3. Creates `.venv` if it does not exist and installs `requirements.txt` only when needed.
4. Verifies that required dataset and evaluation files are present.
5. Starts FastAPI on `http://127.0.0.1:8000` (or an available port between `8001`–`8020` if `8000` is busy) and opens your default browser automatically once the server is ready.

Keep the console window open while using the application, and press `Ctrl+C` to stop the server.

---

### Manual Startup — Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

### Manual Startup — macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Then open `http://127.0.0.1:8000` in your browser.

### Dataset Access

The preprocessed Electronics sample (`data/processed/documents.csv`) and persisted positional index (`data/processed/positional_index.json`) are included in the repository. To regenerate from scratch from Hugging Face (`McAuley-Lab/Amazon-Reviews-2023`):

```powershell
python src/data_collection/download_reviews.py
python src/data_quality/data_check.py
python src/preprocessing/preprocessing.py
python src/positional_index.py
```

---

## 4. Supported Search Modes & Query Syntax

| Mode | Example | Behavior |
| --- | --- | --- |
| **Ranked** | `wireless headphones battery life` | TF-IDF + Cosine Similarity over `processed_text`. Supports user-selectable **Top-K** (`5`, `10`, `20`, `50`), pagination (`5` per page), and optional **Controlled Synonym Expansion**. |
| **Boolean** | `bluetooth AND speaker AND NOT static` | Exact set retrieval over `processed_text` (`NOT > AND > OR`). Highlights positive matching terms only. |
| **Exact Phrase** | `"battery life"` | Positional index adjacency check in exact word order (stopwords retained, 0-based positions). Highlights full matching phrase. |
| **Proximity** | `battery NEAR/3 life` | Positional index window check (`1 <= |pos(term2) - pos(term1)| <= k`, either order, `k >= 1`). |

Empty queries, unmatched quotes, invalid `NEAR/k` distances (`k < 1`), and malformed Boolean expressions return clear validation messages without crashing.

---

## 5. Query Reformulation (Controlled Synonym Expansion)

Implemented in `query_reformulation.py` and shared across Search, Reformulation, and Evaluation:

- Preserves the original query terms intact.
- Applies documented phrase-level rules (e.g., `"battery life"` → `runtime`, `endurance`; `"sound quality"` → `audio`, `clarity`) and single-term Electronics synonyms (e.g., `headphones` → `earphones`, `headset`; `laptop` → `notebook`; `backpack` → `bag`, `rucksack`; `phone` → `smartphone`, `mobile`; `charger` → `adapter`; `gasoline` → `fuel`, `petrol`; `smell` → `odor`, `scent`).
- Deduplicates candidates against both raw tokens and Porter-stemmed forms so redundant terms are never added.
- Leaves unsupported queries unchanged and explains which rule(s) were applied.

---

## 6. Preprocessing Comparison, Positional Index & Compression

- **Controlled Preprocessing Comparison** (`/api/text-index/preprocessing-compare` on **Text & index**): Compares `remove_stopwords=False` vs. `remove_stopwords=True` on any real dataset document and user query while keeping lowercasing, contraction negation handling (`no`, `not`, `nor`, `never`), and Porter stemming fixed.
- **Positional Index & Phrase Trace** (`/api/text-index/term/{term}` and `/api/text-index/phrase-trace`): Shows paginated multi-document postings (`df`, document IDs, 0-based positions) and traces exact phrase matching step by step (tokens → per-term postings → candidate document intersection → positional adjacency checks → final matches), plus before/after index reload verification.
- **Lossless Compression** (`/api/compression/metrics` on **Compression**):
  - Original JSON (`positional_index.json`): `17,945,003` bytes (`17.95 MB`)
  - Compressed GZIP (`positional_index.json.gz`, level 6, `mtime=0`): `5,981,631` bytes (`5.98 MB`) in the current runtime (`Python 3.14.7`, `zlib 1.3.1.zlib-ng`)
  - Compression Ratio (`S / C`): `3.000 : 1`
  - Space Saving (`(1 - C/S) × 100%`): `66.67%` (Remaining: `33.33%`)
  - Lossless verification: Byte-identical (`True`), index-structure-identical (`True`), phrase test `"battery life"` (`383` before vs. `383` after reload/decompression, `verified = True`).
  - **Environment note**: `Phase2.md` recorded `C = 5,865,293` bytes (`ratio = 3.060`, `saving = 67.32%`) on the exact same `17,945,003`-byte input with `compresslevel=6, mtime=0`. The difference (`116,338` bytes) is verified to come from Python 3.14's bundled `zlib-ng` (`1.3.1.zlib-ng`) vs. classic `zlib` in earlier Python versions; both outputs are standard, lossless gzip archives.

---

## 7. Retrieval Evaluation Results & Limitations

The **Evaluation** page displays the team's original saved evaluation (`comparison_metrics.csv`, `comparison_results.csv`, `reformulated_queries.csv`) as the **Primary Evaluation**, and provides an experiment switcher for the separate **Controlled Synonym Expansion Experiment** (`synonym_comparison_metrics.csv`, `synonym_comparison_results.csv`).

### Primary Evaluation (Team Saved Runs — `comparison_metrics.csv`)
- **Original Mean**: `Precision@5 = 0.4800`, `Recall@5 (pool) = 0.7833`, `F1@5 = 0.5667`
- **Reformulated Mean**: `Precision@5 = 0.3200`, `Recall@5 (pool) = 0.5833`, `F1@5 = 0.3889`

### Separate Experiment: Automatic Controlled Synonym Expansion (Extended Judgment Pool)

Reproduce with:

```powershell
python synonym_evaluation.py --extended-judgments src/evaluation/synonym_unjudged_review.csv
```

Both **Original** and **Reformulated (Controlled Synonym Expansion)** runs use the exact same corpus (`data/processed/documents.csv`), TF-IDF cosine ranker, extended judgment pool (`step1_judgments_reviewed.csv` + 14 AI-assisted judgments in `synonym_unjudged_review.csv`, pending project-owner confirmation), and cutoff `Top-K = 5` (`Precision@5` denominator is strictly `5`; `Recall@5` is pool-based):

| Query | Original Query | Reformulated Query | Orig P@5 / R@5 / F1@5 | Ref P@5 / R@5 / F1@5 | Outcome |
| --- | --- | --- | --- | --- | --- |
| **Q1** | `battery life` | `battery life runtime endurance` | `0.6000 / 0.7500 / 0.6667` | `0.6000 / 0.7500 / 0.6667` | Unchanged |
| **Q2** | `headphones sound quality` | `headphones sound quality audio clarity earphones headset` | `0.6000 / 0.3750 / 0.4615` | `0.8000 / 0.5000 / 0.6154` | Improved (`+0.1539`) |
| **Q3** | `laptop backpack` | `laptop backpack notebook bag rucksack` | `0.4000 / 0.3333 / 0.3636` | `0.8000 / 0.6667 / 0.7273` | Improved (`+0.3637`) |
| **Q4** | `phone charger` | `phone charger smartphone mobile adapter` | `0.6000 / 0.7500 / 0.6667` | `0.4000 / 0.5000 / 0.4444` | Reduced / drift (`-0.2223`) |
| **Q5** | `gasoline smell` | `gasoline smell fuel petrol odor scent` | `0.2000 / 0.5000 / 0.2857` | `0.2000 / 0.5000 / 0.2857` | Unchanged |
| **MEAN** | — | — | **`0.4800 / 0.5417 / 0.4888`** | **`0.5600 / 0.5833 / 0.5479`** | **`+0.0591` F1@5** |

### Interpretation & Limitations
- **Improved cases (Q2, Q3)**: Controlled synonyms (`earphones`, `headset`, `audio`, `clarity`, `notebook`, `bag`, `rucksack`) surfaced relevant reviews using alternative vocabulary (`Q2 F1@5 +0.1539`, `Q3 F1@5 +0.3637`).
- **Unchanged cases (Q1, Q5)**: `Q1` retained the exact same top-5 documents; `Q5` replaced one relevant document (`R00001`) with another (`R00608`), keeping `F1@5` unchanged.
- **Query drift case (Q4)**: Expanding `phone charger` with `smartphone`, `mobile`, and `adapter` pulled in non-relevant adapter/mobile reviews (`F1@5 -0.2223`).
- **Judgment provenance**: The 14 extended-pool judgments in `src/evaluation/synonym_unjudged_review.csv` were AI-assisted and require final confirmation by the project owner. All original team evaluation files (`step1_judgments_reviewed.csv`, `comparison_metrics.csv`, `comparison_results.csv`, `reformulated_queries.csv`) remain completely untouched.

---

## 8. Running Tests

Run the full test suite safely (without overwriting any team report files):

```powershell
python -m unittest test_positions test_query_parser test_phase2_complete -v
```

---

## 9. Attribution & AI Assistance Disclosure

- **Dataset**: Hou et al., *Amazon Reviews 2023*, McAuley Lab (Hugging Face: `McAuley-Lab/Amazon-Reviews-2023`).
- **Libraries**: `pandas`, `scikit-learn`, `nltk`, `fastapi`, `uvicorn`.
- **AI Assistance**: OpenAI ChatGPT and Google Gemini / Antigravity assisted with implementation, frontend design, integration, testing, and documentation across Phase 2 components, reviewed and verified against the project dataset and test suite.
