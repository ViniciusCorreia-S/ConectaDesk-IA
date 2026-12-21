import unittest
from datetime import datetime, timezone

from repositories.admin_dashboard_repository import (
    AdminDashboardRepositoryError,
    load_admin_dashboard_data,
)


class FakeResponse:
    def __init__(self, data):
        self.data = data


class FakeQuery:
    def __init__(self, table_name, data, calls, error=None):
        self.table_name = table_name
        self.data = list(data)
        self.calls = calls
        self.error = error
        self.start_at = None
        self.range_start = 0
        self.range_end = 999
        self.desc = True

    def select(self, columns):
        self.calls.append((self.table_name, "select", columns))
        return self

    def gte(self, column, value):
        self.calls.append((self.table_name, "gte", column, value))
        self.start_at = value
        return self

    def order(self, column, desc=False):
        self.calls.append((self.table_name, "order", column, desc))
        self.desc = desc
        return self

    def range(self, start, end):
        self.range_start = start
        self.range_end = end
        self.calls.append((self.table_name, "range", start, end))
        return self

    def execute(self):
        if self.error:
            raise self.error
        rows = self.data
        if self.start_at:
            rows = [row for row in rows if row.get("created_at", "") >= self.start_at]
        rows = sorted(rows, key=lambda row: row.get("created_at", ""), reverse=self.desc)
        return FakeResponse(rows[self.range_start:self.range_end + 1])


class FakeClient:
    def __init__(self, request_rows=None, feedback_rows=None, error=None):
        self.data = {
            "service_requests": list(request_rows or []),
            "service_request_feedback": list(feedback_rows or []),
        }
        self.calls = []
        self.error = error

    def table(self, table_name):
        if table_name not in self.data:
            raise AssertionError(f"Tabela inesperada: {table_name}")
        return FakeQuery(table_name, self.data[table_name], self.calls, self.error)


class AdminDashboardRepositoryTests(unittest.TestCase):
    def test_rejects_non_admin_before_database_access(self):
        client = FakeClient()
        with self.assertRaises(AdminDashboardRepositoryError):
            load_admin_dashboard_data(client, "user")
        self.assertEqual(client.calls, [])

    def test_rejects_missing_client(self):
        with self.assertRaises(AdminDashboardRepositoryError):
            load_admin_dashboard_data(None, "admin")

    def test_rejects_invalid_page_size(self):
        with self.assertRaises(AdminDashboardRepositoryError):
            load_admin_dashboard_data(FakeClient(), "admin", page_size=0)

    def test_rejects_naive_datetime_filter(self):
        with self.assertRaises(AdminDashboardRepositoryError):
            load_admin_dashboard_data(
                FakeClient(), "admin", start_at=datetime(2026, 12, 1)
            )

    def test_loads_requests_and_feedback_for_admin(self):
        client = FakeClient(
            request_rows=[{"id": "r1", "created_at": "2026-12-18T12:00:00+00:00"}],
            feedback_rows=[{"request_id": "r1", "rating": 5, "created_at": "2026-12-18T13:00:00+00:00"}],
        )
        result = load_admin_dashboard_data(client, "admin")
        self.assertEqual(len(result["requests"]), 1)
        self.assertEqual(len(result["feedback"]), 1)
        self.assertEqual({call[0] for call in client.calls}, {"service_requests", "service_request_feedback"})

    def test_applies_period_filter_to_both_tables(self):
        client = FakeClient()
        start_at = datetime(2026, 12, 1, tzinfo=timezone.utc)
        load_admin_dashboard_data(client, "admin", start_at=start_at)
        filtered_tables = {call[0] for call in client.calls if len(call) > 1 and call[1] == "gte"}
        self.assertEqual(filtered_tables, {"service_requests", "service_request_feedback"})

    def test_paginates_until_last_page(self):
        request_rows = [
            {"id": f"r{i}", "created_at": f"2026-12-{20-i:02d}T10:00:00+00:00"}
            for i in range(5)
        ]
        client = FakeClient(request_rows=request_rows)
        result = load_admin_dashboard_data(client, "admin", page_size=2)
        self.assertEqual(len(result["requests"]), 5)
        request_ranges = [call[2:] for call in client.calls if call[0] == "service_requests" and call[1] == "range"]
        self.assertEqual(request_ranges, [(0, 1), (2, 3), (4, 5)])

    def test_wraps_database_error_without_exposing_raw_detail(self):
        client = FakeClient(error=RuntimeError("private SQL detail"))
        with self.assertRaises(AdminDashboardRepositoryError) as context:
            load_admin_dashboard_data(client, "admin")
        self.assertNotIn("private SQL detail", str(context.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
