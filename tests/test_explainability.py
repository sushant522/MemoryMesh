import unittest

from src.memory_engine import Memory
from src.explainability import retrieval_evidence, summarize_conflict_group


def make_memory(memory_id, value, valid_from, valid_to=None, status="active", context="production"):
    return Memory(
        memory_id=memory_id,
        entity="Database A",
        attribute="version",
        value=value,
        context=context,
        valid_from=valid_from,
        valid_to=valid_to,
        source="test source",
        confidence=0.9,
        created_at="2026-01-01T00:00:00+00:00",
        status=status,
        conflict_group="conflict-1",
        depends_on=[],
    )


class ExplainabilityTests(unittest.TestCase):
    def test_retrieval_evidence_reports_literal_field_matches(self):
        memory = make_memory("m1", "PostgreSQL 15", "2026-01-01")
        evidence = retrieval_evidence(
            memory, "Database A PostgreSQL version", "production", "2026-06-01"
        )
        self.assertEqual(evidence["entity_matches"], ["a", "database"])
        self.assertIn("version", evidence["attribute_matches"])
        self.assertIn("postgresql", evidence["value_matches"])
        self.assertTrue(evidence["context_filter_matches"])
        self.assertTrue(evidence["valid_on_date"])

    def test_retrieval_evidence_flags_out_of_interval_date(self):
        memory = make_memory("m1", "PostgreSQL 14", "2025-01-01", "2026-01-01")
        evidence = retrieval_evidence(memory, "Database A version", on_date="2026-06-01")
        self.assertFalse(evidence["valid_on_date"])

    def test_conflict_is_unresolved_when_distinct_claims_overlap(self):
        claims = [
            make_memory("m1", "PostgreSQL 14", "2026-01-01"),
            make_memory("m2", "PostgreSQL 15", "2026-01-01"),
        ]
        summary = summarize_conflict_group(claims)
        self.assertEqual(summary["status"], "unresolved")
        self.assertEqual(len(summary["overlapping_conflict_pairs"]), 1)

    def test_conflict_is_historical_when_claim_intervals_do_not_overlap(self):
        claims = [
            make_memory("m1", "PostgreSQL 14", "2025-01-01", "2026-01-01", "historical"),
            make_memory("m2", "PostgreSQL 15", "2026-01-01", None, "active"),
        ]
        summary = summarize_conflict_group(claims)
        self.assertEqual(summary["status"], "resolved_or_historical")
        self.assertEqual(summary["overlapping_conflict_pairs"], [])

    def test_superseded_claims_are_excluded_from_live_conflict_status(self):
        claims = [
            make_memory("m1", "PostgreSQL 14", "2026-01-01", status="superseded"),
            make_memory("m2", "PostgreSQL 15", "2026-01-01", status="active"),
        ]
        summary = summarize_conflict_group(claims)
        self.assertEqual(summary["status"], "resolved_or_historical")
        self.assertEqual(summary["claim_count"], 1)


if __name__ == "__main__":
    unittest.main()
