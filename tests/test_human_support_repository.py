import unittest
from types import SimpleNamespace

from repositories.service_request_repository import (
    MESSAGE_COLUMNS,
    OPEN_SUPPORT_STATUSES,
    REQUEST_COLUMNS,
    ServiceRequestRepositoryError,
    claim_service_request,
    close_service_request,
    list_service_request_messages,
    list_support_requests,
    post_service_request_message,
    save_service_request_summary,
)


class FakeQuery:
    def __init__(self, rows=None, error=None):
        self.rows = list(rows or [])
        self.error = error
        self.selected = None
        self.filters = []
        self.ordering = None
        self.limit_value = None

    def select(self, columns):
        self.selected = columns
        return self

    def in_(self, field, values):
        self.filters.append((field, list(values)))
        return self

    def eq(self, field, value):
        self.filters.append((field, value))
        return self

    def order(self, field, desc=False):
        self.ordering = (field, desc)
        return self

    def limit(self, value):
        self.limit_value = value
        return self

    def execute(self):
        if self.error:
            raise self.error
        rows = list(self.rows)
        for condition in self.filters:
            if len(condition) == 2 and isinstance(condition[1], list):
                rows = [row for row in rows if row.get(condition[0]) in condition[1]]
            else:
                rows = [row for row in rows if row.get(condition[0]) == condition[1]]
        if self.limit_value is not None:
            rows = rows[: self.limit_value]
        return SimpleNamespace(data=rows)


class FakeTable:
    def __init__(self, query):
        self.query = query

    def select(self, columns):
        return self.query.select(columns)


class FakeRpc:
    def __init__(self, client, name, params):
        self.client, self.name, self.params = client, name, params

    def execute(self):
        if self.client.error:
            raise self.client.error
        self.client.calls.append((self.name, self.params))
        return SimpleNamespace(data={"id": self.params.get("p_request_id"), "ok": True})


class FakeClient:
    def __init__(self, rows=None, error=None):
        self.query = FakeQuery(rows, error)
        self.error = error
        self.calls = []

    def table(self, name):
        if name == "service_requests" or name == "service_request_messages":
            return FakeTable(self.query)
        raise AssertionError(name)

    def rpc(self, name, params):
        return FakeRpc(self, name, params)


class HumanSupportRepositoryTests(unittest.TestCase):
    def test_lists_open_requests_for_support_team(self):
        rows = [
            {"id": "1", "status": "encaminhar"},
            {"id": "2", "status": "encerrado"},
            {"id": "3", "status": "em_atendimento"},
        ]
        client = FakeClient(rows)
        result = list_support_requests(client, limit=20)
        self.assertEqual([row["id"] for row in result], ["1", "3"])
        self.assertEqual(client.query.selected, REQUEST_COLUMNS)
        self.assertEqual(client.query.filters, [("status", list(OPEN_SUPPORT_STATUSES))])
        self.assertEqual(client.query.ordering, ("created_at", False))

    def test_lists_messages_in_chronological_order(self):
        client = FakeClient([{"id": "m1", "request_id": "request-1", "sender_role": "user"}])
        result = list_service_request_messages(client, "request-1")
        self.assertEqual(result[0]["id"], "m1")
        self.assertEqual(client.query.selected, MESSAGE_COLUMNS)
        self.assertEqual(client.query.filters, [("request_id", "request-1")])
        self.assertEqual(client.query.ordering, ("created_at", False))

    def test_claim_calls_secure_database_function(self):
        client = FakeClient()
        result = claim_service_request(client, "request-1")
        self.assertTrue(result["ok"])
        self.assertEqual(client.calls[0], ("claim_service_request", {"p_request_id": "request-1"}))

    def test_post_message_calls_secure_function(self):
        client = FakeClient()
        result = post_service_request_message(client, "request-1", "Já reiniciei o computador.")
        self.assertTrue(result["ok"])
        self.assertEqual(client.calls[0][0], "post_service_request_message")
        self.assertEqual(client.calls[0][1]["p_message"], "Já reiniciei o computador.")

    def test_rejects_empty_or_oversized_message(self):
        client = FakeClient()
        with self.assertRaises(ServiceRequestRepositoryError):
            post_service_request_message(client, "request-1", "  ")
        with self.assertRaises(ServiceRequestRepositoryError):
            post_service_request_message(client, "request-1", "x" * 4001)
        self.assertEqual(client.calls, [])

    def test_saves_summary_through_secure_function(self):
        client = FakeClient()
        result = save_service_request_summary(client, "request-1", "Funcionário não consegue acessar o sistema.")
        self.assertTrue(result["ok"])
        self.assertEqual(client.calls[0][0], "save_service_request_summary")

    def test_rejects_short_summary(self):
        with self.assertRaises(ServiceRequestRepositoryError):
            save_service_request_summary(FakeClient(), "request-1", "curto")

    def test_closes_request_through_secure_function(self):
        client = FakeClient()
        result = close_service_request(client, "request-1")
        self.assertTrue(result["ok"])
        self.assertEqual(client.calls[0][0], "close_service_request")

    def test_wraps_rpc_errors_without_exposing_details(self):
        client = FakeClient(error=RuntimeError("private SQL error"))
        with self.assertRaises(ServiceRequestRepositoryError) as context:
            claim_service_request(client, "request-1")
        self.assertNotIn("private SQL error", str(context.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
