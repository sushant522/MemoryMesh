"""Human-readable evidence helpers for MemoryMesh UI explanations."""

from __future__ import annotations

import re
from datetime import date
from typing import Iterable


def _tokens(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", (value or "").casefold()))


def retrieval_evidence(memory, query: str, selected_context: str = "", on_date: str | None = None) -> dict:
    """Describe literal query-to-memory overlap without claiming semantic inference."""
    query_tokens = _tokens(query)
    entity_tokens = _tokens(memory.entity)
    attribute_tokens = _tokens(memory.attribute)
    value_tokens = _tokens(memory.value)
    context_tokens = _tokens(memory.context)

    target_date = date.fromisoformat(on_date) if on_date else date.today()
    valid_from = date.fromisoformat(memory.valid_from)
    valid_to = date.fromisoformat(memory.valid_to) if memory.valid_to else None
    valid_on_date = valid_from <= target_date and (valid_to is None or target_date < valid_to)

    return {
        "entity_matches": sorted(query_tokens & entity_tokens),
        "attribute_matches": sorted(query_tokens & attribute_tokens),
        "value_matches": sorted(query_tokens & value_tokens),
        "context_matches": sorted(query_tokens & context_tokens),
        "context_filter_matches": (
            not selected_context
            or not memory.context
            or memory.context.casefold() == selected_context.casefold()
        ),
        "valid_on_date": valid_on_date,
        "source": memory.source,
        "confidence": memory.confidence,
    }


def summarize_conflict_group(memories: Iterable) -> dict:
    """Summarize whether distinct, non-superseded claims overlap in time."""
    claims = [m for m in memories if m.status not in {"rejected", "superseded"}]
    overlapping_pairs = []
    for index, first in enumerate(claims):
        first_start = date.fromisoformat(first.valid_from)
        first_end = date.fromisoformat(first.valid_to) if first.valid_to else None
        for second in claims[index + 1:]:
            if first.value.strip().casefold() == second.value.strip().casefold():
                continue
            second_start = date.fromisoformat(second.valid_from)
            second_end = date.fromisoformat(second.valid_to) if second.valid_to else None
            start = max(first_start, second_start)
            ends = [end for end in (first_end, second_end) if end is not None]
            end = min(ends) if ends else None
            if end is None or start < end:
                overlapping_pairs.append((first.memory_id, second.memory_id))
    return {
        "status": "unresolved" if overlapping_pairs else "resolved_or_historical",
        "claim_count": len(claims),
        "overlapping_conflict_pairs": overlapping_pairs,
    }
