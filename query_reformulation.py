"""Controlled Synonym Expansion for Customer Product Review Search (Phase 2, Step 3).

Implements a deterministic, transparent, domain-specific Chapter 5 query
reformulation technique for Amazon Electronics product reviews.

Key properties:
  - Preserves the original user query intact.
  - Matches documented multi-word phrases and single terms in the Electronics domain.
  - Prevents duplicate additions by checking both raw tokens and Porter-stemmed forms
    from the project's existing preprocessing pipeline.
  - Handles unsupported queries cleanly without inventing unrelated synonyms.
  - Reusable across the Search API, Reformulation API, and Evaluation scripts.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

from src.preprocessing.preprocessing import preprocess_text, tokenize


# Controlled phrase-level synonyms (checked before single-term rules).
# Each entry maps a normalized multi-word phrase to genuine synonyms or
# Electronics domain-equivalent expressions.
PHRASE_SYNONYMS: Dict[str, Tuple[List[str], str]] = {
    "battery life": (
        ["runtime", "endurance"],
        "Maps 'battery life' to Electronics duration synonyms (runtime, endurance).",
    ),
    "sound quality": (
        ["audio", "clarity"],
        "Maps 'sound quality' to audio reproduction synonyms (audio, clarity).",
    ),
    "noise canceling": (
        ["isolation", "quiet"],
        "Maps 'noise canceling' to acoustic noise-reduction equivalents (isolation, quiet).",
    ),
    "noise cancelling": (
        ["isolation", "quiet"],
        "Maps 'noise cancelling' to acoustic noise-reduction equivalents (isolation, quiet).",
    ),
    "fast charging": (
        ["quick", "rapid"],
        "Maps 'fast charging' to charging-speed synonyms (quick, rapid).",
    ),
    "build quality": (
        ["durability", "construction"],
        "Maps 'build quality' to physical craftsmanship synonyms (durability, construction).",
    ),
}

# Controlled single-term synonyms for Amazon Electronics customer reviews.
# Every entry uses genuine synonyms or strict Electronics domain equivalents.
TERM_SYNONYMS: Dict[str, Tuple[List[str], str]] = {
    "headphones": (
        ["earphones", "headset"],
        "Expands 'headphones' with personal audio device synonyms (earphones, headset).",
    ),
    "headphone": (
        ["earphones", "headset"],
        "Expands 'headphone' with personal audio device synonyms (earphones, headset).",
    ),
    "earbuds": (
        ["earphones"],
        "Expands 'earbuds' with in-ear listening synonym (earphones).",
    ),
    "laptop": (
        ["notebook"],
        "Expands 'laptop' with portable computer synonym (notebook).",
    ),
    "backpack": (
        ["bag", "rucksack"],
        "Expands 'backpack' with carrying-pack synonyms (bag, rucksack).",
    ),
    "phone": (
        ["smartphone", "mobile"],
        "Expands 'phone' with mobile handset synonyms (smartphone, mobile).",
    ),
    "charger": (
        ["adapter"],
        "Expands 'charger' with power-supply equivalent (adapter).",
    ),
    "gasoline": (
        ["fuel", "petrol"],
        "Expands 'gasoline' with fuel synonyms (fuel, petrol).",
    ),
    "smell": (
        ["odor", "scent"],
        "Expands 'smell' with olfactory synonyms (odor, scent).",
    ),
    "odor": (
        ["smell", "scent"],
        "Expands 'odor' with olfactory synonyms (smell, scent).",
    ),
    "wireless": (
        ["bluetooth", "cordless"],
        "Expands 'wireless' with cable-free Electronics equivalents (bluetooth, cordless).",
    ),
    "cable": (
        ["cord", "wire"],
        "Expands 'cable' with connector-lead synonyms (cord, wire).",
    ),
    "screen": (
        ["display", "monitor"],
        "Expands 'screen' with visual panel synonyms (display, monitor).",
    ),
    "durable": (
        ["sturdy", "rugged"],
        "Expands 'durable' with longevity/strength synonyms (sturdy, rugged).",
    ),
    "cheap": (
        ["inexpensive", "affordable"],
        "Expands 'cheap' with low-cost synonyms (inexpensive, affordable).",
    ),
    "microphone": (
        ["mic"],
        "Expands 'microphone' with standard abbreviation (mic).",
    ),
    "portable": (
        ["compact", "lightweight"],
        "Expands 'portable' with mobility-oriented equivalents (compact, lightweight).",
    ),
    "defective": (
        ["faulty", "broken"],
        "Expands 'defective' with malfunction synonyms (faulty, broken).",
    ),
    "waterproof": (
        ["resistant"],
        "Expands 'waterproof' with water-protection equivalent (resistant).",
    ),
}


def _normalize_whitespace(query: str) -> str:
    return re.sub(r"\s+", " ", str(query or "")).strip()


def expand_query(query: str) -> dict:
    """Apply Controlled Synonym Expansion to a ranked search query.

    Returns a dictionary containing:
      - original_query: cleaned original query string
      - revised_query: original query plus unique expansion terms
      - added_terms: ordered list of newly added expansion terms
      - applied_rules: list of dicts describing each matched rule
      - expanded: True if at least one expansion term was added
      - method: name of the reformulation technique
      - message: human-readable summary of what happened
    """
    original = _normalize_whitespace(query)

    if not original:
        return {
            "original_query": "",
            "revised_query": "",
            "added_terms": [],
            "applied_rules": [],
            "expanded": False,
            "method": "Controlled Synonym Expansion",
            "message": "Empty query — no expansion applied.",
        }

    raw_tokens = tokenize(original)
    if not raw_tokens:
        return {
            "original_query": original,
            "revised_query": original,
            "added_terms": [],
            "applied_rules": [],
            "expanded": False,
            "method": "Controlled Synonym Expansion",
            "message": "No searchable terms found — original query retained.",
        }

    # Track both raw tokens and stemmed forms to prevent redundant additions.
    seen_raw = set(raw_tokens)
    seen_stems = set(preprocess_text(original).split())

    added_terms: List[str] = []
    applied_rules: List[dict] = []

    def _try_add(trigger: str, candidates: List[str], explanation: str, rule_type: str) -> None:
        newly_added: List[str] = []
        for candidate in candidates:
            cand_lower = candidate.lower().strip()
            cand_stems = set(preprocess_text(cand_lower).split())
            if not cand_lower or cand_lower in seen_raw:
                continue
            if cand_stems and cand_stems.issubset(seen_stems):
                continue
            seen_raw.add(cand_lower)
            seen_stems.update(cand_stems)
            added_terms.append(cand_lower)
            newly_added.append(cand_lower)

        if newly_added:
            applied_rules.append({
                "trigger": trigger,
                "rule_type": rule_type,
                "added_terms": newly_added,
                "explanation": explanation,
            })

    # 1. Check multi-word phrases (contiguous normalized token match).
    normalized_text = " " + " ".join(raw_tokens) + " "
    matched_phrase_tokens = set()
    for phrase, (synonyms, explanation) in PHRASE_SYNONYMS.items():
        if f" {phrase} " in normalized_text:
            _try_add(phrase, synonyms, explanation, "phrase")
            matched_phrase_tokens.update(phrase.split())

    # 2. Check single terms in order of appearance (skipping terms already covered by a phrase rule).
    checked_terms = set()
    for tok in raw_tokens:
        if tok in checked_terms or tok in matched_phrase_tokens:
            continue
        checked_terms.add(tok)
        if tok in TERM_SYNONYMS:
            synonyms, explanation = TERM_SYNONYMS[tok]
            _try_add(tok, synonyms, explanation, "term")

    if added_terms:
        revised = f"{original} {' '.join(added_terms)}"
        message = (
            f"Controlled synonym expansion added {len(added_terms)} term(s): "
            f"{', '.join(added_terms)}."
        )
    else:
        revised = original
        message = "No controlled synonym rule matched — original query retained."

    return {
        "original_query": original,
        "revised_query": revised,
        "added_terms": added_terms,
        "applied_rules": applied_rules,
        "expanded": bool(added_terms),
        "method": "Controlled Synonym Expansion",
        "message": message,
    }


def list_synonym_rules() -> dict:
    """Return the documented controlled synonym dictionary for inspection or UI help."""
    return {
        "method": "Controlled Synonym Expansion",
        "phrase_rules": [
            {"trigger": k, "synonyms": v[0], "explanation": v[1]}
            for k, v in PHRASE_SYNONYMS.items()
        ],
        "term_rules": [
            {"trigger": k, "synonyms": v[0], "explanation": v[1]}
            for k, v in TERM_SYNONYMS.items()
        ],
    }
