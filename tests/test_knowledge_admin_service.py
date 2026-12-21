import unittest

from services.knowledge_admin_service import (
    DEPARTMENTS,
    KnowledgeArticleValidationError,
    validate_knowledge_article,
)


VALID_ARTICLE = {
    "departamento": "Recursos Humanos",
    "assunto": "Inclusão de dependentes no plano",
    "palavras_chave": "dependente; plano de saúde; inclusão",
    "pergunta_exemplo": "Como incluo um dependente no plano?",
    "resposta": "Consulte o procedimento aprovado pelo RH.",
    "fonte": "Manual fictício de Recursos Humanos",
    "ativo": True,
}


class KnowledgeAdminServiceTests(unittest.TestCase):
    def test_accepts_valid_article_and_trims_fields(self):
        payload = dict(VALID_ARTICLE, assunto="  Assunto válido  ")
        result = validate_knowledge_article(payload)
        self.assertEqual(result["assunto"], "Assunto válido")
        self.assertEqual(result["departamento"], "Recursos Humanos")
        self.assertTrue(result["ativo"])

    def test_all_four_departments_are_supported(self):
        self.assertEqual(len(DEPARTMENTS), 4)
        for department in DEPARTMENTS:
            result = validate_knowledge_article(dict(VALID_ARTICLE, departamento=department))
            self.assertEqual(result["departamento"], department)

    def test_rejects_unknown_department(self):
        with self.assertRaises(KnowledgeArticleValidationError):
            validate_knowledge_article(dict(VALID_ARTICLE, departamento="Comercial"))

    def test_rejects_missing_required_fields(self):
        for field in ("assunto", "palavras_chave", "pergunta_exemplo", "resposta", "fonte"):
            with self.subTest(field=field):
                with self.assertRaises(KnowledgeArticleValidationError):
                    validate_knowledge_article(dict(VALID_ARTICLE, **{field: "  "}))

    def test_rejects_oversized_fields(self):
        limits = {
            "assunto": 161,
            "palavras_chave": 501,
            "pergunta_exemplo": 501,
            "resposta": 10001,
            "fonte": 251,
        }
        for field, length in limits.items():
            with self.subTest(field=field):
                with self.assertRaises(KnowledgeArticleValidationError):
                    validate_knowledge_article(dict(VALID_ARTICLE, **{field: "x" * length}))

    def test_rejects_non_boolean_active_flag(self):
        with self.assertRaises(KnowledgeArticleValidationError):
            validate_knowledge_article(dict(VALID_ARTICLE, ativo="sim"))

    def test_rejects_non_dict_payload(self):
        with self.assertRaises(KnowledgeArticleValidationError):
            validate_knowledge_article("not a dict")

    def test_never_accepts_identifier_from_form(self):
        result = validate_knowledge_article(dict(VALID_ARTICLE, id="RH999"))
        self.assertNotIn("id", result)


if __name__ == "__main__":
    unittest.main(verbosity=2)
