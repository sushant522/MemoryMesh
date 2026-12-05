
import tempfile
import unittest
from pathlib import Path

from src.intelligence import (
    analyze_claim,
    canonical_value,
    classify_values,
    confidence_assessment,
    dependency_impact,
    intelligence_snapshot,
    normalize_text,
    temporal_overlap,
)
from src.memory_engine import MemoryStore


class IntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = MemoryStore(Path(self.tmp.name) / "memories.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_explicit_aliases_are_equivalent(self):
        self.assertEqual(canonical_value("Postgres"), "postgresql")
        self.assertEqual(
            classify_values("Postgres", "PostgreSQL")["relation"],
            "equivalent",
        )

    def test_normalize_text_collapses_whitespace(self):
        self.assertEqual(
            normalize_text("  Python\t\n  3.12  "),
            "python 3.12",
        )

    def test_c_and_csharp_remain_distinct(self):
        self.assertEqual(canonical_value("C"), "c")
        self.assertEqual(canonical_value("C#"), "c#")
        self.assertEqual(classify_values("C", "C#")["relation"], "distinct")

    def test_canonicalization_preserves_punctuation(self):
        self.assertEqual(canonical_value("Node.js"), "node.js")
        self.assertEqual(canonical_value("Node JS"), "node javascript")
        self.assertEqual(
            classify_values("Node.js", "Node JS")["relation"],
            "distinct",
        )

    def test_punctuation_distinct_claims_coexist_in_memory_store(self):
        self.store.add(
            "Developer", "tool", "Node.js", "projects",
            "2026-01-01", "source A", .9
        )
        result = self.store.add(
            "Developer", "tool", "Node JS", "projects",
            "2026-01-01", "source B", .9
        )
        self.assertEqual(result["operation"], "coexist")
        self.assertEqual(len(self.store.memories), 2)

    def test_c_and_csharp_claims_coexist_in_memory_store(self):
        self.store.add(
            "Developer", "language", "C", "projects",
            "2026-01-01", "source A", .9
        )
        result = self.store.add(
            "Developer", "language", "C#", "projects",
            "2026-01-01", "source B", .9
        )
        self.assertEqual(result["operation"], "coexist")
        self.assertEqual(len(self.store.memories), 2)

    def test_versions_remain_distinct(self):
        self.assertEqual(
            classify_values("Python 3.10", "Python 3.12")["relation"],
            "distinct",
        )

    def test_polarity_conflict_detected(self):
        self.assertEqual(
            classify_values("service enabled", "service not enabled")["relation"],
            "polarity_conflict",
        )

    def test_confidence_is_not_called_probability(self):
        result = confidence_assessment(0.4)
        self.assertEqual(result["band"], "low")
        self.assertFalse(result["calibrated_probability"])

    def test_semantic_alias_duplicate_is_rejected(self):
        self.store.add(
            "Database", "engine", "Postgres", "prod",
            "2026-01-01", "inventory", .9
        )
        result = self.store.add(
            "Database", "engine", "PostgreSQL", "prod",
            "2026-01-01", "migration", .95
        )
        self.assertEqual(result["operation"], "reject")
        self.assertEqual(len(self.store.memories), 1)

    def test_same_date_distinct_values_coexist_even_if_confidence_differs(self):
        self.store.add(
            "Server", "runtime", "Python 3.10", "prod",
            "2026-01-01", "source A", .55
        )
        result = self.store.add(
            "Server", "runtime", "Python 3.12", "prod",
            "2026-01-01", "source B", .99
        )
        self.assertEqual(result["operation"], "coexist")
        self.assertEqual(len(self.store.memories), 2)
        self.assertIn("claim_analysis", result["decision_evidence"])

    def test_temporal_overlap_half_open_boundaries(self):
        self.store.add(
            "Server", "runtime", "Python 3.10", "",
            "2025-01-01", "A", .8
        )
        self.store.add(
            "Server", "runtime", "Python 3.12", "",
            "2026-01-01", "B", .9
        )
        first, second = self.store.memories
        self.assertFalse(temporal_overlap(first, second))

    def test_dependency_impact_is_transitive_and_read_only(self):
        a = self.store.add(
            "A", "kind", "root", "", "2026-01-01", "s", .9
        )["memory"]
        b = self.store.add(
            "B", "kind", "child", "", "2026-01-01", "s", .9,
            depends_on=[a.memory_id],
        )["memory"]
        c = self.store.add(
            "C", "kind", "grandchild", "", "2026-01-01", "s", .9,
            depends_on=[b.memory_id],
        )["memory"]

        result = dependency_impact(self.store.memories, [a.memory_id])

        self.assertEqual(
            set(result["direct_dependents"]),
            {b.memory_id},
        )
        self.assertEqual(
            set(result["transitive_dependents"]),
            {b.memory_id, c.memory_id},
        )
        self.assertFalse(result["automatic_cascade"])
        self.assertEqual(len(self.store.memories), 3)

    def test_snapshot_reports_low_confidence_and_conflicting_active_claims(self):
        self.store.add(
            "Server", "runtime", "Python 3.10", "prod",
            "2026-01-01", "A", .4
        )
        self.store.add(
            "Server", "runtime", "Python 3.12", "prod",
            "2026-01-01", "B", .9
        )

        result = intelligence_snapshot(self.store.memories)

        self.assertEqual(len(result["low_confidence_memory_ids"]), 1)
        self.assertEqual(
            len(result["overlapping_distinct_claim_pairs"]),
            1,
        )

    def test_claim_analysis_identifies_source_and_value_relation(self):
        old = self.store.add(
            "DB", "engine", "Postgres", "",
            "2026-01-01", "inventory", .8
        )["memory"]
        candidate = self.store._new_memory(
            "DB", "engine", "PostgreSQL", "",
            "2026-01-01", "migration", .9, []
        )

        analysis = analyze_claim(candidate, [old])

        self.assertEqual(analysis["comparable_claim_count"], 1)
        self.assertEqual(analysis["equivalent_claims"], 1)


if __name__ == "__main__":
    unittest.main()
