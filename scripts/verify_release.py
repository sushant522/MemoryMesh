"""Run the complete MemoryMesh local release verification sequence."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKS = [
    ("Unit tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]),
    ("Retrieval benchmark", [sys.executable, "scripts/run_retrieval_benchmark.py"]),
    ("Environment preflight", [sys.executable, "scripts/preflight.py"]),
]


def main() -> int:
    failures = []
    for label, command in CHECKS:
        print(f"\n{'=' * 12} {label} {'=' * 12}", flush=True)
        result = subprocess.run(command, cwd=ROOT)
        if result.returncode:
            failures.append(label)
            print(f"[FAIL] {label}", flush=True)
        else:
            print(f"[PASS] {label}", flush=True)

    print("\nRelease verification summary")
    for label, _ in CHECKS:
        print(f"[{'FAIL' if label in failures else 'PASS'}] {label}")
    if failures:
        print("Blocked checks: " + ", ".join(failures))
        return 1
    print("All release checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
