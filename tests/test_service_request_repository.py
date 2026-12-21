import unittest
from types import SimpleNamespace

from repositories.service_request_repository import (
    REQUEST_COLUMNS,
    ServiceRequestRepositoryError,
    create_service_request,
    list_user_service_requests,
)


SAMPLE_RESULT = {
    "status": "respondido",
    "resposta": "Acesse o portal interno para recuperar sua senha.",
    "fonte": {
        "id": "TI001",
        "departamento": "Tecnologia da Informação",
        "assunto": "Recuperação de senha",
        "fonte": "Manual fictício de Tecnologia da Informação",
    },
}


class FakeQuery:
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
                "id": "00000000-0000-0000-0000-000000000001",
                "protocolo": "CD-20261217-000001",
                "created_at": "2026-12-17T12:00:00+00:00",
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


class FakeTable:
    def __init__(self, query):
        self.query = query

    def insert(self, payload):
        return self.query.insert(payload)

    def select(self, columns):
        return self.query.select(columns)


class FakeSupabaseClient:
    def __init__(self, rows=None, error=None):
        self.query = FakeQuery(rows, error)

    def table(self, name):
        if name != "service_requests":
            raise AssertionError(f"Tabela inesperada: {name}")
        return FakeTable(self.query)


class ServiceRequestRepositoryTests(unittest.TestCase):
    def test_creates_request_and_returns_database_protocol(self):
        client = FakeSupabaseClient()
        saved = create_service_request(
            client, "user-123", "Como recupero minha senha?", SAMPLE_RESULT
        )

        self.assertEqual(saved["protocolo"], "CD-20261217-000001")
        self.assertEqual(client.query.insert_payload["user_id"], "user-123")
        self.assertEqual(client.query.insert_payload["artigo_id"], "TI001")
        self.assertEqual(
            client.query.insert_payload["departamento"], "Tecnologia da Informação"
        )

    def test_can_create_request_waiting_for_user_decision(self):
        client = FakeSupabaseClient()
        saved = create_service_request(
            client,
            "user-123",
            "Pergunta sem resposta",
            {"status": "encaminhar", "resposta": "Não encontrei orientação."},
            status_override="aguardando_confirmacao",
        )

        self.assertEqual(saved["status"], "aguardando_confirmacao")
        self.assertEqual(
            client.query.insert_payload["status"], "aguardando_confirmacao"
        )

    def test_persists_original_processing_status_separately_from_user_decision(self):
        client = FakeSupabaseClient()
        saved = create_service_request(
            client,
            "user-123",
            "Pergunta não respondida pela base",
            {
                "status": "encaminhar",
                "processing_status": "encaminhar",
                "resposta": "Não encontrei orientação suficiente.",
            },
            status_override="aguardando_confirmacao",
        )
        self.assertEqual(saved["status"], "aguardando_confirmacao")
        self.assertEqual(client.query.insert_payload["processing_status"], "encaminhar")

    def test_defaults_processing_status_to_original_result_status(self):
        client = FakeSupabaseClient()
        create_service_request(client, "user-123", "Pergunta respondida", SAMPLE_RESULT)
        self.assertEqual(client.query.insert_payload["processing_status"], "respondido")

    def test_creates_request_without_article_for_human_referral(self):
        client = FakeSupabaseClient()
        result = {
            "status": "encaminhar",
            "resposta": "Não localizei orientação suficiente.",
            "fonte": None,
        }
        saved = create_service_request(client, "user-123", "Pergunta desconhecida", result)

        self.assertEqual(saved["status"], "encaminhar")
        self.assertIsNone(client.query.insert_payload["artigo_id"])
        self.assertIsNone(client.query.insert_payload["fonte"])

    def test_lists_only_the_requested_users_records(self):
        rows = [
            {"protocolo": "CD-1", "user_id": "user-1", "created_at": "2026-12-17"},
            {"protocolo": "CD-2", "user_id": "user-2", "created_at": "2026-12-16"},
        ]
        client = FakeSupabaseClient(rows)
        result = list_user_service_requests(client, "user-1", limit=25)

        self.assertEqual([item["protocolo"] for item in result], ["CD-1"])
        self.assertEqual(client.query.filters, [("user_id", "user-1")])
        self.assertEqual(client.query.selected_columns, REQUEST_COLUMNS)
        self.assertEqual(client.query.ordering, ("created_at", True))
        self.assertEqual(client.query.limit_value, 25)

    def test_rejects_missing_client(self):
        with self.assertRaises(ServiceRequestRepositoryError):
            create_service_request(None, "user-1", "Pergunta", SAMPLE_RESULT)

    def test_rejects_empty_user_id(self):
        with self.assertRaises(ServiceRequestRepositoryError):
            create_service_request(FakeSupabaseClient(), "", "Pergunta", SAMPLE_RESULT)

    def test_rejects_empty_question(self):
        with self.assertRaises(ServiceRequestRepositoryError):
            create_service_request(FakeSupabaseClient(), "user-1", "  ", SAMPLE_RESULT)

    def test_rejects_unknown_status(self):
        with self.assertRaises(ServiceRequestRepositoryError):
            create_service_request(
                FakeSupabaseClient(),
                "user-1",
                "Pergunta",
                {"status": "status_inventado", "resposta": "x"},
            )

    def test_database_error_is_wrapped_without_exposing_details(self):
        client = FakeSupabaseClient(error=RuntimeError("private db detail"))
        with self.assertRaises(ServiceRequestRepositoryError) as context:
            create_service_request(client, "user-1", "Pergunta", SAMPLE_RESULT)
        self.assertNotIn("private db detail", str(context.exception))

    def test_rejects_invalid_history_limit(self):
        with self.assertRaises(ServiceRequestRepositoryError):
            list_user_service_requests(FakeSupabaseClient(), "user-1", limit=500)


if __name__ == "__main__":
    unittest.main(verbosity=2)
