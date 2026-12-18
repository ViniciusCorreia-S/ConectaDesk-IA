import unittest
from unittest.mock import patch

from services.human_support_service import summarize_assigned_request


REQUEST = {"id": "request-1", "pergunta": "Não consigo acessar o sistema interno."}


class HumanSupportServiceTests(unittest.TestCase):
    @patch("services.human_support_service.save_service_request_summary")
    @patch("services.human_support_service.list_service_request_messages")
    def test_generates_and_saves_ai_summary(self, messages_mock, save_mock):
        messages_mock.return_value = [
            {"sender_role": "user", "message": "O erro começou hoje pela manhã."},
            {"sender_role": "user", "message": "Já tentei redefinir a senha."},
        ]
        result = summarize_assigned_request(
            object(),
            REQUEST,
            "fake-key",
            summary_generator=lambda question, messages, key, **kwargs: {
                "status": "resumido",
                "resumo": "Funcionário sem acesso ao sistema desde hoje; já tentou redefinir a senha.",
            },
        )
        self.assertEqual(result["status"], "resumido")
        self.assertTrue(result["salvo"])
        save_mock.assert_called_once()
        self.assertEqual(messages_mock.call_count, 1)

    @patch("services.human_support_service.save_service_request_summary")
    @patch("services.human_support_service.list_service_request_messages")
    def test_failed_ai_summary_does_not_write_fake_summary(self, messages_mock, save_mock):
        messages_mock.return_value = []
        result = summarize_assigned_request(
            object(), REQUEST, "fake-key",
            summary_generator=lambda *args, **kwargs: {"status": "incompleto", "resumo": ""},
        )
        self.assertEqual(result["status"], "incompleto")
        self.assertEqual(result["resumo"], "")
        self.assertFalse(result["salvo"])
        save_mock.assert_not_called()

    @patch("services.human_support_service.save_service_request_summary")
    @patch("services.human_support_service.list_service_request_messages")
    def test_original_question_remains_available_when_message_read_fails(self, messages_mock, save_mock):
        from repositories.service_request_repository import ServiceRequestRepositoryError
        messages_mock.side_effect = ServiceRequestRepositoryError("private detail")
        result = summarize_assigned_request(
            object(), REQUEST, "fake-key",
            summary_generator=lambda question, messages, key, **kwargs: {
                "status": "resumido", "resumo": "Funcionário relata falha de acesso ao sistema interno."
            },
        )
        self.assertEqual(result["status"], "resumido")
        self.assertTrue(result["salvo"])
        self.assertEqual(messages_mock.call_count, 1)

    def test_invalid_request_is_rejected(self):
        result = summarize_assigned_request(None, {}, "")
        self.assertEqual(result["status"], "erro")
        self.assertFalse(result["salvo"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
