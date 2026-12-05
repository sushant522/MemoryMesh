import json
from dataclasses import asdict
from datetime import date, datetime, timezone
from pathlib import Path
import tempfile
import unittest

from src.data_management import (
    MemoryImportError,
    export_memories,
    remove_demo_memories,
    restore_memories,
    validate_memory_payload,
)
from src.memory_engine import Memory, MemoryStore


def record(memory_id="m1", **overrides):
    value = {
        "memory_id": memory_id,
        "entity": "Service A",
        "attribute": "runtime",
        "value": "Python 3.12",
        "context": "production",
        "valid_from": "2026-01-01",
        "valid_to": None,
        "source": "Inventory",
        "confidence": 0.9,
        "created_at": "2026-01-01T00:00:00+00:00",
        "status": "active",
        "conflict_group": None,
        "depends_on": None,
    }
    value.update(overrides)
    return value


class DataManagementTests(unittest.TestCase):
    def test_valid_payload_round_trips(self):
        memories = validate_memory_payload([record()])
        self.assertEqual(memories[0].memory_id, "m1")
        self.assertEqual(json.loads(export_memories(memories))[0]["value"], "Python 3.12")

    def test_rejects_non_list_root(self):
        with self.assertRaises(MemoryImportError):
            validate_memory_payload({"records": []})

    def test_rejects_missing_and_unknown_fields(self):
        missing = record()
        del missing["source"]
        with self.assertRaisesRegex(MemoryImportError, "missing fields"):
            validate_memory_payload([missing])
        with self.assertRaisesRegex(MemoryImportError, "unsupported fields"):
            validate_memory_payload([record(unexpected=True)])

    def test_rejects_duplicate_ids_and_invalid_confidence(self):
        with self.assertRaisesRegex(MemoryImportError, "duplicate memory IDs"):
            validate_memory_payload([record(), record()])
        with self.assertRaisesRegex(MemoryImportError, "confidence"):
            validate_memory_payload([record(confidence=True)])

    def test_rejects_invalid_intervals_and_unknown_dependencies(self):
        with self.assertRaisesRegex(MemoryImportError, "valid_to"):
            validate_memory_payload([record(valid_to="2025-12-31")])
        with self.assertRaisesRegex(MemoryImportError, "unknown dependencies"):
            validate_memory_payload([record(depends_on=["missing"])])

    def test_rejects_self_dependency(self):
        with self.assertRaisesRegex(MemoryImportError, "cannot depend on itself"):
            validate_memory_payload([record(depends_on=["m1"])])

    def test_rejects_dependency_cycles(self):
        first = record("m1", depends_on=["m2"])
        second = record("m2", depends_on=["m1"])
        with self.assertRaisesRegex(MemoryImportError, "Dependency cycle"):
            validate_memory_payload([first, second])

    def test_restore_backs_up_existing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memories.json"
            path.write_text('[{"old": true}]', encoding="utf-8")
            count, backup = restore_memories(path, [record()])
            self.assertEqual(count, 1)
            self.assertIsNotNone(backup)
            self.assertEqual(json.loads(backup.read_text(encoding="utf-8")), [{"old": True}])
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))[0]["memory_id"], "m1")

    def test_invalid_restore_does_not_change_existing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memories.json"
            original = '[{"keep": true}]'
            path.write_text(original, encoding="utf-8")
            with self.assertRaises(MemoryImportError):
                restore_memories(path, [record(confidence=4)])
            self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_demo_reset_preserves_non_demo_records(self):
        with tempfile.TemporaryDirectory() as directory:
            store = MemoryStore(Path(directory) / "memories.json")
            store.add("Real service", "runtime", "Python 3.12", "production", "2026-01-01")
            store.add("MemoryMesh Demo Server", "runtime", "Python 3.10", "demo", "2025-01-01")
            removed = remove_demo_memories(store)
            self.assertEqual(removed, 1)
            self.assertEqual(len(store.memories), 1)
            self.assertEqual(store.memories[0].entity, "Real service")

    def test_demo_reset_does_not_remove_other_demo_context_memories(self):
        with tempfile.TemporaryDirectory() as directory:
            store = MemoryStore(Path(directory) / "memories.json")
            store.add("Personal sandbox", "topic", "keep this", "demo", "2026-01-01")
            removed = remove_demo_memories(store)
            self.assertEqual(removed, 0)
            self.assertEqual(len(store.memories), 1)

    def test_demo_reset_refuses_to_break_real_dependencies(self):
        with tempfile.TemporaryDirectory() as directory:
            store = MemoryStore(Path(directory) / "memories.json")
            demo = store.add("MemoryMesh Demo Server", "runtime", "Python 3.10", "demo", "2025-01-01")["memory"]
            real = store.add(
                "Real service", "runtime", "Python 3.12", "production", "2026-01-01",
                depends_on=[demo.memory_id],
            )["memory"]
            before = [m.memory_id for m in store.memories]
            with self.assertRaises(MemoryImportError):
                remove_demo_memories(store)
            self.assertEqual([m.memory_id for m in store.memories], before)


if __name__ == "__main__":
    unittest.main()
