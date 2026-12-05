import unittest
from dataclasses import dataclass
from src.timeline import build_timeline_records

@dataclass
class FakeMemory:
    memory_id: str; entity: str; attribute: str; value: str; context: str
    valid_from: str; valid_to: str | None; source: str; confidence: float
    status: str = "active"; conflict_group: str | None = None

class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.memories = [
            FakeMemory("2", "Server A", "runtime", "Python 3.12", "prod", "2026-02-01", None, "migration", .95),
            FakeMemory("1", "Server A", "runtime", "Python 3.10", "prod", "2025-01-01", "2026-02-01", "inventory", .9, "historical"),
            FakeMemory("3", "Server B", "database", "PostgreSQL", "prod", "2026-01-01", None, "inventory", .9, "active", "conflict-1"),
        ]
    def test_records_sorted_chronologically(self):
        self.assertEqual([r["memory_id"] for r in build_timeline_records(self.memories)], ["1", "3", "2"])
    def test_entity_filter_case_insensitive(self):
        self.assertEqual(len(build_timeline_records(self.memories, entity="server a")), 2)
    def test_context_filter_case_insensitive(self):
        self.assertEqual(len(build_timeline_records(self.memories, context="PROD")), 3)
    def test_conflict_and_provenance_retained(self):
        row = build_timeline_records(self.memories, entity="Server B")[0]
        self.assertEqual(row["conflict_group"], "conflict-1")
        self.assertEqual(row["source"], "inventory")
        self.assertEqual(row["confidence"], .9)
    def test_empty_input(self):
        self.assertEqual(build_timeline_records([]), [])
    def test_source_records_not_mutated(self):
        before = [(m.memory_id, m.valid_to, m.status) for m in self.memories]
        build_timeline_records(self.memories, entity="Server A")
        self.assertEqual([(m.memory_id, m.valid_to, m.status) for m in self.memories], before)

if __name__ == "__main__": unittest.main()
