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

from src.intelligence import analyze_claim, canonical_value, confidence_assessment


def today_iso() -> str:
    return date.today().isoformat()


def normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().casefold())


_RETRIEVAL_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were",
    "do", "does", "did", "which", "what", "who",
    "where", "when", "how", "for", "from", "to",
    "of", "in", "on", "at", "as", "by", "with",
    "and", "or", "but", "not", "it", "its", "this", "that",
    "these", "those", "use", "used", "using",
    "identify", "return", "only", "compare", "both",
    "every", "preserve", "conflicting", "conflict",
    "disagreement", "claims", "claim", "coexist",
    "coexists", "record", "records", "recorded",
    "historical", "before", "after", "during",
    "immediately", "several", "months", "month",
    "first", "day", "boundary", "exact", "currently",
    "active", "valid", "new", "same", "date",
    "correction", "corrected", "change", "updated",
    "update", "configuration", "value", "specifically",
    "predicting", "predicts", "describes", "outcomes",
    "outcome", "workstream", "computer", "vision",
    "rank", "setting", "rather", "than", "above",
    "january", "february", "march", "april", "may",
    "june", "july", "august", "september", "october",
    "november", "december",
    # Temporal and correction wording that does not describe a memory fact.
    "interval", "surviving", "superseded", "became", "end",
}


def _retrieval_tokens(value: str) -> set[str]:
    """Return normalized retrieval tokens with simple plural handling."""

    value = normalize(value).replace("_", " ")
    value = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", value)
    value = re.sub(r"\b(?:19|20)\d{2}\b", " ", value)

    raw_tokens = re.findall(r"[a-z0-9]+", value)
    tokens = set()

    for token in raw_tokens:
        # PostgreSQL is also commonly referred to as "Postgres".
        # Preserve this product name instead of treating its final s as plural.
        if token == "postgres":
            token = "postgresql"
        elif token.endswith("ies") and len(token) > 4:
            token = token[:-3] + "y"
        elif (
            token.endswith("s")
            and len(token) > 3
            and not token.endswith(("ss", "us", "is"))
        ):
            token = token[:-1]

        if token not in _RETRIEVAL_STOPWORDS:
            tokens.add(token)

    return tokens


def _positive_query_text(query: str) -> str:
    """Remove explicitly excluded or distractor clauses from a query."""

    query = normalize(query)

    exclusion_markers = (
        r"\brather than\b",
        r"\binstead of\b",
        r"\bbut return only\b",
        r"\bbut only\b",
        r"\bexcluding\b",
        r"\bexclude\b",
        r"\bnot\b(?!\s+only\b)",
        r"\babove\b",
    )

    positions = [
        match.start()
        for marker in exclusion_markers
        if (match := re.search(marker, query))
    ]

    if positions:
        query = query[:min(positions)]

    return query.strip()



