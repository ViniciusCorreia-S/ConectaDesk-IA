import unittest
from unittest.mock import patch

from services.chat_service import process_question, requires_support_choice
from services.gemini_service import DEFAULT_MODEL_ID


SAMPLE_ARTICLE = {
    "id": "TI001",
    "departamento": "Tecnologia da Informação",
    "assunto": "Recuperação de senha",
    "resposta": "Acesse o portal interno e selecione 'Esqueci minha senha'.",
    "fonte": "Manual fictício de Tecnologia da Informação",
}


class ChatServiceTests(unittest.TestCase):
    @patch("services.chat_service.generate_answer")
    @patch("services.chat_service.search_knowledge_base")
    def test_matched_article_is_sent_to_gemini_and_source_is_returned(
        self, search_mock, generate_mock
    ):
        search_mock.return_value = {"status": "matched", "best_match": SAMPLE_ARTICLE}
        generate_mock.return_value = {"status": "respondido", "resposta": "Resposta elaborada."}

        result = process_question(object(), "Como recupero minha senha?", "fake-key")

        self.assertEqual(result["status"], "respondido")
        self.assertEqual(result["resposta"], "Resposta elaborada.")
        self.assertEqual(result["fonte"]["id"], "TI001")
        generate_mock.assert_called_once()
        self.assertEqual(generate_mock.call_args.kwargs["model_id"], DEFAULT_MODEL_ID)

    @patch("services.chat_service.generate_answer")
    @patch("services.chat_service.search_knowledge_base")
    def test_unknown_question_is_not_sent_to_gemini(self, search_mock, generate_mock):
        search_mock.return_value = {"status": "no_match", "best_match": None, "results": []}

        result = process_question(object(), "Política de estudos no exterior?", "fake-key")

        self.assertEqual(result["status"], "encaminhar")
        self.assertIn("Você pode escolher", result["resposta"])
        generate_mock.assert_not_called()

    @patch("services.chat_service.search_knowledge_base")
    def test_ambiguous_result_requests_clarification(self, search_mock):
        search_mock.return_value = {
            "status": "ambiguous",
            "results": [
                {"article": {"departamento": "RH", "assunto": "Férias"}},
                {"article": {"departamento": "RH", "assunto": "Licenças"}},
            ],
        }

        result = process_question(object(), "Tenho uma dúvida de RH", "fake-key")

        self.assertEqual(result["status"], "esclarecer")
        self.assertEqual(result["sugestoes"], ["RH — Férias", "RH — Licenças"])

    @patch("services.chat_service.generate_answer")
    @patch("services.chat_service.search_knowledge_base")
    def test_api_failure_uses_original_approved_article_as_fallback(
        self, search_mock, generate_mock
    ):
        search_mock.return_value = {"status": "matched", "best_match": SAMPLE_ARTICLE}
        generate_mock.return_value = {
            "status": "erro_api",
            "resposta": "Não foi possível comunicar com a IA.",
        }

        result = process_question(object(), "Como recupero minha senha?", "fake-key")

        self.assertEqual(result["status"], "fallback_base")
        self.assertEqual(result["resposta"], SAMPLE_ARTICLE["resposta"])
        self.assertIn("texto original", result["aviso"])

    def test_support_choice_is_required_when_no_safe_answer_is_available(self):
        for status in ("encaminhar", "fallback_base", "erro_base", "erro_api", "incompleto"):
            with self.subTest(status=status):
                self.assertTrue(requires_support_choice({"status": status}))

    def test_support_choice_is_not_required_for_normal_or_clarification_results(self):
        for status in ("respondido", "esclarecer", "entrada_invalida"):
            with self.subTest(status=status):
                self.assertFalse(requires_support_choice({"status": status}))

    @patch("services.chat_service.search_knowledge_base")
    def test_invalid_input_does_not_query_database(self, search_mock):
        result = process_question(object(), "   ", "fake-key")
        self.assertEqual(result["status"], "entrada_invalida")
        search_mock.assert_not_called()

    @patch("services.chat_service.search_knowledge_base")
    def test_database_error_is_returned_safely(self, search_mock):
        from repositories.knowledge_repository import KnowledgeRepositoryError

        search_mock.side_effect = KnowledgeRepositoryError("private db detail")
        result = process_question(object(), "Como recupero minha senha?", "fake-key")

        self.assertEqual(result["status"], "erro_base")
        self.assertNotIn("private db detail", result["resposta"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
