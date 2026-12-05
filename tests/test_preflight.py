import json
import tempfile
import unittest
from pathlib import Path

from scripts.preflight import check_memory_store, check_python


class PreflightTests(unittest.TestCase):
    def test_python_requirement_passes_on_supported_runtime(self):
        ok, message = check_python()
        self.assertTrue(ok, message)

    def test_memory_store_check_accepts_valid_empty_store(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memories.json"
            path.write_text("[]", encoding="utf-8")
            ok, message = check_memory_store(path)
        self.assertTrue(ok, message)

    def test_memory_store_check_rejects_duplicate_ids(self):
        record = {
            "memory_id": "same", "entity": "A", "attribute": "version",
            "value": "1", "context": "", "valid_from": "2026-01-01",
            "valid_to": None, "source": "test", "confidence": 0.9,
            "created_at": "2026-01-01T00:00:00+00:00", "depends_on": [],
            "status": "active", "conflict_group": None,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memories.json"
            path.write_text(json.dumps([record, record]), encoding="utf-8")
            ok, message = check_memory_store(path)
        self.assertFalse(ok)
        self.assertIn("duplicate memory IDs", message)

    def test_memory_store_check_rejects_unknown_dependency(self):
        record = {
            "memory_id": "one", "entity": "A", "attribute": "version",
            "value": "1", "context": "", "valid_from": "2026-01-01",
            "valid_to": None, "source": "test", "confidence": 0.9,
            "created_at": "2026-01-01T00:00:00+00:00", "depends_on": ["missing"],
            "status": "active", "conflict_group": None,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memories.json"
            path.write_text(json.dumps([record]), encoding="utf-8")
            ok, message = check_memory_store(path)
        self.assertFalse(ok)
        self.assertIn("unknown dependencies", message)


if __name__ == "__main__":
    unittest.main()
