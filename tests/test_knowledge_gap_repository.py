import unittest
from types import SimpleNamespace

from repositories.knowledge_gap_repository import (
    KnowledgeGapRepositoryError,
    list_knowledge_gap_candidates,
    list_knowledge_gap_reviews,
    save_knowledge_gap_review,
)


class FakeQuery:
    def __init__(self, rows=None, calls=None, error=None):
        self.rows = list(rows or [])
        self.calls = calls if calls is not None else []
        self.error = error
        self.filters = []
        self.start_at = None
        self.page_range = (0, 499)
        self.limit_value = None
        self.payload = None
        self.ordering = None

    def select(self, columns):
        self.calls.append(("select", columns))
        return self

    def eq(self, column, value):
        self.filters.append((column, value))
        self.calls.append(("eq", column, value))
        return self

    def gte(self, column, value):
        self.start_at = value
        self.calls.append(("gte", column, value))
        return self

    def order(self, column, desc=False):
        self.ordering = (column, desc)
        self.calls.append(("order", column, desc))
        return self

    def range(self, start, end):
        self.page_range = (start, end)
        self.calls.append(("range", start, end))
        return self

    def limit(self, value):
        self.limit_value = value
        return self

    def upsert(self, payload, on_conflict=None):
        self.payload = payload
        self.calls.append(("upsert", payload, on_conflict))
        return self

    def execute(self):
        if self.error:
            raise self.error
        if self.payload is not None:
            return SimpleNamespace(data=[self.payload])
        rows = self.rows
        if self.start_at:
            rows = [row for row in rows if row.get("created_at", "") >= self.start_at]
        if self.filters:
            for column, value in self.filters:
                rows = [row for row in rows if row.get(column) == value]
        if self.ordering:
            column, desc = self.ordering
            rows = sorted(rows, key=lambda row: row.get(column, ""), reverse=desc)
        if self.limit_value is not None:
            rows = rows[: self.limit_value]
        start, end = self.page_range
        return SimpleNamespace(data=rows[start:end + 1])


class FakeTable:
    def __init__(self, query):
        self.query = query

    def __getattr__(self, name):
        return getattr(self.query, name)


class FakeClient:
    def __init__(self, rows=None, reviews=None, error=None):
        self.calls = []
        self.queries = {
            "service_requests": FakeQuery(rows, self.calls, error),
            "knowledge_gap_reviews": FakeQuery(reviews, self.calls, error),
        }

    def table(self, name):
        if name not in self.queries:
            raise AssertionError(f"Tabela inesperada: {name}")
        return FakeTable(self.queries[name])


class KnowledgeGapRepositoryTests(unittest.TestCase):
    def test_rejects_non_admin_before_database_access(self):
        client = FakeClient()
        with self.assertRaises(KnowledgeGapRepositoryError):
            list_knowledge_gap_candidates(client, role="user")
        self.assertEqual(client.calls, [])

    def test_rejects_missing_client(self):
        with self.assertRaises(KnowledgeGapRepositoryError):
            list_knowledge_gap_candidates(None, role="admin")

    def test_filters_only_original_no_match_candidates(self):
        client = FakeClient()
        list_knowledge_gap_candidates(client, role="admin", page_size=20)
        self.assertIn(("eq", "processing_status", "encaminhar"), client.calls)

    def test_selects_only_minimum_fields_without_user_identity(self):
        client = FakeClient()
        list_knowledge_gap_candidates(client, role="admin")
        selected = next(call[1] for call in client.calls if call[0] == "select")
        self.assertIn("pergunta", selected)
        self.assertNotIn("user_id", selected)
        self.assertNotIn("solicitante_nome", selected)

    def test_paginates_candidates(self):
        rows = [{"id": f"r{i}", "processing_status": "encaminhar", "created_at": f"2026-12-{i%28+1:02d}"} for i in range(5)]
        client = FakeClient(rows=rows)
        result = list_knowledge_gap_candidates(client, role="admin", page_size=2)
        ranges = [call[1:] for call in client.calls if call[0] == "range"]
        self.assertEqual(len(result), 5)
        self.assertEqual(ranges, [(0, 1), (2, 3), (4, 5)])

    def test_wraps_candidate_query_errors(self):
        client = FakeClient(error=RuntimeError("private SQL detail"))
        with self.assertRaises(KnowledgeGapRepositoryError) as context:
            list_knowledge_gap_candidates(client, role="admin")
        self.assertNotIn("private SQL detail", str(context.exception))

    def test_lists_reviews_only_for_admin(self):
        client = FakeClient(reviews=[{"group_key": "a" * 64, "status": "pendente"}])
        result = list_knowledge_gap_reviews(client, role="admin")
        self.assertEqual(result[0]["status"], "pendente")

    def test_rejects_review_access_for_user(self):
        with self.assertRaises(KnowledgeGapRepositoryError):
            list_knowledge_gap_reviews(FakeClient(), role="attendant")

    def test_saves_admin_review_with_upsert(self):
        client = FakeClient()
        saved = save_knowledge_gap_review(
            client,
            role="admin",
            admin_id="admin-1",
            group_key="a" * 64,
            canonical_question="Como cadastrar dependente?",
            status="em_analise",
            admin_note="Validar com RH.",
        )
        self.assertEqual(saved["status"], "em_analise")
        upsert_call = next(call for call in client.calls if call[0] == "upsert")
        self.assertEqual(upsert_call[2], "group_key")
        self.assertEqual(upsert_call[1]["reviewed_by"], "admin-1")

    def test_rejects_non_admin_review(self):
        with self.assertRaises(KnowledgeGapRepositoryError):
            save_knowledge_gap_review(
                FakeClient(), role="user", admin_id="u1", group_key="a" * 64,
                canonical_question="Pergunta", status="pendente"
            )

    def test_rejects_invalid_status_and_oversized_note(self):
        with self.assertRaises(KnowledgeGapRepositoryError):
            save_knowledge_gap_review(
                FakeClient(), role="admin", admin_id="a1", group_key="a" * 64,
                canonical_question="Pergunta", status="publicar_automaticamente"
            )
        with self.assertRaises(KnowledgeGapRepositoryError):
            save_knowledge_gap_review(
                FakeClient(), role="admin", admin_id="a1", group_key="a" * 64,
                canonical_question="Pergunta", status="pendente", admin_note="x" * 1001
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
