"""Safe JSON export, validation, backup and restore helpers for MemoryMesh."""
from __future__ import annotations

from dataclasses import asdict
from datetime import date
import json
import math
import os
from pathlib import Path
import tempfile
from typing import Any

from src.memory_engine import Memory


REQUIRED_FIELDS = {
    "memory_id", "entity", "attribute", "value", "context", "valid_from",
    "valid_to", "source", "confidence", "created_at", "status",
    "conflict_group", "depends_on",
}
ALLOWED_STATUS = {"active", "historical", "superseded"}


class MemoryImportError(ValueError):
    """Raised when an import file is malformed or unsafe to restore."""


def validate_memory_payload(payload: Any) -> list[Memory]:
    """Validate a complete MemoryMesh JSON export without mutating a store."""
    if not isinstance(payload, list):
        raise MemoryImportError("The JSON root must be a list of memory records.")

    memories: list[Memory] = []
    seen: set[str] = set()
    for index, item in enumerate(payload, start=1):
        if not isinstance(item, dict):
            raise MemoryImportError(f"Record {index} must be a JSON object.")
        missing = REQUIRED_FIELDS - item.keys()
        unknown = item.keys() - REQUIRED_FIELDS
        if missing:
            raise MemoryImportError(f"Record {index} is missing fields: {sorted(missing)}.")
        if unknown:
            raise MemoryImportError(f"Record {index} has unsupported fields: {sorted(unknown)}.")

        for field in ("memory_id", "entity", "attribute", "value", "context", "source", "created_at", "status"):
            if not isinstance(item[field], str):
                raise MemoryImportError(f"Record {index}: {field} must be a string.")
        if not item["memory_id"].strip():
            raise MemoryImportError(f"Record {index}: memory_id cannot be empty.")
        if item["memory_id"] in seen:
            raise MemoryImportError(f"Record {index}: duplicate memory IDs are not allowed.")
        seen.add(item["memory_id"])
        if not all(item[field].strip() for field in ("entity", "attribute", "value", "source")):
            raise MemoryImportError(f"Record {index}: entity, attribute, value and source cannot be empty.")

        if isinstance(item["confidence"], bool) or not isinstance(item["confidence"], (int, float)):
            raise MemoryImportError(f"Record {index}: confidence must be a number from 0 to 1.")
        if not math.isfinite(item["confidence"]) or not 0 <= item["confidence"] <= 1:
            raise MemoryImportError(f"Record {index}: confidence must be a finite number from 0 to 1.")

        try:
            valid_from = date.fromisoformat(item["valid_from"]).isoformat()
            valid_to = date.fromisoformat(item["valid_to"]).isoformat() if item["valid_to"] is not None else None
            date.fromisoformat(item["created_at"][:10])
        except (TypeError, ValueError):
            raise MemoryImportError(f"Record {index}: invalid date field.") from None
        if valid_to is not None and valid_to <= valid_from:
            raise MemoryImportError(f"Record {index}: valid_to must be later than valid_from.")
        if item["status"] not in ALLOWED_STATUS:
            raise MemoryImportError(f"Record {index}: unsupported status {item['status']!r}.")
        if item["conflict_group"] is not None and not isinstance(item["conflict_group"], str):
            raise MemoryImportError(f"Record {index}: conflict_group must be a string or null.")
        dependencies = item["depends_on"]
        if dependencies is not None and (
            not isinstance(dependencies, list)
            or any(not isinstance(dep, str) or not dep.strip() for dep in dependencies)
            or len(dependencies) != len(set(dependencies))
        ):
            raise MemoryImportError(f"Record {index}: depends_on must be a unique list of memory IDs or null.")

        normalized = dict(item)
        normalized["valid_from"] = valid_from
        normalized["valid_to"] = valid_to
        normalized["confidence"] = float(item["confidence"])
        try:
            memories.append(Memory(**normalized))
        except (TypeError, ValueError) as exc:
            raise MemoryImportError(f"Record {index}: invalid memory record ({exc}).") from exc

    known_ids = {memory.memory_id for memory in memories}
    dependency_map = {memory.memory_id: set(memory.depends_on or []) for memory in memories}
    for memory in memories:
        unknown_dependencies = dependency_map[memory.memory_id] - known_ids
        if unknown_dependencies:
            raise MemoryImportError(
                f"Memory {memory.memory_id} references unknown dependencies: {sorted(unknown_dependencies)}."
            )
        if memory.memory_id in dependency_map[memory.memory_id]:
            raise MemoryImportError(f"Memory {memory.memory_id} cannot depend on itself.")

    # Reject cycles so imported dependency graphs remain traversable and interpretable.
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(memory_id: str) -> None:
        if memory_id in visiting:
            raise MemoryImportError("Dependency cycle detected in imported memory records.")
        if memory_id in visited:
            return
        visiting.add(memory_id)
        for dependency_id in dependency_map[memory_id]:
            visit(dependency_id)
        visiting.remove(memory_id)
        visited.add(memory_id)

    for memory_id in dependency_map:
        visit(memory_id)
    return memories


def export_memories(memories: list[Memory]) -> bytes:
    """Return a UTF-8 JSON export in the native MemoryMesh record format."""
    return json.dumps(
        [asdict(memory) for memory in memories],
        indent=2,
        ensure_ascii=False,
    ).encode("utf-8")


def _atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=path.parent, prefix=f".{path.name}.",
            suffix=".tmp", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


def restore_memories(path: str | Path, payload: Any) -> tuple[int, Path | None]:
    """Validate first, back up existing bytes, then atomically replace the store."""
    target = Path(path)
    memories = validate_memory_payload(payload)
    backup_path: Path | None = None
    if target.exists():
        backup_path = target.with_name(f"{target.name}.backup")
        # Preserve the previous backup too; never overwrite the only recovery copy.
        if backup_path.exists():
            backup_path = target.with_name(f"{target.name}.{date.today().isoformat()}.backup")
            suffix = 1
            while backup_path.exists():
                backup_path = target.with_name(
                    f"{target.name}.{date.today().isoformat()}.{suffix}.backup"
                )
                suffix += 1
        _atomic_write(backup_path, target.read_bytes())
    _atomic_write(
        target,
        json.dumps([asdict(memory) for memory in memories], indent=2, ensure_ascii=False).encode("utf-8"),
    )
    return len(memories), backup_path


def remove_demo_memories(store: Any) -> int:
    """Remove only isolated demo-context records; reject if real records depend on them."""
    demo_entities = {"memorymesh demo server", "memorymesh demo database"}
    demo_ids = {
        m.memory_id for m in store.memories
        if m.context.casefold() == "demo" and m.entity.casefold() in demo_entities
    }
    if not demo_ids:
        return 0
    dependents = [
        m.memory_id for m in store.memories
        if m.memory_id not in demo_ids and demo_ids.intersection(m.depends_on or [])
    ]
    if dependents:
        raise MemoryImportError(
            "Demo records are referenced by non-demo memories; reset was cancelled. "
            f"Dependent memory IDs: {', '.join(dependents)}."
        )
    before = len(store.memories)
    store.memories = [m for m in store.memories if m.memory_id not in demo_ids]
    store.save()
    return before - len(store.memories)
