# Frontend Integration Guide — Customer Product Review Search

This guide documents all frontend files created inside `web/`, the purpose of each page, every HTML element ID and dynamic data container, and clear integration points for connecting your Python backend.

> **Important:** All pages currently display **clearly labeled visual placeholders** and perform **visual UI interactions only**. No backend endpoints, `fetch()` calls, search algorithms, or fabricated metrics are included.

---

## 1. Created Files

| File | Purpose |
| --- | --- |
| `web/index.html` | **Home** — Project overview, main search bar, and navigation cards to all five feature pages. |
| `web/search.html` | **Search** — Search bar, mode selector (`Ranked`, `Boolean`, `Exact phrase`, `Proximity`), query syntax examples, result cards, pagination, and Loading / Empty / Error states. |
| `web/reformulation.html` | **Query Reformulation** — Original query input, reformulated query display, and side-by-side result comparison containers. |
| `web/text-index.html` | **Text & Positional Index** — Document lookup, raw vs. preprocessed text, token visualization, positional index table, and phrase verification before/after reload. |
| `web/compression.html` | **Index Compression** — Compression ratio, space saved, lossless integrity check, and visual size comparison bars. |
| `web/evaluation.html` | **Evaluation** — Precision@5, Recall@5, F1@5 cards (reformulated vs. baseline) and top-5 retrieved document comparison with relevance indicators. |
| `web/css/style.css` | Shared design tokens (`:root` variables), layout grid, cards, navigation, score rings, progress bars, tables, and responsive breakpoints. |
| `web/js/common.js` | Shared mobile navigation drawer toggle. |
| `web/js/home.js` | Routes submitted Home search queries to `search.html?q=...`. |
| `web/js/search.js` | Mode switching, syntax example chip insertion, pagination UI state, and UI state preview tabs. |
| `web/js/reformulation.js` | Live preview echo for original query and scroll-to-comparison behavior. |
| `web/js/text-index.js` | Form handlers for document inspection and phrase verification labels. |
| `web/js/compression.js` | Click hook for the refresh metrics button. |
| `web/js/evaluation.js` | Updates active evaluation query label when switching the dropdown. |

---

## 2. Page-by-Page Element IDs & Dynamic Data Containers

### 2.1 Home (`web/index.html`)
- **Form & Inputs**
  - `#home-search-form` — Main search form (redirects to `search.html?q=<query>`).
  - `#home-search-input` — Main search input field.
  - `#home-search-btn` — Submit button.
- **Navigation Cards**
  - `#nav-card-search`, `#nav-card-reformulation`, `#nav-card-text-index`, `#nav-card-compression`, `#nav-card-evaluation`.

### 2.2 Search (`web/search.html`)
- **Search Controls**
  - `#search-form` — Search submission form.
  - `#search-query-input` — Query text input (auto-populated from `?q=` URL parameter).
  - `#search-submit-btn` — Primary submit button.
  - `#search-mode-group` — Mode button group containing:
    - `#mode-ranked` (`data-search-mode="ranked"`)
    - `#mode-boolean` (`data-search-mode="boolean"`)
    - `#mode-phrase` (`data-search-mode="phrase"`)
    - `#mode-proximity` (`data-search-mode="proximity"`)
  - `#query-syntax-examples` — Container of clickable example chips (`data-example-mode`, `data-example-query`).
  - `#search-mode-hint` — Short description of the active search mode.
- **Dynamic Results & UI States**
  - `#results-summary` — Result count / query status summary text (`aria-live="polite"`).
  - `#search-results-container` — Wrapper for results list and pagination (toggle `.is-hidden`).
  - `#search-results-list` — **Dynamic container** for `<article class="result-card">` items. Each card expects:
    - Circular SVG `.score-ring` (`.score-ring-fill`, add `.is-low` for lower scores, `.score-ring-value` for numeric score; omit or hide for unranked Boolean/Exact/Proximity modes if not applicable).
    - `.result-title` — Review title or product heading.
    - `.result-snippet` — Review excerpt (wrap matched terms in `<span class="highlight-term">`).
    - `.result-doc-id` — Document ID (e.g., `REV-001`).
  - `#search-pagination`, `#pagination-prev`, `#pagination-next`, and `[data-page-number]` buttons.
  - `#search-loading-state` — Loading spinner panel (remove `.is-hidden` while fetching).
  - `#search-empty-state` — Empty results panel (remove `.is-hidden` when `results.length === 0`).
  - `#search-error-state` & `#search-error-message` — Error panel (remove `.is-hidden` on invalid syntax or API errors).

### 2.3 Query Reformulation (`web/reformulation.html`)
- **Inputs & Query Display**
  - `#reformulation-form` — Form wrapping the query comparison controls.
  - `#original-query-input` — Original user query input.
  - `#reformulated-query-display` — Container displaying the expanded query.
  - `#reformulated-base-text` — Original query portion inside the preview.
  - `#reformulated-added-terms` — **Dynamic container** for expanded terms chip (e.g., `+ bluetooth + noise`).
  - `#compare-results-btn` — Primary action button to trigger comparison.
  - `#reformulation-status` — Status / feedback caption.
- **Dynamic Side-by-Side Containers**
  - `#comparison-section` — Two-column comparison grid.
  - `#original-results-meta` & `#original-results-list` — **Dynamic `<ol>`** for original query top results.
  - `#reformulated-results-meta` & `#reformulated-results-list` — **Dynamic `<ol>`** for reformulated query top results.