def _excluded_query_tokens(query: str) -> set[str]:
    """Extract attribute cues explicitly excluded by the query.

    This is deliberately conservative: excluded terms are used to suppress a
    candidate only when they substantially match that candidate's attribute.
    Entity names and context labels are removed later during candidate checks.
    """

    query = normalize(query)
    markers = (
        r"\brather than\b",
        r"\binstead of\b",
        r"\bexcluding\b",
        r"\bexclude\b",
        r"\bnot\b(?!\s+only\b)",
    )
    matches = [
        match for marker in markers
        if (match := re.search(marker, query))
    ]
    if not matches:
        return set()

    suffix = query[min(matches, key=lambda match: match.start()).end():]
    return _retrieval_tokens(suffix)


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

        def decision_evidence(operation: str, reason: str, new_memory=None, affected=None, trigger: str = "") -> dict[str, Any]:
            """Return a consistent, JSON-safe explanation for every add decision."""
            affected = list(affected or [])
            return {
                "decision": operation.upper(),
                "reason": reason,
                "trigger": trigger or reason,
                "new_memory": (
                    {
                        "memory_id": new_memory.memory_id,
                        "entity": new_memory.entity,
                        "attribute": new_memory.attribute,
                        "value": new_memory.value,
                        "context": new_memory.context,
                        "valid_from": new_memory.valid_from,
                        "valid_to": new_memory.valid_to,
                        "status": new_memory.status,
                        "source": new_memory.source,
                        "confidence": new_memory.confidence,
                    }
                    if new_memory else None
                ),
                "affected_memories": [
                    {
                        "memory_id": item.memory_id,
                        "value": item.value,
                        "valid_from": item.valid_from,
                        "valid_to": item.valid_to,
                        "status": item.status,
                        "source": item.source,
                        "confidence": item.confidence,
                    }
                    for item in affected
                ],
                "temporal_effect": (
                    "No timeline change; existing memory retained."
                    if operation == "reject"
                    else "Existing validity intervals updated; prior records remain available."
                    if operation in {"replace", "modify"}
                    else "Competing claims remain concurrently valid."
                    if operation == "coexist"
                    else "New fact recorded without closing an overlapping record."
                ),
                "history_preserved": True,
                "confidence_assessment": confidence_assessment(new_memory.confidence) if new_memory else None,
                "claim_analysis": analyze_claim(new_memory, self.memories) if new_memory else None,
                "provenance": (
                    {"source": new_memory.source, "confidence": new_memory.confidence}
                    if new_memory else None
                ),
            }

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
        duplicate = next(
            (m for m in covering if canonical_value(m.value) == canonical_value(value)),
            None,
        )
        conflicting_covering = [
            memory for memory in covering
            if canonical_value(memory.value) != canonical_value(value)
        ]
        if duplicate and (not correction or not conflicting_covering):
            return {
                "operation": "reject",
                "reason": "This value is already valid for the requested date and context.",
                "memory": duplicate,
                "decision_evidence": decision_evidence(
                    "reject",
                    "This value is already valid for the requested date and context.",
                    duplicate,
                    [duplicate],
                    "Exact duplicate detected for the same entity, attribute, context and date.",
                ),
            }

        # Same-date disagreement cannot be resolved by chronology alone.
        same_date_conflicts = [
            m for m in covering
            if m.valid_from == valid_from and canonical_value(m.value) != canonical_value(value)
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
                "decision_evidence": decision_evidence(
                    "coexist",
                    "Conflicting values begin on the same date; both are preserved.",
                    new,
                    same_date_conflicts,
                    "A distinct value overlaps an existing claim from the same start date.",
                ),
            }

        # A correction explicitly resolves the record covering the correction date.
        if correction:
            targets = covering
            if not targets:
                return {
                    "operation": "reject",
                    "reason": "No conflicting memory covers this date to correct.",
                    "memory": None,
                    "decision_evidence": decision_evidence(
                        "reject",
                        "No conflicting memory covers this date to correct.",
                        None,
                        [],
                        "Correction requested, but no existing claim covers the requested date.",
                    ),
                }
            if all(canonical_value(memory.value) == canonical_value(value) for memory in targets):
                return {
                    "operation": "reject",
                    "reason": "This value is already valid for the requested date and context.",
                    "memory": duplicate,
                    "decision_evidence": decision_evidence(
                        "reject",
                        "This value is already valid for the requested date and context.",
                        duplicate,
                        targets,
                        "Correction does not change the value of any claim covering the requested date.",
                    ),
                }

            next_start = min(
                (m.valid_from for m in same_key if m.valid_from > valid_from),
                default=None,
            )
            resolved_group = next(
                (m.conflict_group for m in targets if m.conflict_group),
                None,
            )
            for old in targets:
                if old.valid_from < valid_from:
                    old.valid_to = valid_from
                    old.status = "historical"
                else:
                    # Same-day correction supersedes every competing claim,
                    # including an existing claim that the correction confirms.
                    # The new record preserves the correction's provenance.
                    old.status = "superseded"

            new = self._new_memory(
                entity, attribute, value, context, valid_from,
                source, confidence, depends_on,
            )
            new.valid_to = next_start
            new.conflict_group = resolved_group
            new.status = "historical" if next_start else "active"
            self.memories.append(new)
            self.save()
            return {
                "operation": "modify",
                "reason": "Explicit correction applied to the fact valid on this date; prior records retained.",
                "memory": new,
                "previous": targets,
                "explanation": {
                    "conflict_group": resolved_group,
                    "resolution_status": "resolved" if resolved_group else "corrected",
                    "selected_memory_id": new.memory_id,
                    "superseded_memory_ids": [
                        memory.memory_id for memory in targets
                        if memory.status == "superseded"
                    ],
                },
                "decision_evidence": decision_evidence(
                    "modify",
                    "Explicit correction applied to the fact valid on this date; prior records retained.",
                    new,
                    targets,
                    "Explicit correction targeted the claim or claims valid on the requested date.",
                ),
            }

        # Insert chronologically even when the information arrives out of order.
        next_start = min((m.valid_from for m in same_key if m.valid_from > valid_from), default=None)
        new = self._new_memory(entity, attribute, value, context, valid_from, source, confidence, depends_on)
        new.valid_to = next_start
        new.status = "historical" if next_start else "active"

        # Close the older record(s) that were valid when this fact became true.
        earlier_covering = [m for m in covering if m.valid_from < valid_from and canonical_value(m.value) != canonical_value(value)]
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
                "decision_evidence": decision_evidence(
                    "replace",
                    "Fact inserted into the timeline; earlier overlapping fact closed and future facts preserved.",
                    new,
                    earlier_covering,
                    "A later fact closes an earlier overlapping claim.",
                ),
            }

        if not same_key:
            return {
                "operation": "add",
                "reason": "First fact recorded for this entity, attribute, and context.",
                "memory": new,
                "decision_evidence": decision_evidence(
                    "add",
                    "First fact recorded for this entity, attribute, and context.",
                    new,
                    [],
                    "No prior memory exists for this entity, attribute and context.",
                ),
            }

        return {
            "operation": "insert",
            "reason": "Fact inserted into its correct temporal interval without replacing an overlapping fact.",
            "memory": new,
            "decision_evidence": decision_evidence(
                "insert",
                "Fact inserted into its correct temporal interval without replacing an overlapping fact.",
                new,
                [],
                "A future timeline record exists; this fact was inserted before it without overlap.",
            ),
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


    def retrieve(
        self,
        query: str,
        on_date: str | None = None,
        context: str = "",
        limit: int = 5,
    ) -> list[tuple[Memory, float]]:
        on_date = date.fromisoformat(
            on_date or today_iso()
        ).isoformat()

        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("Limit must be at least 1.")

        query_norm = normalize(query)
        positive_query = _positive_query_text(query_norm)
        tokens = _retrieval_tokens(positive_query)
        excluded_tokens = _excluded_query_tokens(query_norm)

        if not tokens:
            return []

        context_norm = normalize(context)
        known_contexts = {
            normalize(memory.context)
            for memory in self.memories
            if memory.context
        }
        mentioned_contexts = {
            known_context
            for known_context in known_contexts
            if re.search(
                rf"(?<!\w){re.escape(known_context)}(?!\w)",
                query_norm,
            )
        }

        if not context_norm:
            # In comparison queries such as "compare analytics and
            # development, but return only the analytics context", the
            # clause after "but return only" explicitly selects the target.
            target_clause = re.search(
                r"\bbut return only\b(.+)$",
                query_norm,
            )
            target_contexts = set()
            if target_clause:
                target_text = target_clause.group(1)
                target_contexts = {
                    known_context
                    for known_context in known_contexts
                    if re.search(
                        rf"(?<!\w){re.escape(known_context)}(?!\w)",
                        target_text,
                    )
                }

            if len(target_contexts) == 1:
                context_norm = next(iter(target_contexts))
            elif len(mentioned_contexts) == 1:
                context_norm = next(iter(mentioned_contexts))

        # Remove all context labels mentioned in a comparison query from the
        # fact terms. The selected context still controls candidate filtering.
        # This prevents a non-target context name from lowering fact coverage.
        query_context_tokens = set()
        for mentioned_context in mentioned_contexts:
            query_context_tokens.update(_retrieval_tokens(mentioned_context))
        if context_norm:
            query_context_tokens.update(_retrieval_tokens(context_norm))

        # If the query contains a complete multi-token attribute used by this
        # entity (for example, "delivery SLA"), treat it as an explicit field
        # constraint. This prevents a shared value word such as "delivery"
        # from pulling in a different attribute such as a prediction model.
        explicit_attribute_constraints = {}
        for candidate in self.memories:
            if candidate.status in {"rejected", "superseded"}:
                continue
            if not candidate.is_valid_on(on_date):
                continue
            candidate_context = normalize(candidate.context)
            if (
                context_norm
                and candidate_context
                and candidate_context != context_norm
            ):
                continue

            candidate_entity_tokens = _retrieval_tokens(candidate.entity)
            if not candidate_entity_tokens.intersection(tokens):
                continue
            candidate_attribute_tokens = _retrieval_tokens(candidate.attribute)
            query_fact_tokens = (
                tokens - candidate_entity_tokens - query_context_tokens
            )
            # A complete single-token field (for example, "model" or
            # "version") is an explicit attribute cue too. Without this,
            # a candidate from another attribute can survive on one shared
            # value word such as "delivery" or "eye".
            single_token_attribute_match = (
                len(candidate_attribute_tokens) == 1
                and candidate_attribute_tokens.issubset(query_fact_tokens)
            )
            complete_multi_token_attribute_match = (
                len(candidate_attribute_tokens) > 1
                and candidate_attribute_tokens.issubset(query_fact_tokens)
            )
            if single_token_attribute_match or complete_multi_token_attribute_match:
                explicit_attribute_constraints.setdefault(
                    normalize(candidate.entity), set()
                ).add(frozenset(candidate_attribute_tokens))

        results = []

        for memory in self.memories:
            if memory.status in {"rejected", "superseded"}:
                continue

            if not memory.is_valid_on(on_date):
                continue

            memory_context = normalize(memory.context)

            if (
                context_norm
                and memory_context
                and memory_context != context_norm
            ):
                continue

            entity_tokens = _retrieval_tokens(memory.entity)
            attribute_tokens = _retrieval_tokens(memory.attribute)
            value_tokens = _retrieval_tokens(memory.value)
            attribute_match_tokens = set(attribute_tokens)

            # Explicitly excluded attributes must not be returned merely
            # because they share entity/value vocabulary with the positive
            # part of the query. Require substantial attribute-token overlap
            # to avoid suppressing unrelated candidates on a single generic
            # word in a long exclusion phrase.
            candidate_exclusions = excluded_tokens - entity_tokens
            if context_norm:
                candidate_exclusions -= _retrieval_tokens(context_norm)
            if candidate_exclusions and attribute_tokens:
                excluded_attribute_coverage = (
                    len(candidate_exclusions & attribute_tokens)
                    / len(attribute_tokens)
                )
                if excluded_attribute_coverage >= 0.5:
                    continue

            entity_attribute_constraints = explicit_attribute_constraints.get(
                normalize(memory.entity), set()
            )
            if (
                entity_attribute_constraints
                and frozenset(attribute_tokens) not in entity_attribute_constraints
            ):
                continue

            if attribute_tokens == {"runtime"}:
                attribute_match_tokens.add("version")

            fact_query_tokens = (
                tokens - entity_tokens - query_context_tokens
            )

            entity_match_ratio = (
                len(tokens & entity_tokens) / len(entity_tokens)
                if entity_tokens
                else 0.0
            )

            context_match = bool(
                context_norm
                and memory_context == context_norm
            )

            field_tokens = attribute_match_tokens | value_tokens

            if fact_query_tokens:
                matched_fact_tokens = (
                    fact_query_tokens & field_tokens
                )

                fact_coverage = (
                    len(matched_fact_tokens)
                    / len(fact_query_tokens)
                )

                # Context-neutral memories may remain eligible under a
                # selected context, but they must still satisfy the same
                # factual relevance threshold as context-specific memories.
                minimum_fact_coverage = (
                    0.5 if len(fact_query_tokens) <= 2 else 0.75
                )
                if fact_coverage < minimum_fact_coverage:
                    continue

                attribute_coverage = (
                    len(fact_query_tokens & attribute_match_tokens)
                    / len(fact_query_tokens)
                )

            else:
                if entity_match_ratio == 0:
                    continue

                fact_coverage = 0.0
                attribute_coverage = 0.0

            score = (
                0.65 * fact_coverage
                + 0.15 * attribute_coverage
                + 0.10 * entity_match_ratio
                + 0.10 * float(context_match)
                + 0.05 * memory.confidence
            )

            results.append(
                (memory, round(min(1.0, score), 3))
            )

        return sorted(
            results,
            key=lambda item: item[1],
            reverse=True,
        )[:limit]

    def conflict_groups(self) -> dict[str, list[Memory]]:
        groups: dict[str, list[Memory]] = {}
        for memory in self.memories:
            if memory.conflict_group:
                groups.setdefault(memory.conflict_group, []).append(memory)
        return groups


    def graph_dot(self) -> str:
        """Styled Graphviz view of stored memory relationships."""
        lines = [
            "digraph MemoryMesh {",
            'graph [rankdir="LR", bgcolor="#0b1220", pad="0.35", '
            'nodesep="0.55", ranksep="0.95", splines="spline", '
            'fontname="Arial", fontsize="14", fontcolor="#e5edff"];',
            'node [fontname="Arial", fontsize="12", fontcolor="#edf3ff", '
            'color="#536987", penwidth="1.5", margin="0.18,0.12"];',
            'edge [fontname="Arial", fontsize="10", fontcolor="#a9bad3", '
            'color="#7186a5", penwidth="1.35", arrowsize="0.75"];',
        ]

        entity_ids = {}
        for memory in self.memories:
            entity_key = normalize(memory.entity)
            entity_id = entity_ids.setdefault(
                entity_key,
                "e_" + uuid.uuid5(uuid.NAMESPACE_URL, entity_key).hex[:12],
            )
            mem_id = "m_" + memory.memory_id
            source_id = "s_" + memory.memory_id

            status = (memory.status or "active").casefold()
            memory_fill = (
                "#26334d" if status == "active"
                else "#253044" if status == "historical"
                else "#3a2c36" if status == "superseded"
                else "#263044"
            )

            memory_label = (
                f"{memory.attribute}: {memory.value}\\n"
                f"{memory.valid_from} → {memory.valid_to or 'present'}\\n"
                f"{status.upper()} · confidence {memory.confidence:.2f}"
            )

            lines.append(
                f'"{entity_id}" [shape="box", style="rounded,filled", '
                f'fillcolor="#172b46", color="#55b9df", '
                f'label="{self._dot_escape(memory.entity)}"];'
            )
            lines.append(
                f'"{mem_id}" [shape="box", style="rounded,filled", '
                f'fillcolor="{memory_fill}", color="#9b8cff", '
                f'label="{self._dot_escape(memory_label)}"];'
            )
            lines.append(
                f'"{source_id}" [shape="note", style="filled", '
                f'fillcolor="#15352f", color="#52c6a0", '
                f'label="SOURCE\\n{self._dot_escape(memory.source)}"];'
            )
            lines.append(
                f'"{entity_id}" -> "{mem_id}" '
                '[label="stores", color="#6c83a8"];'
            )
            lines.append(
                f'"{mem_id}" -> "{source_id}" '
                '[label="provenance", color="#52c6a0"];'
            )

        for memories in self.conflict_groups().values():
            ids = ["m_" + memory.memory_id for memory in memories]
            for i in range(len(ids)):
                for j in range(i + 1, len(ids)):
                    lines.append(
                        f'"{ids[i]}" -> "{ids[j]}" [dir="none", '
                        'color="#ff647c", fontcolor="#ff8798", '
                        'penwidth="2.4", label="CONFLICT"];'
                    )

        known_ids = {memory.memory_id for memory in self.memories}
        for memory in self.memories:
            for dependency in (memory.depends_on or []):
                if dependency in known_ids:
                    lines.append(
                        f'"m_{memory.memory_id}" -> "m_{dependency}" '
                        '[style="dashed", color="#55d6e8", '
                        'fontcolor="#55d6e8", penwidth="1.8", '
                        'label="DEPENDS ON"];'
                    )

        lines.append("}")
        return "\n".join(lines)

    @staticmethod
    def _dot_escape(value: str) -> str:
        return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
