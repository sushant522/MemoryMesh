# MemoryMesh judge demonstration (3–5 minutes)

## Before the demo

1. Install dependencies: `python -m pip install -r requirements.txt`.
2. Run `python scripts/verify_release.py`.
3. Start the app: `python -m streamlit run app.py`.
4. Use a clean demo store or retain your existing memories; the built-in scenarios use dedicated demo entities.

## Live sequence

### 1. Explain the problem (30 seconds)

A conventional key-value memory can silently overwrite conflicting facts or lose historical context. MemoryMesh records when a claim was valid, where it came from, how confident the source is, and which other records it depends on.

### 2. Run the complete showcase (60–90 seconds)

Open **Demo / Evaluation** and click **Run complete showcase**.

- Temporal scenario: `MemoryMesh Demo Server` has Python 3.10 from 2025-01-01 and Python 3.12 from 2026-01-01. The earlier record becomes historical; the later record is active.
- Conflict scenario: `MemoryMesh Demo Database` receives PostgreSQL and MySQL claims on the same date from different sources. Both claims coexist and are retrieved; neither is silently discarded.

Clicking the showcase again should not create duplicates.

### 3. Show explainability (45 seconds)

Open **Conflicts & Explainability** and **Memory Intelligence**. Explain the conflict status, provenance, confidence bands and deterministic rule signals. Emphasize that confidence is not a probability and the rules are intentionally explicit.

### 4. Show temporal history and dependencies (30–45 seconds)

Open **Memory Timeline** to inspect validity intervals. Open **Memory Intelligence** to inspect dependency impact. Dependency impact is diagnostic only; the app does not cascade changes automatically.

### 5. Show data safety (30 seconds)

Open **Data & Safety**. Demonstrate JSON export. Explain that restore validates the file and backs up the current store before replacing it. Do not import or display real private records during a public demo.

## Honest close

MemoryMesh demonstrates structured temporal memory, conflict coexistence, provenance and explainable deterministic decisions. It is a prototype, not a production multi-user memory service. A production deployment needs durable managed storage, authentication, access controls and stronger semantic retrieval.
