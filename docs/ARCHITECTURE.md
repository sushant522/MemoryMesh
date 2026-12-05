# MemoryMesh architecture

## Product boundary

MemoryMesh is a deterministic, structured long-term memory prototype. It is not a general-purpose chat-history store and does not claim unrestricted semantic understanding.

## Main components

- `app.py` — Streamlit presentation layer, forms, diagnostics, demonstrations and data-safety controls.
- `src/memory_engine.py` — memory record model, JSON persistence, temporal insertion/correction, conflict grouping and retrieval.
- `src/intelligence.py` — explicit alias normalization, polarity cues, confidence bands, claim comparisons and temporal-overlap diagnostics.
- `src/explainability.py` — human-readable retrieval and conflict evidence.
- `src/timeline.py` — read-only chronological projection of stored records.
- `src/data_management.py` — export, strict import validation, pre-restore backup and safe removal of built-in demo records.
- `src/demo.py` — isolated, repeatable temporal and conflict scenarios.
- `scripts/` — benchmark, environment preflight and consolidated release verification.
- `benchmarks/retrieval_cases.json` — labeled retrieval fixtures and expected outcomes.

## Data flow

1. The user submits a structured entity, attribute, value, context, date, source, confidence and optional dependencies.
2. `MemoryStore.add` compares the claim with relevant records and returns an explicit decision and evidence.
3. The engine updates temporal validity and conflict metadata while retaining historical records.
4. The store persists JSON using a temporary file and atomic replacement.
5. Retrieval applies entity/attribute/context/date compatibility and lexical ranking; evidence explains the matching fields.
6. The intelligence and timeline views derive read-only diagnostics from stored records.

## Persistence and safety

The default store is `data/memories.json`. It is local JSON persistence, suitable for a single-user demonstration. It is not a transactional multi-user database. Export files may contain sensitive facts. Restore validates all records and dependencies before replacing the store, and backs up the existing file first.

## Decision model and limitations

Decisions are rule-based. Alias handling covers an explicit vocabulary, not arbitrary synonyms. Confidence is a user-provided evidence score, not a calibrated probability. Retrieval is lexical, not embedding-based semantic search. Temporal intervals use half-open boundaries: `valid_from <= date < valid_to`. Same-date competing claims can coexist and remain unresolved until a later correction or replacement changes their intervals.
