import tempfile
import unittest
from pathlib import Path

from src.demo import (
    CONFLICT_DEMO_ENTITY,
    TEMPORAL_DEMO_ENTITY,
    load_conflict_demo,
    load_temporal_demo,
)
from src.memory_engine import MemoryStore


class TemporalDemoTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = MemoryStore(Path(self.temp_dir.name) / "memories.json")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_fresh_demo_adds_then_replaces_and_preserves_history(self):
        result = load_temporal_demo(self.store)

        self.assertEqual(
            [item["operation"] for item in result["outcomes"]],
            ["add", "replace"],
        )
        self.assertFalse(result["already_loaded"])
        self.assertEqual(len(result["records"]), 2)

        earlier, later = result["records"]
        self.assertEqual(earlier.entity, TEMPORAL_DEMO_ENTITY)
        self.assertEqual(earlier.value, "Python 3.10")
        self.assertEqual(earlier.valid_from, "2025-01-01")
        self.assertEqual(earlier.valid_to, "2026-01-01")
        self.assertEqual(earlier.status, "historical")
        self.assertEqual(later.value, "Python 3.12")
        self.assertEqual(later.valid_from, "2026-01-01")
        self.assertIsNone(later.valid_to)
        self.assertEqual(later.status, "active")

    def test_repeated_demo_is_idempotent(self):
        load_temporal_demo(self.store)
        before = len(self.store.memories)

        result = load_temporal_demo(self.store)

        self.assertEqual(len(self.store.memories), before)
        self.assertEqual(
            [item["operation"] for item in result["outcomes"]],
            ["reject", "reject"],
        )
        self.assertTrue(result["already_loaded"])
        self.assertEqual(len(result["records"]), 2)

    def test_demo_does_not_modify_existing_server_memories(self):
        original = self.store.add(
            "Server A", "runtime", "Python 3.12", "production",
            "2026-01-01", "User inventory", 0.95,
        )["memory"]
        original_snapshot = (
            original.memory_id, original.entity, original.value,
            original.valid_from, original.valid_to, original.status,
        )

        load_temporal_demo(self.store)

        current_original = next(
            memory for memory in self.store.memories
            if memory.memory_id == original.memory_id
        )
        self.assertEqual(
            (
                current_original.memory_id, current_original.entity,
                current_original.value, current_original.valid_from,
                current_original.valid_to, current_original.status,
            ),
            original_snapshot,
        )
        self.assertEqual(len(self.store.memories), 3)

    def test_conflict_demo_preserves_both_same_date_claims(self):
        result = load_conflict_demo(self.store)

        self.assertEqual(
            [item["operation"] for item in result["outcomes"]],
            ["add", "coexist"],
        )
        self.assertFalse(result["already_loaded"])
        self.assertEqual(len(result["records"]), 2)
        self.assertEqual({item.value for item in result["records"]}, {"PostgreSQL", "MySQL"})
        self.assertEqual({item.entity for item in result["records"]}, {CONFLICT_DEMO_ENTITY})
        self.assertEqual({item.valid_from for item in result["records"]}, {"2026-12-01"})
        self.assertEqual(len({item.conflict_group for item in result["records"]}), 1)
        self.assertIsNotNone(result["conflict_group"])

        retrieved = self.store.retrieve(
            "What database MemoryMesh Demo Database", "2026-12-05", "demo"
        )
        self.assertEqual({memory.value for memory, _ in retrieved}, {"PostgreSQL", "MySQL"})

    def test_conflict_demo_is_idempotent(self):
        load_conflict_demo(self.store)
        before = len(self.store.memories)

        result = load_conflict_demo(self.store)

        self.assertEqual(len(self.store.memories), before)
        self.assertEqual(
            [item["operation"] for item in result["outcomes"]],
            ["reject", "reject"],
        )
        self.assertTrue(result["already_loaded"])
        self.assertEqual(len(result["records"]), 2)

    def test_conflict_demo_does_not_modify_existing_server_memories(self):
        original = self.store.add(
            "Server A", "runtime", "Python 3.12", "production",
            "2026-01-01", "User inventory", 0.95,
        )["memory"]
        snapshot = (original.memory_id, original.value, original.valid_to, original.status)

        load_conflict_demo(self.store)

        current = next(item for item in self.store.memories if item.memory_id == original.memory_id)
        self.assertEqual(
            (current.memory_id, current.value, current.valid_to, current.status),
            snapshot,
        )
        self.assertEqual(len(self.store.memories), 3)


if __name__ == "__main__":
    unittest.main()
