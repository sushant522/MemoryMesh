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



BUILTIN_EXTRA_FACTS = (
    {
        "entity": TEMPORAL_DEMO_ENTITY,
        "attribute": "operating_system",
        "value": "Ubuntu 24.04 LTS",
        "source": "MemoryMesh built-in demo dataset",
        "confidence": 0.94,
    },
    {
        "entity": TEMPORAL_DEMO_ENTITY,
        "attribute": "region",
        "value": "ap-south-1",
        "source": "MemoryMesh built-in demo dataset",
        "confidence": 0.91,
    },
    {
        "entity": TEMPORAL_DEMO_ENTITY,
        "attribute": "deployment_platform",
        "value": "Kubernetes",
        "source": "MemoryMesh built-in demo dataset",
        "confidence": 0.93,
    },
    {
        "entity": TEMPORAL_DEMO_ENTITY,
        "attribute": "monitoring",
        "value": "Prometheus",
        "source": "MemoryMesh built-in demo dataset",
        "confidence": 0.90,
    },
    {
        "entity": TEMPORAL_DEMO_ENTITY,
        "attribute": "owner",
        "value": "Platform Engineering",
        "source": "MemoryMesh built-in demo dataset",
        "confidence": 0.88,
    },
    {
        "entity": CONFLICT_DEMO_ENTITY,
        "attribute": "backup_frequency",
        "value": "Daily",
        "source": "MemoryMesh built-in demo dataset",
        "confidence": 0.96,
    },
    {
        "entity": CONFLICT_DEMO_ENTITY,
        "attribute": "encryption",
        "value": "AES-256 at rest",
        "source": "MemoryMesh built-in demo dataset",
        "confidence": 0.92,
    },
    {
        "entity": CONFLICT_DEMO_ENTITY,
        "attribute": "port",
        "value": "5432",
        "source": "MemoryMesh built-in demo dataset",
        "confidence": 0.97,
    },
)


def load_builtin_demo_dataset(store: MemoryStore) -> dict[str, Any]:
    """Load a reproducible 12-record demo dataset without replacing user data.

    The four core records are created by the dedicated temporal and conflict
    scenarios. Eight additional independent facts make the default workspace
    useful immediately. Repeated calls are safe because MemoryStore rejects
    exact duplicates.
    """
    temporal = load_temporal_demo(store)
    conflict = load_conflict_demo(store)
    extra_outcomes = []

    for fact in BUILTIN_EXTRA_FACTS:
        extra_outcomes.append(
            store.add(
                fact["entity"],
                fact["attribute"],
                fact["value"],
                "demo",
                "2026-12-01",
                fact["source"],
                fact["confidence"],
            )
        )

    records = [
        memory for memory in store.memories
        if memory.context.casefold() == "demo"
        and memory.entity.casefold() in {
            TEMPORAL_DEMO_ENTITY.casefold(),
            CONFLICT_DEMO_ENTITY.casefold(),
        }
    ]
    return {
        "records": records,
        "count": len(records),
        "temporal": temporal,
        "conflict": conflict,
        "extra_outcomes": extra_outcomes,
        "already_loaded": (
            temporal["already_loaded"]
            and conflict["already_loaded"]
            and all(item["operation"] == "reject" for item in extra_outcomes)
        ),
    }
