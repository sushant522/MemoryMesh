# Changelog

## 1.0.0 — Phase 11 finalization

- Added validated JSON export and restore with automatic pre-restore backup.
- Added strict import checks for schema, duplicate IDs, confidence, dates, dependency references and dependency cycles.
- Replaced the destructive all-memory demo reset with a guarded reset limited to the two built-in demo entities.
- Added a one-action complete temporal + conflict showcase.
- Added Streamlit Community Cloud deployment configuration and Graphviz system package declaration.
- Expanded preflight to compile project sources and validate the persistent store with the same import rules.
- Added a consolidated release verification runner.
- Added architecture, judge-demo and release-checklist documentation.
- Preserved the deterministic Phase 10 memory engine and retrieval behavior.
