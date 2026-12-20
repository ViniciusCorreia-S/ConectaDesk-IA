import unittest
from types import SimpleNamespace

from repositories.service_request_repository import (
    FEEDBACK_COLUMNS,
    ServiceRequestRepositoryError,
    create_service_request_feedback,
    list_user_service_request_feedback,
)


class FakeFeedbackQuery:
    def __init__(self, rows=None, error=None):
        self.rows = list(rows or [])
        self.error = error
        self.insert_payload = None
        self.selected_columns = None
        self.filters = []
        self.ordering = None
        self.limit_value = None

    def insert(self, payload):
        self.insert_payload = payload
        return self

    def select(self, columns):
        self.selected_columns = columns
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
        if self.insert_payload is not None:
            created = {
                "id": "feedback-1",
                "created_at": "2026-12-20T12:00:00+00:00",
                **self.insert_payload,
            }
            self.rows.append(created)
            return SimpleNamespace(data=[created])
        rows = list(self.rows)
        for field, value in self.filters:
            rows = [row for row in rows if row.get(field) == value]
        if self.limit_value is not None:
            rows = rows[: self.limit_value]
        return SimpleNamespace(data=rows)


class FakeFeedbackTable:
    def __init__(self, query):
        self.query = query

    def insert(self, payload):
        return self.query.insert(payload)

    def select(self, columns):
        return self.query.select(columns)


class FakeFeedbackClient:
    def __init__(self, rows=None, error=None):
        self.query = FakeFeedbackQuery(rows, error)

    def table(self, name):
        if name != "service_request_feedback":
            raise AssertionError(f"Tabela inesperada: {name}")
        return FakeFeedbackTable(self.query)


class ServiceRequestFeedbackRepositoryTests(unittest.TestCase):
    def test_creates_feedback_with_rating_and_optional_comment(self):
        client = FakeFeedbackClient()
        saved = create_service_request_feedback(
            client, "user-1", "request-1", 5, "Atendimento muito bom."
        )

        self.assertEqual(saved["rating"], 5)
        self.assertEqual(client.query.insert_payload["request_id"], "request-1")
        self.assertEqual(client.query.insert_payload["user_id"], "user-1")
        self.assertEqual(client.query.insert_payload["comment"], "Atendimento muito bom.")

    def test_saves_empty_comment_as_null(self):
        client = FakeFeedbackClient()
        create_service_request_feedback(client, "user-1", "request-1", 4, "   ")
        self.assertIsNone(client.query.insert_payload["comment"])

    def test_rejects_rating_outside_one_to_five(self):
        for rating in (0, 6, -1, True, 3.5):
            with self.subTest(rating=rating):
                with self.assertRaises(ServiceRequestRepositoryError):
                    create_service_request_feedback(
                        FakeFeedbackClient(), "user-1", "request-1", rating
                    )

    def test_rejects_missing_client_or_identifiers(self):
        with self.assertRaises(ServiceRequestRepositoryError):
            create_service_request_feedback(None, "user-1", "request-1", 5)
        with self.assertRaises(ServiceRequestRepositoryError):
            create_service_request_feedback(FakeFeedbackClient(), "", "request-1", 5)
        with self.assertRaises(ServiceRequestRepositoryError):
            create_service_request_feedback(FakeFeedbackClient(), "user-1", "", 5)

    def test_rejects_non_text_or_oversized_comment(self):
        with self.assertRaises(ServiceRequestRepositoryError):
            create_service_request_feedback(
                FakeFeedbackClient(), "user-1", "request-1", 5, None
            )
        with self.assertRaises(ServiceRequestRepositoryError):
            create_service_request_feedback(
                FakeFeedbackClient(), "user-1", "request-1", 5, "x" * 1001
            )

    def test_wraps_database_error_without_exposing_details(self):
        client = FakeFeedbackClient(error=RuntimeError("private database detail"))
        with self.assertRaises(ServiceRequestRepositoryError) as context:
            create_service_request_feedback(client, "user-1", "request-1", 5)
        self.assertNotIn("private database detail", str(context.exception))

    def test_lists_only_the_requested_users_feedback(self):
        rows = [
            {"request_id": "request-1", "user_id": "user-1", "rating": 5},
            {"request_id": "request-2", "user_id": "user-2", "rating": 2},
        ]
        client = FakeFeedbackClient(rows)
        result = list_user_service_request_feedback(client, "user-1", limit=25)

        self.assertEqual([item["request_id"] for item in result], ["request-1"])
        self.assertEqual(client.query.filters, [("user_id", "user-1")])
        self.assertEqual(client.query.selected_columns, FEEDBACK_COLUMNS)
        self.assertEqual(client.query.ordering, ("created_at", True))
        self.assertEqual(client.query.limit_value, 25)

    def test_returns_empty_list_when_user_has_no_feedback(self):
        self.assertEqual(
            list_user_service_request_feedback(FakeFeedbackClient(), "user-1"), []
        )

    def test_rejects_invalid_limit(self):
        with self.assertRaises(ServiceRequestRepositoryError):
            list_user_service_request_feedback(FakeFeedbackClient(), "user-1", limit=500)


if __name__ == "__main__":
    unittest.main(verbosity=2)
