# MemoryMesh — Conflict-Aware Long-Term AI Memory

A focused hackathon MVP that demonstrates structured memory ingestion, temporal validity,
provenance, confidence, conflict handling, memory graph visualization, and context-aware retrieval.

## Run locally (Windows)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

If PowerShell blocks activation, use:
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Test the memory engine

```powershell
python -m unittest discover -s tests -v
```

## MVP scope
- Facts are stored as structured records, not unstructured chat history.
- A new fact is compared with memories sharing entity, attribute, and context.
- Facts are inserted chronologically even when they are discovered out of order; a backdated fact ends at the next known event.
- Later conflicting facts close the earlier fact's validity interval and preserve it as history.
- Same-time conflicting facts coexist and are marked as conflicts.
- Exact duplicates are rejected.
- Explicit corrections update the record covering the correction date while preserving historical and future facts; same-day corrected claims are retained as superseded ledger entries.
- Dates are canonicalized before interval comparisons, including valid ISO date variants.
- JSON writes use a temporary file and atomic replacement to reduce the risk of corrupting the store during a write.
- Dependency references are validated against stored memory IDs.
- Retrieval ranks memories using entity/attribute/context and temporal validity; unrelated queries return no results rather than receiving a confidence-only score.
- A simple graph view shows entity-to-memory and memory-to-source relationships.

## Known limitations (intentional for MVP)
- Temporal logic is still a deterministic MVP: same-date conflicts are flagged rather than automatically resolved, and corrections require an existing fact covering the requested date.
- The UI has not yet been verified in a running browser session in this environment.
- Extraction is structured/manual in this first version; no LLM is required for core correctness.
- Conflict rules are deterministic and narrow. This is a transparent baseline, not general reasoning.
- Confidence is a supplied evidence score (0–1), not a calibrated probability.
- Retrieval uses lightweight lexical matching.
- Graph is a readable graphviz visualization rather than a graph database.

## Demo scenario
1. Add: Server A / runtime / Python 3.10 / valid from 2025-01-01.
2. Add: Server A / runtime / Python 3.12 / valid from 2026-01-01.
3. Query: "Server A runtime current" and observe Python 3.12.
4. Query historical date 2025-06-01 and observe Python 3.10.
5. Add a conflicting fact with the same validity date to demonstrate coexistence and conflict flags.
