"""Phase 2, steps 4 and 5. Run python src/positional_index.py from project root."""
import csv
import gzip
import json
from itertools import islice
from pathlib import Path
if __package__:
    from .preprocessing.preprocessing import tokenize, preprocess_text
else:
    from preprocessing.preprocessing import tokenize, preprocess_text

DATA = Path(__file__).resolve().parents[1] / "data" / "processed"
CSV = DATA / "documents.csv"
INDEX = DATA / "positional_index.json"


def tokens(text):
    # Exact phrases need every original position, including stopwords.
    return enumerate(tokenize(text))


def build_index(rows):
    index = {}
    for row in rows:
        for pos, word in tokens(row["document_text"]):
            index.setdefault(word, {}).setdefault(row["doc_id"], []).append(pos)
    return index


def phrase_search(index, phrase, trace=False):
    """Return original doc IDs for a phrase supplied by the query parser."""
    words = [w for _, w in tokens(phrase)]
    if not words:
        return []
    postings = [index.get(w, {}) for w in words]
    candidates = set(postings[0]).intersection(*postings[1:])
    if trace:
        print("Posting sample:", words[0], dict(islice(postings[0].items(), 2)))
        print("Intersection:", len(candidates), "candidates. Sample:", sorted(candidates)[:4])
    shown = set()
    matches = []
    for doc in sorted(candidates):
        starts = set(postings[0][doc])
        for offset, posting in enumerate(postings[1:], 1):
            starts.intersection_update(p - offset for p in posting[doc])
        if trace and bool(starts) not in shown:
            shown.add(bool(starts))
            print(doc, [p[doc] for p in postings], "matched starts:", sorted(starts))
        if starts:
            matches.append(doc)
    return matches


def load_index():
    if not INDEX.exists() or CSV.stat().st_mtime_ns > INDEX.stat().st_mtime_ns:
        with CSV.open(encoding="utf-8-sig", newline="") as source:
            index = build_index(csv.DictReader(source))
        INDEX.write_text(json.dumps(index, separators=(",", ":")), encoding="utf-8")
        return index
    return json.loads(INDEX.read_bytes())


def compare():
    doc, query = "The battery of the phone", "battery in the phone"
    print("Document:", doc, "| Query:", query)
    for remove in (False, True):
        d = preprocess_text(doc, remove).split()
        q = preprocess_text(query, remove).split()
        print("Remove stopwords:", remove, "| Document:", d, "| Query:", q,
              "| All query terms present:", set(q) <= set(d))
    print("Removing 'of' and 'in' hides the difference. Exact search keeps both.")
    print("Original positions:", list(tokens(doc)))


def main():
    compare()
    index = load_index()
    phrase = "battery life"
    print("Phrase:", phrase)
    before = phrase_search(index, phrase, trace=True)
    raw = INDEX.read_bytes()
    archive = INDEX.with_suffix(".json.gz")
    archive.write_bytes(gzip.compress(raw, compresslevel=6, mtime=0))
    restored = gzip.decompress(archive.read_bytes())
    if restored != raw or json.loads(restored) != index:
        raise ValueError("Lossless compression check failed")
    s, c = len(raw), archive.stat().st_size
    print(f"S={s} bytes C={c} bytes ratio={s/c:.3f} saving={(1-c/s)*100:.2f}%")
    if c > s:
        print("gzip overhead can outweigh savings on small inputs.")
    after = phrase_search(json.loads(INDEX.read_bytes()), phrase)
    print("Before / after reload:", len(before), len(after), "| Same IDs:", before == after)
    if before != after:
        raise ValueError("Reload changed results")
    print("Lossless and reload checks passed:", phrase, len(before), "matches")


if __name__ == "__main__":
    main()
