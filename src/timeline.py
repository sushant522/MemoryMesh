"""Read-only helpers for presenting temporal memory histories."""
from __future__ import annotations
from dataclasses import asdict, is_dataclass
from typing import Iterable, Any


def build_timeline_records(memories: Iterable[Any], entity: str | None = None, context: str | None = None) -> list[dict[str, Any]]:
    """Return chronologically sorted, presentation-safe records without mutation."""
    rows = []
    entity_key = entity.strip().casefold() if entity else None
    context_key = context.strip().casefold() if context else None
    for memory in memories:
        item = asdict(memory) if is_dataclass(memory) else dict(memory)
        if entity_key and str(item.get("entity", "")).strip().casefold() != entity_key:
            continue
        if context_key and str(item.get("context", "")).strip().casefold() != context_key:
            continue
        rows.append({key: item.get(key, default) for key, default in {
            "memory_id": "", "entity": "", "attribute": "", "value": "", "context": "",
            "valid_from": "", "valid_to": None, "status": "active", "source": "",
            "confidence": 0.0, "conflict_group": None,
        }.items()})
    return sorted(rows, key=lambda row: (row["valid_from"], row["entity"].casefold(), row["attribute"].casefold(), row["value"].casefold(), row["memory_id"]))
