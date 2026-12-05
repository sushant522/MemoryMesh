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

## Local demo preflight

Before a judge demo, run the read-only environment and data checks:

```powershell
python scripts/preflight.py
```

The preflight checks Python, Streamlit/Pandas/Graphviz dependencies, the Graphviz
`dot` executable, and the shape and references in `data/memories.json`. It does not
modify the persistent memory store. A missing dependency is reported as a blocker;
install the declared packages with `python -m pip install -r requirements.txt`.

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
- The Streamlit UI has been manually smoke-tested in a local browser for memory listing, temporal retrieval, context filtering, conflict detection/retrieval, unrelated-query rejection, graph rendering, and the isolated temporal demo. This is a manual smoke test, not automated browser coverage.
- Extraction is structured/manual in this first version; no LLM is required for core correctness.
- Conflict rules are deterministic and narrow. This is a transparent baseline, not general reasoning.
- Confidence is a supplied evidence score (0–1), not a calibrated probability.
- Retrieval uses lightweight lexical matching.
- Graph is a readable graphviz visualization rather than a graph database.

## Demo scenario
1. In **Demo / Evaluation**, click **Load temporal demo**.
2. The isolated `MemoryMesh Demo Server` scenario should report `add` followed by `replace`.
3. Confirm Python 3.10 is historical (2025-01-01 through 2026-01-01) and Python 3.12 is active from 2026-01-01.
4. Click the demo button again. The app should report that the isolated timeline already exists and should not add duplicates.
5. In **Guided conflict demonstration**, click **Load conflict demo**. MemoryMesh should report `add` followed by `coexist`, preserve both same-date claims (PostgreSQL and MySQL), label the group unresolved, and retrieve both claims with their sources and confidence values.
6. Click the conflict-demo button again to verify idempotency; it must not add duplicate records.
7. The temporal and conflict demonstrations use separate dedicated entities and the `demo` context; they do not modify Server A or Server B records.
8. Do not use **Clear all memories** during the demo unless you intentionally want to erase the entire local JSON store.
## Retrieval benchmark

Run the reproducible retrieval benchmark from the repository root:

```bash
python scripts/run_retrieval_benchmark.py
```

The runner rebuilds benchmark fixtures in a temporary JSON-backed store. It does
not read or modify `data/memories.json`. The report is written to
`reports/retrieval_benchmark_report.json`. In addition to Precision@K, Recall@K,
MRR, no-answer checks, and case-sensitivity checks, the report includes top-1
accuracy and explicitly labeled hard-negative retrieval checks.

The current curated dataset contains 22 memory fixtures and 71 labeled queries across
six scenarios. It includes 16 hard-negative labels, explicitly marked candidates that
share an entity and query terms but represent a different target fact. The runner reports
how often these labeled candidates appear in each query's top-k results.

Latest review-copy run: Recall@5 1.0000, MRR 1.0000, top-1 accuracy 1.0000, 10/10 no-answer
checks passed, and 0/16 hard-negative labels retrieved. These are results on this small,
curated in-project dataset, not an independent or production-scale evaluation. Do not
present them as a guarantee of general retrieval quality. The benchmark should continue
to grow with independently authored ambiguous and adversarial examples.

Retrieval supports a limited set of explicit exclusion markers (such as "rather than",
"instead of", and "not") by suppressing candidates whose attribute substantially matches
the excluded phrase. This is a conservative lexical rule, not general natural-language
negation or semantic reasoning. More complex negation, multi-clause instructions, and
ambiguous phrasing still require independent evaluation.



## Explainability interface

The Streamlit application includes a **Conflicts & Explainability** tab that groups
claims by conflict ID, shows their source, confidence, validity interval and status,
and distinguishes overlapping unresolved claims from resolved or historical groups.
Retrieval results include a transparent evidence panel showing literal token overlap
with entity, attribute, value and context fields. This panel is intentionally described
as lexical evidence rather than semantic reasoning.