### 2.4 Text & Positional Index (`web/text-index.html`)
- **Document Lookup**
  - `#doc-inspect-form`, `#doc-id-input`, `#doc-inspect-btn`, `#doc-inspect-status`.
- **Dynamic Inspection Containers**
  - `#original-text-content` — Raw review text.
  - `#preprocessed-text-content` — Normalized / preprocessed review text.
  - `#token-list` — **Dynamic container** for `<span class="token-pill">token <span class="token-pos">0</span></span>` chips.
  - `#positional-index-table` & `#positional-index-body` — **Dynamic `<tbody>`** for positional postings rows (`<span class="term-badge">term</span>` and `<td class="mono-text">doc: [pos]</td>`).
- **Phrase Reload Verification**
  - `#phrase-verification-card`, `#phrase-verify-form`, `#phrase-query-input`, `#phrase-verify-btn`.
  - `#phrase-test-label` — Heading displaying the tested phrase.
  - `#phrase-before-reload` — **Dynamic container** for document ID badges (`<span class="doc-badge is-relevant">DOC</span>`) matched before reload.
  - `#phrase-after-reload` — **Dynamic container** for document ID badges matched after index reload.
  - `#phrase-reload-status` — Verification badge (add `.is-verified` when before and after match).

### 2.5 Compression (`web/compression.html`)
- **KPI Values**
  - `#compression-ratio-value` — e.g., `3.2 : 1`.
  - `#space-saved-value` — e.g., `68.5%`.
  - `#lossless-status-value` — e.g., `✓ Lossless` or `Failed`.
  - `#lossless-status-detail` — Supporting status caption.
- **Visual Size Comparison**
  - `#size-comparison-card` — Comparison container.
  - `#original-size-value` & `#original-size-bar` (update `style.width = "100%"`).
  - `#compressed-size-value` & `#compressed-size-bar` (update `style.width = (compressed / original * 100) + "%"`).
  - `#refresh-compression-btn` & `#compression-status-note`.

### 2.6 Evaluation (`web/evaluation.html`)
- **Query Context**
  - `#eval-query-context`, `#eval-query-select`, `#eval-active-query`, `#eval-relevant-docs`.
- **KPI Cards (k = 5)**
  - `#precision-at-5-value` (reformulated) & `#precision-at-5-baseline` (`Baseline: ...`).
  - `#recall-at-5-value` (reformulated) & `#recall-at-5-baseline` (`Baseline: ...`).
  - `#f1-at-5-value` (reformulated) & `#f1-at-5-baseline` (`Baseline: ...`).
- **Top-5 Comparison Table**
  - `#eval-comparison-card` & `#eval-comparison-table`.
  - `#eval-baseline-docs` — **Dynamic container** for 5 `<span class="doc-badge">` elements (add `.is-relevant` for relevant docs).
  - `#eval-reformulated-docs` — **Dynamic container** for 5 `<span class="doc-badge">` elements (add `.is-relevant` for relevant docs).

---

## 3. Suggested Backend Integration Points

When you implement your backend (e.g., FastAPI or Flask serving `web/` as static files or exposing JSON endpoints), you can wire each page cleanly inside its matching file in `web/js/`:

1. **Search (`web/js/search.js`)**
   - In the `#search-form` submit handler and pagination button handlers:
     - Call `setPreviewState("loading")`.
     - Request your search endpoint with `{ q, mode: activeMode, page: currentPage }`.
     - Render returned items into `#search-results-list`, update `#results-summary`, and switch to `results`, `empty`, or `error` state.
   - Tip: Once connected, you can remove or hide the `.state-switcher` preview bar in `web/search.html`.

2. **Query Reformulation (`web/js/reformulation.js`)**
   - In the `#reformulation-form` submit handler:
     - Send `#original-query-input.value` to your reformulation endpoint.
     - Populate `#reformulated-added-terms`, `#original-results-list`, and `#reformulated-results-list`.

3. **Text & Positional Index (`web/js/text-index.js`)**
   - In `#doc-inspect-form`: fetch raw text, preprocessed text, token list, and sample postings for `#doc-id-input.value`, then populate `#original-text-content`, `#preprocessed-text-content`, `#token-list`, and `#positional-index-body`.
   - In `#phrase-verify-form`: run the before-reload vs. after-reload phrase check on the backend and populate `#phrase-before-reload`, `#phrase-after-reload`, and `#phrase-reload-status`.

4. **Compression (`web/js/compression.js`)**
   - On `DOMContentLoaded` and `#refresh-compression-btn` click: fetch index compression stats and update `#compression-ratio-value`, `#space-saved-value`, `#lossless-status-value`, `#original-size-value`, `#compressed-size-value`, and `#compressed-size-bar.style.width`.

5. **Evaluation (`web/js/evaluation.js`)**
   - Populate `#eval-query-select` with your benchmark queries on load, and on `change` fetch `Precision@5`, `Recall@5`, `F1@5`, and the top-5 baseline/reformulated document IDs with relevance flags to update the KPI cards and `#eval-baseline-docs` / `#eval-reformulated-docs`.

---

## 4. Previewing Locally

To preview the static frontend locally without any backend:

```powershell
python -m http.server 8000 --directory web
```

Then open `http://localhost:8000/` in your browser.
