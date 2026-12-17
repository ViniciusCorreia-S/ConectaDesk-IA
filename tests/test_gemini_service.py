import unittest

from services.gemini_service import DEFAULT_MODEL_ID, SYSTEM_INSTRUCTION, generate_answer


SAMPLE_ARTICLE = {
    "id": "TI001",
    "departamento": "Tecnologia da Informação",
    "assunto": "Recuperação de senha",
    "resposta": "Acesse o portal interno e selecione 'Esqueci minha senha'.",
    "fonte": "Manual fictício de Tecnologia da Informação",
}


class FakeInteraction:
    def __init__(self, status="completed", output_text="Resposta de teste."):
        self.status = status
        self.output_text = output_text


class FakeInteractions:
    def __init__(self, interaction=None, error=None):
        self.interaction = interaction or FakeInteraction()
        self.error = error
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.interaction


class FakeGeminiClient:
    def __init__(self, interaction=None, error=None):
        self.interactions = FakeInteractions(interaction, error)


class GeminiServiceTests(unittest.TestCase):
    def test_completed_interaction_returns_clean_answer(self):
        client = FakeGeminiClient(FakeInteraction(output_text="  Resposta de teste.  "))
        result = generate_answer(
            "Como recupero minha senha?",
            SAMPLE_ARTICLE,
            "fake-key",
            client_factory=lambda api_key: client,
        )

        self.assertEqual(result["status"], "respondido")
        self.assertEqual(result["resposta"], "Resposta de teste.")
        self.assertEqual(DEFAULT_MODEL_ID, "gemini-3.5-flash-lite")
        self.assertEqual(client.interactions.kwargs["model"], DEFAULT_MODEL_ID)
        self.assertEqual(client.interactions.kwargs["store"], False)
        self.assertEqual(
            client.interactions.kwargs["generation_config"],
            {"thinking_level": "minimal"},
        )
        self.assertIn("Esqueci minha senha", client.interactions.kwargs["input"])
        self.assertIn("Como recupero minha senha?", client.interactions.kwargs["input"])
        self.assertIn("Não invente regras", SYSTEM_INSTRUCTION)

    def test_incomplete_interaction_is_not_accepted_as_answer(self):
        client = FakeGeminiClient(FakeInteraction(status="incomplete", output_text="Texto cortado"))
        result = generate_answer(
            "Como recupero minha senha?",
            SAMPLE_ARTICLE,
            "fake-key",
            client_factory=lambda api_key: client,
        )
        self.assertEqual(result["status"], "incompleto")

    def test_empty_output_is_rejected(self):
        client = FakeGeminiClient(FakeInteraction(output_text="   "))
        result = generate_answer(
            "Como recupero minha senha?",
            SAMPLE_ARTICLE,
            "fake-key",
            client_factory=lambda api_key: client,
        )
        self.assertEqual(result["status"], "erro_api")

    def test_api_exception_returns_safe_error(self):
        client = FakeGeminiClient(error=RuntimeError("private API detail"))
        result = generate_answer(
            "Como recupero minha senha?",
            SAMPLE_ARTICLE,
            "fake-key",
            client_factory=lambda api_key: client,
        )
        self.assertEqual(result["status"], "erro_api")
        self.assertNotIn("private API detail", result["resposta"])

    def test_missing_api_key_does_not_create_client(self):
        def should_not_run(api_key):
            raise AssertionError("O cliente não deveria ser criado sem uma chave")

        result = generate_answer(
            "Como recupero minha senha?",
            SAMPLE_ARTICLE,
            "",
            client_factory=should_not_run,
        )
        self.assertEqual(result["status"], "erro_api")

    def test_empty_article_is_rejected(self):
        result = generate_answer(
            "Como recupero minha senha?",
            {"id": "TI001", "resposta": ""},
            "fake-key",
        )
        self.assertEqual(result["status"], "erro_api")


if __name__ == "__main__":
    unittest.main(verbosity=2)
