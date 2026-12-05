"""Preflight checks for a local MemoryMesh hackathon demo.

Run from any directory with: python scripts/preflight.py
The checks are read-only: the persistent memory file is never modified.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED_MODULES = {
    "streamlit": "streamlit",
    "pandas": "pandas",
    "graphviz": "graphviz",
}


def check_python() -> tuple[bool, str]:
    ok = sys.version_info >= (3, 10)
    return ok, f"Python {sys.version_info.major}.{sys.version_info.minor} (requires >= 3.10)"


def check_runtime_dependencies() -> list[tuple[bool, str]]:
    results = []
    for module, package in REQUIRED_MODULES.items():
        available = importlib.util.find_spec(module) is not None
        results.append((available, f"{package}: {'installed' if available else 'MISSING'}"))
    dot_available = shutil.which("dot") is not None
    results.append((dot_available, f"Graphviz dot executable: {'available' if dot_available else 'MISSING'}"))
    return results


def check_memory_store(path: Path) -> tuple[bool, str]:
    if not path.exists():
        return True, "Persistent memory file: not present yet (will be created on first save)"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("root must be a JSON list")
        ids = []
        for index, item in enumerate(raw, start=1):
            if not isinstance(item, dict):
                raise ValueError(f"record {index} is not an object")
            required = {
                "memory_id", "entity", "attribute", "value", "context",
                "valid_from", "valid_to", "source", "confidence", "created_at",
            }
            missing = required - item.keys()
            if missing:
                raise ValueError(f"record {index} missing fields: {sorted(missing)}")
            ids.append(item["memory_id"])
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate memory IDs")
        known = set(ids)
        for index, item in enumerate(raw, start=1):
            unknown = set(item.get("depends_on") or []) - known
            if unknown:
                raise ValueError(f"record {index} has unknown dependencies: {sorted(unknown)}")
        return True, f"Persistent memory file: valid ({len(raw)} records; read-only check)"
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        return False, f"Persistent memory file: INVALID ({exc})"


def run_preflight(root: Path = ROOT) -> list[tuple[bool, str]]:
    return [check_python(), *check_runtime_dependencies(), check_memory_store(root / "data" / "memories.json")]


def main() -> int:
    print("MemoryMesh local demo preflight")
    print(f"Project: {ROOT}")
    results = run_preflight(ROOT)
    for ok, message in results:
        print(f"[{'PASS' if ok else 'BLOCK'}] {message}")
    failures = sum(not ok for ok, _ in results)
    print(f"\n{len(results) - failures}/{len(results)} checks passed")
    if failures:
        print("Install missing runtime dependencies with: python -m pip install -r requirements.txt")
        return 1
    print("Preflight passed. Start the app with: python -m streamlit run app.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
