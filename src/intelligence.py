"""Deterministic, explainable claim analysis for MemoryMesh."""
from __future__ import annotations
import re
from datetime import date
from typing import Iterable

_VALUE_ALIASES = {
    "postgres": "postgresql", "postgresql": "postgresql",
    "js": "javascript", "javascript": "javascript",
    "py": "python", "python": "python",
    "k8s": "kubernetes", "kubernetes": "kubernetes",
    "tf": "terraform", "terraform": "terraform",
}
_NEGATION = {"not", "no", "never", "without", "disabled", "inactive", "false"}
_STOPWORDS = {"a", "an", "the", "of", "for", "and", "or", "to", "in", "on", "with"}


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().casefold())


def canonical_value(value: str) -> str:
    """Normalize explicit aliases while preserving punctuation and separators."""
    normalized = normalize_text(value)
    return re.sub(
        r"[a-z0-9][a-z0-9.#_+-]*",
        lambda match: _VALUE_ALIASES.get(match.group(), match.group()),
        normalized,
    )


def _tokens(value: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", normalize_text(value)) if t not in _STOPWORDS}


def temporal_overlap(first, second) -> bool:
    """Check overlap for half-open [valid_from, valid_to) intervals."""
    start = max(date.fromisoformat(first.valid_from), date.fromisoformat(second.valid_from))
    ends = [date.fromisoformat(x) for x in (first.valid_to, second.valid_to) if x]
    return not ends or start < min(ends)


def classify_values(first_value: str, second_value: str) -> dict:
    first, second = canonical_value(first_value), canonical_value(second_value)
    if first == second:
        relation = "equivalent"
    else:
        a, b = _tokens(first), _tokens(second)
        relation = "polarity_conflict" if (
            (bool(a & _NEGATION) != bool(b & _NEGATION))
            and (a - _NEGATION) == (b - _NEGATION)
        ) else "distinct"
    return {"relation": relation, "canonical_first": first, "canonical_second": second,
            "method": "explicit_alias_and_polarity_rules"}


def confidence_assessment(confidence: float) -> dict:
    if confidence >= 0.85:
        band, caution = "high", "High supplied confidence; source quality remains unverified."
    elif confidence >= 0.60:
        band, caution = "medium", "Moderate supplied confidence; corroborate consequential claims."
    else:
        band, caution = "low", "Low supplied confidence; retain uncertainty."
    return {"value": float(confidence), "band": band,
            "calibrated_probability": False, "caution": caution}


def analyze_claim(new_memory, existing: Iterable) -> dict:
    comparable = []
    for old in existing:
        if old.memory_id == new_memory.memory_id or (normalize_text(old.entity), normalize_text(old.attribute), normalize_text(old.context)) != (
            normalize_text(new_memory.entity), normalize_text(new_memory.attribute), normalize_text(new_memory.context)
        ) or old.status in {"rejected", "superseded"}:
            continue
        relation = classify_values(old.value, new_memory.value)["relation"]
        comparable.append({
            "memory_id": old.memory_id, "existing_value": old.value, "candidate_value": new_memory.value,
            "value_relation": relation, "temporal_overlap": temporal_overlap(old, new_memory),
            "existing_confidence": confidence_assessment(old.confidence),
            "candidate_confidence": confidence_assessment(new_memory.confidence),
            "existing_source": old.source, "candidate_source": new_memory.source,
            "same_source": normalize_text(old.source) == normalize_text(new_memory.source),
        })
    return {
        "method": "deterministic_rules", "comparable_claim_count": len(comparable),
        "equivalent_claims": sum(x["value_relation"] == "equivalent" for x in comparable),
        "distinct_claims": sum(x["value_relation"] == "distinct" for x in comparable),
        "polarity_conflicts": sum(x["value_relation"] == "polarity_conflict" for x in comparable),
        "overlapping_claims": sum(bool(x["temporal_overlap"]) for x in comparable),
        "claims": comparable,
        "limitations": [
            "Alias matching uses a small explicit vocabulary, not general semantic understanding.",
            "Confidence is user-supplied and is not calibrated against source accuracy.",
            "Different claims are not automatically resolved by confidence; chronology and explicit corrections remain authoritative.",
        ],
    }


def dependency_impact(memories: Iterable, changed_memory_ids: Iterable[str]) -> dict:
    records, changed = list(memories), set(changed_memory_ids)
    known = {m.memory_id for m in records}
    direct = {m.memory_id for m in records if set(m.depends_on or []) & changed}
    transitive, frontier = set(direct), set(direct)
    while frontier:
        nxt = {m.memory_id for m in records if m.memory_id not in transitive
               and set(m.depends_on or []) & frontier}
        transitive.update(nxt)
        frontier = nxt
    return {"changed_memory_ids": sorted(changed & known), "direct_dependents": sorted(direct),
            "transitive_dependents": sorted(transitive), "impact_count": len(transitive),
            "automatic_cascade": False}


def intelligence_snapshot(memories: Iterable) -> dict:
    records = list(memories)
    active = [m for m in records if m.status == "active"]
    low = sorted(m.memory_id for m in records if m.confidence < 0.60)
    pairs = []
    for i, first in enumerate(active):
        for second in active[i + 1:]:
            same_key = (normalize_text(first.entity), normalize_text(first.attribute), normalize_text(first.context)) == (
                normalize_text(second.entity), normalize_text(second.attribute), normalize_text(second.context))
            if same_key and classify_values(first.value, second.value)["relation"] != "equivalent" and temporal_overlap(first, second):
                pairs.append([first.memory_id, second.memory_id])
    known = {m.memory_id for m in records}
    dangling = sorted({dep for m in records for dep in (m.depends_on or []) if dep not in known})
    return {"memory_count": len(records), "active_count": len(active),
            "low_confidence_memory_ids": low, "overlapping_distinct_claim_pairs": pairs,
            "dangling_dependencies": dangling, "rule_based_only": True}
