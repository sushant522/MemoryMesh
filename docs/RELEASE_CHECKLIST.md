# MemoryMesh v1.0 release checklist

## Automated checks

- [ ] `python -m unittest discover -s tests -v`
- [ ] `python scripts/run_retrieval_benchmark.py`
- [ ] `python scripts/preflight.py`
- [ ] `python scripts/verify_release.py`

## Manual browser smoke test

- [ ] App starts from a clean environment.
- [ ] Add a memory and confirm it appears in Memory Store.
- [ ] Retrieve it by entity/attribute and inspect evidence.
- [ ] Run the complete showcase twice; verify idempotency.
- [ ] Confirm temporal replacement preserves history.
- [ ] Confirm same-date competing claims coexist.
- [ ] Inspect timeline, conflict and intelligence tabs.
- [ ] Export JSON, restore it into a disposable test store, and confirm records remain.
- [ ] Confirm restore creates a backup of the previous store.
- [ ] Confirm demo reset removes only built-in demo records.

## Deployment checks

- [ ] Push repository to GitHub.
- [ ] Create Streamlit Community Cloud app using `app.py`.
- [ ] Confirm `requirements.txt`, `packages.txt` and `.streamlit/config.toml` are present.
- [ ] Test hosted app after deployment.
- [ ] Do not store sensitive memories in a hosted ephemeral local JSON file.

## Release declaration

Do not mark the release complete until the manual browser smoke test and hosted deployment checks have actually been performed. Automated tests do not substitute for browser or deployment verification.
