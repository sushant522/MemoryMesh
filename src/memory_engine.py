from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
import json
import math
import os
import re
import tempfile
import uuid


def today_iso() -> str:
    return date.today().isoformat()


def normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().casefold())


@dataclass
class Memory:
    memory_id: str
    entity: str
    attribute: str
    value: str
    context: str
    valid_from: str
    valid_to: str | None
    source: str
    confidence: float
    created_at: str
    status: str = "active"
    conflict_group: str | None = None
    depends_on: list[str] | None = None

    def is_valid_on(self, on_date: str) -> bool:
        return self.valid_from <= on_date and (
            self.valid_to is None or on_date < self.valid_to
        )


class MemoryStore:
    """JSON-backed memory store; suitable for a small demo and easy to inspect."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self.memories: list[Memory] = []
        if self.path and self.path.exists():
            self.load()

    def load(self) -> None:
        if not self.path:
            return
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.memories = [Memory(**item) for item in raw]

    def save(self) -> None:
        if not self.path:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(memory) for memory in self.memories]
        serialized = json.dumps(payload, indent=2, ensure_ascii=False)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f".{self.path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temp_path = Path(temporary.name)
                temporary.write(serialized)
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temp_path, self.path)
        finally:
            if temp_path and temp_path.exists():
                temp_path.unlink()

    def add(
        self,
        entity: str,
        attribute: str,
        value: str,
        context: str = "",
        valid_from: str | None = None,
        source: str = "User input",
        confidence: float = 0.8,
        correction: bool = False,
        depends_on: list[str] | None = None,
    ) -> dict[str, Any]:
        entity, attribute, value = entity.strip(), attribute.strip(), value.strip()
        context, source = context.strip(), source.strip() or "Unspecified source"
        valid_from = date.fromisoformat(valid_from or today_iso()).isoformat()

        if not entity or not attribute or not value:
            raise ValueError("Entity, attribute, and value are required.")
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not math.isfinite(confidence)
            or not 0 <= confidence <= 1
        ):
            raise ValueError("Confidence must be a finite number between 0 and 1.")
        if depends_on:
            known_ids = {m.memory_id for m in self.memories}
            missing = [item for item in depends_on if item not in known_ids]
            if missing:
                raise ValueError(f"Unknown dependency memory ID(s): {', '.join(missing)}")

        same_key = [
            m for m in self.memories
            if normalize(m.entity) == normalize(entity)
            and normalize(m.attribute) == normalize(attribute)
            and normalize(m.context) == normalize(context)
            and m.status not in {"rejected", "superseded"}
        ]

        def covers(memory: Memory, day: str) -> bool:
            return memory.valid_from <= day and (memory.valid_to is None or day < memory.valid_to)

        covering = [m for m in same_key if covers(m, valid_from)]
        duplicate = next((m for m in covering if normalize(m.value) == normalize(value)), None)
        if duplicate:
            return {"operation": "reject", "reason": "This value is already valid for the requested date and context.", "memory": duplicate}

        # Same-date disagreement cannot be resolved by chronology alone.
        same_date_conflicts = [
            m for m in covering
            if m.valid_from == valid_from and normalize(m.value) != normalize(value)
        ]
        if same_date_conflicts and not correction:
            group = next((m.conflict_group for m in same_date_conflicts if m.conflict_group), None) or str(uuid.uuid4())[:8]
            for old in same_date_conflicts:
                old.conflict_group = group
            next_start = min((m.valid_from for m in same_key if m.valid_from > valid_from), default=None)
            new = self._new_memory(entity, attribute, value, context, valid_from, source, confidence, depends_on)
            new.valid_to = next_start
            new.status = "historical" if next_start else "active"
            new.conflict_group = group
            self.memories.append(new)

            # Build a structured explanation from the claims in this conflict group.
            # Include the newly added claim and all existing claims sharing the group.
            group_claims = [
                memory for memory in self.memories
                if memory.conflict_group == group
                and memory.status not in {"rejected", "superseded"}
                and memory.is_valid_on(valid_from)
            ]
            claims = [
                {
                    "memory_id": memory.memory_id,
                    "value": memory.value,
                    "source": memory.source,
                    "confidence": memory.confidence,
                    "valid_from": memory.valid_from,
                    "valid_to": memory.valid_to,
                }
                for memory in sorted(
                    group_claims,
                    key=lambda item: (item.valid_from, item.created_at, item.memory_id),
                )
            ]
            explanation = {
                "conflict_type": "same_date_disagreement",
                "conflict_group": group,
                "claim_count": len(claims),
                "claims": claims,
                "resolution_status": "unresolved",
            }

            self.save()
            return {
                "operation": "coexist",
                "reason": "Conflicting values begin on the same date; both are preserved.",
                "memory": new,
                "conflicts": same_date_conflicts,
                "explanation": explanation,
            }

        # A correction explicitly resolves the record covering the correction date.
        if correction:
            targets = [m for m in covering if normalize(m.value) != normalize(value)]
            if not targets:
                return {"operation": "reject", "reason": "No conflicting memory covers this date to correct.", "memory": None}
            next_start = min((m.valid_from for m in same_key if m.valid_from > valid_from), default=None)
            resolved_group = next((m.conflict_group for m in targets if m.conflict_group), None)
            for old in targets:
                if old.valid_from < valid_from:
                    old.valid_to = valid_from
                    old.status = "historical"
                else:
                    # Same-day correction supersedes the claim; it remains in the
                    # ledger but is no longer a valid fact for retrieval.
                    old.status = "superseded"
            new = self._new_memory(entity, attribute, value, context, valid_from, source, confidence, depends_on)
            new.valid_to = next_start
            new.conflict_group = resolved_group
            new.status = "historical" if next_start else "active"
            self.memories.append(new)
            self.save()
            return {"operation": "modify", "reason": "Explicit correction applied to the fact valid on this date; prior record retained.", "memory": new, "previous": targets}

        # Insert chronologically even when the information arrives out of order.
        next_start = min((m.valid_from for m in same_key if m.valid_from > valid_from), default=None)
        new = self._new_memory(entity, attribute, value, context, valid_from, source, confidence, depends_on)
        new.valid_to = next_start
        new.status = "historical" if next_start else "active"

        # Close the older record(s) that were valid when this fact became true.
        earlier_covering = [m for m in covering if m.valid_from < valid_from and normalize(m.value) != normalize(value)]
        for old in earlier_covering:
            old.valid_to = valid_from
            old.status = "historical"

        # A fact with an earlier start date must not erase a later fact. Its interval
        # ends at the next known event, which may have arrived before it.
        self.memories.append(new)
        self.save()
        if earlier_covering:
            return {
                "operation": "replace",
                "reason": "Fact inserted into the timeline; earlier overlapping fact closed and future facts preserved.",
                "memory": new,
                "previous": earlier_covering,
            }

        if not same_key:
            return {
                "operation": "add",
                "reason": "First fact recorded for this entity, attribute, and context.",
                "memory": new,
            }

        return {
            "operation": "insert",
            "reason": "Fact inserted into its correct temporal interval without replacing an overlapping fact.",
            "memory": new,
        }

    def _new_memory(self, entity, attribute, value, context, valid_from, source, confidence, depends_on):
        return Memory(
            memory_id=str(uuid.uuid4())[:8],
            entity=entity,
            attribute=attribute,
            value=value,
            context=context,
            valid_from=valid_from,
            valid_to=None,
            source=source,
            confidence=float(confidence),
            created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            status="active",
            depends_on=depends_on or [],
        )

    def retrieve(self, query: str, on_date: str | None = None, context: str = "", limit: int = 5) -> list[tuple[Memory, float]]:
        on_date = date.fromisoformat(on_date or today_iso()).isoformat()
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("Limit must be at least 1.")
        query_norm = normalize(query)
        tokens = set(re.findall(r"[a-zA-Z0-9_.+-]+", query_norm))
        if not tokens:
            return []
        context_norm = normalize(context)

        # Infer context from the query only when the caller
        # has not supplied one explicitly.
        if not context_norm:
            known_contexts = {
                normalize(memory.context)
                for memory in self.memories
                if memory.context
            }

            query_contexts = {
                known_context
                for known_context in known_contexts
                if re.search(
                    rf"(?<!\w){re.escape(known_context)}(?!\w)",
                    query_norm,
                )
            }

            # Infer only when exactly one context is mentioned.
            # Multiple context labels may indicate a comparison.
            if len(query_contexts) == 1:
                context_norm = next(iter(query_contexts))

        results = []
        for memory in self.memories:
            if memory.status in {"rejected", "superseded"}:
                continue
            if not memory.is_valid_on(on_date):
                continue
            memory_context = normalize(memory.context)
            # A requested context excludes memories explicitly tied to another
            # context, while allowing context-neutral facts as general knowledge.
            if context_norm and memory_context and memory_context != context_norm:
                continue
            fields = [memory.entity, memory.attribute, memory.value, memory.context]
            field_tokens = set(re.findall(r"[a-zA-Z0-9_.+-]+", normalize(" ".join(fields))))
            matched_tokens = tokens & field_tokens
            if not matched_tokens:
                continue
            overlap = len(matched_tokens) / len(tokens)
            entity_match = 1.0 if normalize(memory.entity) in query_norm else 0.0
            context_match = 0.2 if context_norm and memory_context == context_norm else 0.0
            score = min(1.0, 0.65 * overlap + 0.25 * entity_match + context_match + 0.1 * memory.confidence)
            if score > 0:
                results.append((memory, round(score, 3)))
        return sorted(results, key=lambda item: item[1], reverse=True)[:limit]

    def conflict_groups(self) -> dict[str, list[Memory]]:
        groups: dict[str, list[Memory]] = {}
        for memory in self.memories:
            if memory.conflict_group:
                groups.setdefault(memory.conflict_group, []).append(memory)
        return groups

    def graph_dot(self) -> str:
        lines = ["digraph MemoryMesh {", 'rankdir="LR";', 'node [shape=box, style="rounded"];']
        entities = {}
        for memory in self.memories:
            entity_id = "e_" + re.sub(r"[^a-zA-Z0-9]", "_", normalize(memory.entity))
            entities.setdefault(entity_id, memory.entity)
            mem_id = "m_" + memory.memory_id
            label = f"{memory.attribute}: {memory.value}\\n[{memory.valid_from} to {memory.valid_to or 'current'}]"
            lines.append(f'"{mem_id}" [label="{self._dot_escape(label)}"];')
            lines.append(f'"{entity_id}" [shape=ellipse, label="{self._dot_escape(memory.entity)}"];')
            lines.append(f'"{entity_id}" -> "{mem_id}" [label="has memory"];')
            source_id = "s_" + memory.memory_id
            lines.append(f'"{source_id}" [shape=note, label="Source: {self._dot_escape(memory.source)}"];')
            lines.append(f'"{mem_id}" -> "{source_id}" [label="provenance"];')
        for group, memories in self.conflict_groups().items():
            ids = ["m_" + m.memory_id for m in memories]
            for i in range(len(ids)):
                for j in range(i + 1, len(ids)):
                    lines.append(f'"{ids[i]}" -> "{ids[j]}" [dir=none, color=red, label="conflict"];')
        known_ids = {m.memory_id for m in self.memories}
        for memory in self.memories:
            for dependency in (memory.depends_on or []):
                if dependency in known_ids:
                    lines.append(f'"m_{memory.memory_id}" -> "m_{dependency}" [style=dashed, label="depends on"];')
        lines.append("}")
        return "\n".join(lines)

    @staticmethod
    def _dot_escape(value: str) -> str:
        return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