The memory-decision result panel displays the operation, engine-provided reason,
new record, affected prior records and any structured conflict/correction explanation.
The reset action requires an explicit confirmation checkbox.

Install all application dependencies with:

```bash
pip install -r requirements.txt
```


### Decision evidence (Phase 8)

Every memory-ingestion outcome now includes a backward-compatible `decision_evidence`
record for ADD, REPLACE, COEXIST, MODIFY, REJECT, and INSERT. It records the
decision trigger, the new or selected memory, affected prior records, temporal
effect, provenance, confidence, and whether history was preserved. The Streamlit
decision panel renders this evidence in a readable form; the existing operation,
reason, memory, previous, conflicts, and structured explanation fields remain
available to existing callers.


### Interactive memory timeline (Phase 9)

The Memory Timeline tab provides a read-only chronological view of stored memories.
Filter by entity and context to inspect validity intervals, active/historical status,
source provenance, confidence, and conflict-group membership. The timeline is built
from the live JSON-backed memory store and does not mutate records.


### Deterministic intelligence layer (Phase 10)

The Memory Intelligence tab adds transparent diagnostics for overlapping distinct
active claims, low user-supplied confidence scores, and direct/transitive dependency
impact. The dependency inspector is read-only and never cascades changes.

The ingestion decision evidence now includes a deterministic claim comparison
summary. A small explicit alias vocabulary recognizes selected equivalent terms
(e.g. Postgres/PostgreSQL, JS/JavaScript, K8s/Kubernetes) while preserving meaningful
version differences. Basic polarity wording such as "enabled" versus "not enabled"
is flagged as a polarity conflict. This is deliberately narrow rule-based matching,
not general semantic understanding.

Confidence is treated as a user-supplied heuristic signal with low/medium/high
bands; it is not a calibrated probability and does not override temporal chronology
or explicit correction rules. Same-date distinct claims continue to coexist rather
than being silently selected based on confidence.

The intelligence test suite covers alias equivalence, version distinction,
polarity conflicts, temporal interval boundaries, confidence labeling, dependency
impact, and store-level diagnostics. These are deterministic rules and should be
expanded with independently authored examples before making broad reasoning claims.


## Data safety: export, restore and demo reset

The **Data & Safety** tab provides:
- JSON export of the current memory records.
- Validated restore from a MemoryMesh JSON export.
- Automatic backup of the existing `data/memories.json` before a restore replaces it.
- Clear warnings that exported memory files may contain sensitive information.

Restore validates record fields, unique IDs, confidence values, date intervals and dependency references before writing. Invalid imports are rejected without replacing the current store. Writes use a temporary file and atomic replacement.

The **Remove demo records** action in the Demo / Evaluation tab removes only the two built-in demo entities in the `demo` context. It refuses to proceed if a non-demo record depends on a demo record. It does not provide a one-click delete-all action.

Keep exported JSON backups private. They may contain operational, personal or otherwise sensitive facts.

## Deploy to Streamlit Community Cloud

1. Push the project repository to GitHub.
2. In Streamlit Community Cloud, create an app from the repository and select `app.py` as the entry point.
3. The deployment uses `requirements.txt` for Python packages and `packages.txt` to install the Graphviz system executable.
4. The `.streamlit/config.toml` file supplies headless server settings and conservative upload limits.

The default JSON store is local to the running app instance. **A hosted Streamlit instance is not a durable multi-user database**: its local filesystem may be reset when the app is redeployed or restarted. For production or multi-user use, replace the local JSON store with a managed persistent database and add authentication/authorization before exposing private memories.

## Full release verification

Run the complete local verification sequence from the repository root:

```powershell
python -m unittest discover -s tests -v
python scripts/run_retrieval_benchmark.py
python scripts/preflight.py
```

Or run all three in sequence with:

```powershell
python scripts/verify_release.py
```

Preflight checks the Python runtime, required packages, Graphviz executable, Python source compilation and the read-only validity of the local memory store. A missing runtime dependency is a blocker, not a test failure.
