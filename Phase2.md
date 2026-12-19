# Phrase search and compression
Run from the repository root with the original data/processed/documents.csv.
Install dependencies with python -m pip install -r requirements.txt.
Run python src/positional_index.py for the demo and python test_positions.py for tests.
The first run builds data/processed/positional_index.json. Later runs reload it unless the CSV is newer.
Delete the generated JSON to rebuild if tokenization changes. The demo also generates a .json.gz copy.

## Step 2 integration
From the project root:
```python
from src.positional_index import load_index, phrase_search
index = load_index()  # once at startup
ids = phrase_search(index, "battery life")  # parser supplies phrase contents
```
The parser handles quote validation. Exact matches use Phase 1 lowercase and contraction normalization,
with all word and number tokens retained, without stemming. Positions start at zero.
Boolean and ranked search keep their Phase 1 inputs.
The demo compares stopword settings with identical stemming. It intersects IDs before checking adjacency.
S and C are JSON and gzip bytes. Ratio = S/C. Saving = 100*(1-C/S).
Dataset: McAuley Lab Amazon Reviews 2023, Electronics, same Phase 1 sample.
AI assistance: OpenAI ChatGPT helped implement, test and document steps 4 and 5.

## Recorded run
```
Document: The battery of the phone | Query: battery in the phone
Remove stopwords: False | Document: ['the', 'batteri', 'of', 'the', 'phone'] | Query: ['batteri', 'in', 'the', 'phone'] | All query terms present: False
Remove stopwords: True | Document: ['batteri', 'phone'] | Query: ['batteri', 'phone'] | All query terms present: True
Removing 'of' and 'in' hides the difference. Exact search keeps both.
Original positions: [(0, 'the'), (1, 'battery'), (2, 'of'), (3, 'the'), (4, 'phone')]
Phrase: battery life
Posting sample: battery {'R00136': [23], 'R00138': [9]}
Intersection: 423 candidates. Sample: ['R00136', 'R00138', 'R00220', 'R00233']
R00136 [[23], [24]] matched starts: [23]
R02908 [[495], [457]] matched starts: []
S=17945003 bytes C=5865293 bytes ratio=3.060 saving=67.32%
Before / after reload: 383 383 | Same IDs: True
Lossless and reload checks passed: battery life 383 matches
```
