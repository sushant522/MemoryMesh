"""Reproducible, isolated demo scenarios for MemoryMesh."""

from __future__ import annotations

from typing import Any

from .memory_engine import MemoryStore, normalize

TEMPORAL_DEMO_ENTITY = "MemoryMesh Demo Server"
TEMPORAL_DEMO_FACTS = (
    {
        "attribute": "runtime",
        "value": "Python 3.10",
        "valid_from": "2025-01-01",
        "source": "Demo infrastructure inventory",
        "confidence": 0.90,
    },
    {
        "attribute": "runtime",
        "value": "Python 3.12",
        "valid_from": "2026-01-01",
        "source": "Demo migration record",
        "confidence": 0.95,
    },
)


def load_temporal_demo(store: MemoryStore) -> dict[str, Any]:
    """Load an isolated two-version timeline and return actual engine outcomes.

    The dedicated demo entity prevents changes to a user's real memories. The
    operation is idempotent: rerunning it encounters the engine's duplicate
    rejection, does not add duplicate records, and still returns the timeline.
    """

    outcomes = []
    for fact in TEMPORAL_DEMO_FACTS:
        outcomes.append(
            store.add(
                TEMPORAL_DEMO_ENTITY,
                fact["attribute"],
                fact["value"],
                "demo",
                fact["valid_from"],
                fact["source"],
                fact["confidence"],
            )
        )

    records = sorted(
        [
            memory
            for memory in store.memories
            if normalize(memory.entity) == normalize(TEMPORAL_DEMO_ENTITY)
            and normalize(memory.attribute) == "runtime"
            and normalize(memory.context) == "demo"
            and memory.value in {"Python 3.10", "Python 3.12"}
        ],
        key=lambda memory: (memory.valid_from, memory.value),
    )

    return {
        "outcomes": outcomes,
        "records": records,
        "already_loaded": bool(records) and all(
            result["operation"] == "reject" for result in outcomes
        ),
    }


CONFLICT_DEMO_ENTITY = "MemoryMesh Demo Database"
CONFLICT_DEMO_FACTS = (
    {
        "attribute": "database",
        "value": "PostgreSQL",
        "valid_from": "2026-12-01",
        "source": "Demo infrastructure inventory",
        "confidence": 0.95,
    },
    {
        "attribute": "database",
        "value": "MySQL",
        "valid_from": "2026-12-01",
        "source": "Demo migration report",
        "confidence": 0.85,
    },
)


def load_conflict_demo(store: MemoryStore) -> dict[str, Any]:
    """Load two same-date competing claims without touching user memories.

    The scenario is isolated under its own entity/context and is safe to rerun.
    """
    outcomes = []
    for fact in CONFLICT_DEMO_FACTS:
        outcomes.append(
            store.add(
                CONFLICT_DEMO_ENTITY,
                fact["attribute"],
                fact["value"],
                "demo",
                fact["valid_from"],
                fact["source"],
                fact["confidence"],
            )
        )

    records = sorted(
        [
            memory for memory in store.memories
            if normalize(memory.entity) == normalize(CONFLICT_DEMO_ENTITY)
            and normalize(memory.attribute) == "database"
            and normalize(memory.context) == "demo"
            and memory.value in {"PostgreSQL", "MySQL"}
        ],
        key=lambda memory: (memory.valid_from, memory.value),
    )
    groups = {memory.conflict_group for memory in records if memory.conflict_group}
    return {
        "outcomes": outcomes,
        "records": records,
        "already_loaded": bool(records) and all(
            result["operation"] == "reject" for result in outcomes
        ),
        "conflict_group": next(iter(groups)) if len(groups) == 1 else None,
    }
