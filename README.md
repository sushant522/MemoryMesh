# MemoryMesh
### Conflict-Aware Long-Term AI Memory

## 🚀 Live Demo

**[Open MemoryMesh Live Application](https://sushant522-memorymesh.streamlit.app/)**

Try the deployed application and explore temporal memory, conflict management, context-aware retrieval, and memory relationships.

---

**MemoryMesh is a deterministic memory system that tracks how facts change over time, preserves competing claims, and explains every memory decision.**

Most simple memory stores keep the latest value or append facts without understanding their relationship. That can erase useful history or hide disagreements. MemoryMesh treats each fact as a structured, time-bounded record—with its source, context, confidence signal, and dependencies—then applies explicit rules to decide how a new claim should affect existing memory.

> **Core idea:** Don't just store what is known. Track *when it was true, where it came from, what conflicts with it, and why the system made a decision.*

---

## At a glance

| | |
|---|---|
| **Project type** | Hackathon MVP / research prototype |
| **Interface** | Streamlit |
| **Core language** | Python |
| **Storage** | Local JSON file |
| **Decision approach** | Deterministic, rule-based |
| **Evaluation** | Unit tests + curated retrieval benchmark |
| **Deployment target** | Streamlit Community Cloud |

## The problem

Long-term AI memory is not just a matter of saving facts. Information can be updated, corrected, discovered late, or reported differently by different sources.

A basic key-value store can overwrite an older value and lose its history. An append-only store can retain everything but leave users unsure which claims overlap, disagree, or remain valid.

MemoryMesh addresses this by treating memory as a **timeline of claims with evidence and relationships**, rather than a single mutable value.

## What MemoryMesh does

- **Tracks temporal validity** — keeps earlier facts as history when a later fact replaces them.
- **Preserves disagreements** — allows distinct claims for the same time period to coexist instead of silently choosing one.
- **Records provenance** — stores the source associated with each claim.
- **Carries confidence signals** — records a user-supplied confidence score and displays it as a heuristic signal, not a probability.
- **Maintains dependencies** — validates references between memories and provides read-only dependency-impact diagnostics.
- **Explains decisions** — shows the operation, reason, affected records, temporal effect, and structured evidence.
- **Retrieves with context and time** — filters against entity, attribute, context, and temporal validity, then ranks using lightweight lexical matching.
- **Visualizes memory** — provides a graph view, conflict analysis, and a chronological timeline.
- **Protects user data** — supports JSON export, validated restore, and a pre-restore backup.

## How the decision model works

When a new claim is submitted, MemoryMesh compares it with relevant stored claims and returns an explicit operation.

| Operation | Meaning |
|---|---|
| `ADD` | Store a new claim when no relevant existing claim blocks it. |
| `REPLACE` | A later claim supersedes the active value while preserving the earlier record as history. |
| `COEXIST` | Preserve a distinct claim that overlaps in time with another claim; the disagreement remains visible. |
| `MODIFY` | Apply an explicit correction to the record valid on the correction date, while retaining the ledger history. |
| `INSERT` | Insert a backdated fact into the timeline and bound its validity by the next known event. |
| `REJECT` | Decline a duplicate or a claim that does not satisfy the engine's rules. |

The engine does not resolve every disagreement by guessing which source is correct. In particular, **confidence does not automatically override chronology or choose a winner between same-date competing claims**.

### Example 1 — A fact changes over time

| Claim | Validity | Result |
|---|---|---|
| Server X runs Python 3.10 | From 2025-01-01 | Historical after replacement |
| Server X runs Python 3.12 | From 2026-01-01 | Active |

Expected decision sequence: `ADD → REPLACE`.

The earlier claim remains available for historical questions; it is not erased.

### Example 2 — Two sources disagree

| Source | Claim | Validity |
|---|---|---|
| Infrastructure inventory | PostgreSQL | From 2026-12-01 |
| Migration report | MySQL | From 2026-12-01 |

Expected decision sequence: `ADD → COEXIST`.

Both claims are retained and identified as an unresolved conflict. Retrieval can return both claims with their provenance rather than silently discarding one.

---

## Key capabilities

### Temporal memory
- Chronological insertion, including facts discovered out of order.
- Validity intervals and active/historical status.
- Explicit corrections with history retained.
- Half-open interval semantics: `valid_from <= date < valid_to`.

### Conflict and explainability
- Conflict groups for overlapping distinct claims.
- Distinction between unresolved overlap and historical/non-overlapping claims.
- Decision evidence for ingestion outcomes.
- Retrieval evidence showing literal field/token matches.

### Memory intelligence
- A deliberately small, explicit alias vocabulary (for example, Postgres/PostgreSQL and K8s/Kubernetes).
- Basic polarity-conflict cues, such as “enabled” versus “not enabled”.
- Confidence bands based on user-supplied scores.
- Direct and transitive dependency-impact diagnostics.

### Data safety
- JSON export of the current store.
- Strict validation before restoring an export.
- Automatic backup of the existing store before a valid restore replaces it.
- Demo reset limited to built-in demo records, with dependency safety checks.

---

## Judge walkthrough (3–5 minutes)

A repeatable demonstration dataset is automatically loaded when a fresh, empty workspace starts. It contains **12 built-in demonstration records**: the temporal server scenario, the same-date database disagreement, and eight additional server/database facts. Existing non-empty user data is not replaced.

1. Open **Demo / Evaluation** and choose **Run complete showcase**.
2. Show the temporal result: `ADD → REPLACE`. Python 3.10 becomes historical; Python 3.12 is active from 2026-01-01.
3. Show the conflict result: `ADD → COEXIST`. PostgreSQL and MySQL remain present as competing claims.
4. Run the showcase again. The isolated showcase uses fresh temporary stores, so the same decisions can be demonstrated repeatedly without changing the user's persistent records.
5. Open **Conflicts & Explainability** and **Memory Intelligence** to show provenance, confidence signals, conflict status, and decision evidence.
6. Open **Memory Timeline** to inspect historical validity intervals.
7. Open **Data & Safety** and show JSON export and the validated restore workflow.

**Demo safety:** use the built-in demo data for public presentations. Do not display private or sensitive user records.

---

## Retrieval benchmark

Run the benchmark from the repository root:

```powershell
python scripts/run_retrieval_benchmark.py
```

The benchmark uses a temporary JSON-backed store and does not read or modify `data/memories.json`.

The curated benchmark currently contains **22 memory fixtures and 71 labeled queries** across six scenarios, including 16 explicitly labeled hard-negative candidates.

Latest local run:

| Metric | Result |
|---|---:|
| Recall@5 | 1.0000 |
| Mean Reciprocal Rank (MRR) | 1.0000 |
| Top-1 accuracy | 1.0000 |
| No-answer checks | 10/10 passed |
| Hard-negative candidates retrieved | 0/16 |
| Case-sensitivity checks | 71/71 passed |

These results describe performance on this **small, curated in-project benchmark only**. They are not an independent evaluation, a production-scale result, or a guarantee of general retrieval quality. The benchmark should be expanded with independently authored ambiguous and adversarial examples.

---

## Technology and project structure

**Stack:** Python · Streamlit · Pandas · Graphviz · JSON · `unittest`

```text
MemoryMesh/
├── app.py                         # Streamlit application and user interface
├── src/
│   ├── memory_engine.py           # Memory records, temporal rules, conflicts, retrieval
│   ├── intelligence.py             # Deterministic claim and dependency diagnostics
│   ├── explainability.py           # Decision and retrieval evidence
│   ├── timeline.py                 # Read-only chronological view
│   ├── data_management.py         # JSON validation, export, restore and backup
│   └── demo.py                    # Built-in dataset and repeatable demo scenarios
├── tests/                          # Unit and regression tests
├── benchmarks/
│   └── retrieval_cases.json        # Labeled retrieval benchmark fixtures
├── scripts/
│   ├── run_retrieval_benchmark.py  # Benchmark runner
│   ├── preflight.py                # Environment and local-data checks
│   └── verify_release.py           # Combined release verification
├── reports/
│   └── retrieval_benchmark_report.json
├── docs/
│   ├── ARCHITECTURE.md
│   ├── JUDGE_DEMO.md
│   └── RELEASE_CHECKLIST.md
├── requirements.txt
├── packages.txt
└── .streamlit/config.toml
```

---

## Run locally (Windows)

### 1. Create and activate a virtual environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, call the environment's Python directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

### 2. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 3. Start MemoryMesh

```powershell
python -m streamlit run app.py
```

Streamlit prints the local URL in the terminal (normally `http://localhost:8501`).

## Run tests and release checks

Run the unit tests:

```powershell
python -m unittest discover -s tests -v
```

Run the complete release verification:

```powershell
python scripts/verify_release.py
```

The release runner executes:
1. Unit tests.
2. Retrieval benchmark.
3. Environment preflight.

The preflight checks the supported Python runtime, required packages, Graphviz executable, Python source compilation, and validity of the local memory store. Its persistent-store validation is read-only.

---

## Deployment and storage

MemoryMesh includes configuration for **Streamlit Community Cloud**:

1. Push the project to GitHub.
2. Create a Streamlit Community Cloud app from the repository.
3. Select `app.py` as the entry point.
4. Keep `requirements.txt`, `packages.txt`, and `.streamlit/config.toml` in the repository.

### Important storage limitation

The application stores records in the local JSON file `data/memories.json`. Streamlit Community Cloud's local filesystem is **not a durable database**; user-created changes may be lost when the app container restarts or is rebuilt.

The built-in dataset makes the judge walkthrough reproducible when the app starts with an empty store. Users can still add memories manually and export or restore JSON backups. Keep exported backups private. This project does not claim durable cloud persistence for arbitrary user-created records.

For production or multi-user use, the storage layer should be replaced with managed persistent storage and the application should add authentication and authorization.

---

## Scope and honest limitations

MemoryMesh is a **deterministic, structured long-term memory prototype**, not a general-purpose conversational memory system or an autonomous reasoning model.

- Ingestion decisions are rule-based and depend on explicit structured fields.
- Alias handling covers a small, explicit vocabulary; it does not understand arbitrary synonyms.
- Polarity handling is limited and is not general natural-language negation.
- Retrieval uses lexical matching and ranking, not embeddings or unrestricted semantic search.
- Confidence is supplied by the user as an evidence score; it is not a calibrated probability.
- Dependency impact is diagnostic and read-only; changes are not automatically cascaded.
- Same-date competing claims can remain unresolved until an explicit correction or later event changes their validity.
- Local JSON storage is intended for a single-user demonstration, not concurrent multi-user production workloads.

These boundaries are intentional: MemoryMesh prioritizes inspectable rules, retained history, and explainable outcomes over unsupported claims of general AI understanding.

## Project status

MemoryMesh is a hackathon MVP with automated unit tests, a curated retrieval benchmark, local release preflight, and a repeatable browser demonstration. Automated checks and local browser smoke tests do not replace a separate hosted-deployment verification.
