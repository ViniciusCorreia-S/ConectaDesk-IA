import unittest

from services.knowledge_gap_service import build_knowledge_gap_suggestions


class KnowledgeGapServiceTests(unittest.TestCase):
    def setUp(self):
        self.candidates = [
            {
                "id": "r1",
                "pergunta": "Qual é o procedimento para incluir dependente no plano de saúde?",
                "processing_status": "encaminhar",
                "status": "nao_encaminhado",
                "departamento": None,
                "created_at": "2026-12-10T10:00:00-03:00",
            },
            {
                "id": "r2",
                "pergunta": "Como adicionar filho como dependente no plano de saúde?",
                "processing_status": "encaminhar",
                "status": "encaminhar",
                "departamento": None,
                "created_at": "2026-12-12T11:00:00-03:00",
            },
            {
                "id": "r3",
                "pergunta": "Por que minha senha foi bloqueada?",
                "processing_status": "erro_api",
                "status": "erro_api",
                "created_at": "2026-12-13T12:00:00-03:00",
            },
        ]

    def test_groups_similar_no_match_questions(self):
        result = build_knowledge_gap_suggestions(self.candidates)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["occurrences"], 2)
        self.assertEqual(result[0]["recurrence_label"], "Recorrente")
        self.assertEqual(len(result[0]["examples"]), 2)

    def test_only_original_no_match_results_are_candidates(self):
        result = build_knowledge_gap_suggestions(self.candidates)
        all_questions = " ".join(example for item in result for example in item["examples"])
        self.assertNotIn("senha", all_questions.lower())

    def test_includes_no_match_even_when_user_declined_support(self):
        candidates = [dict(self.candidates[0], status="nao_encaminhado")]
        result = build_knowledge_gap_suggestions(candidates)
        self.assertEqual(len(result), 1)

    def test_current_active_article_removes_resolved_gap(self):
        question = "Como recuperar a senha de acesso?"
        candidates = [{
            "id": "r1",
            "pergunta": question,
            "processing_status": "encaminhar",
            "status": "encaminhar",
            "created_at": "2026-12-12T11:00:00-03:00",
        }]
        articles = [{
            "id": "TI001",
            "departamento": "Tecnologia da Informação",
            "assunto": "Recuperação de senha",
            "palavras_chave": "senha; acesso; recuperar",
            "pergunta_exemplo": "Como recuperar a senha de acesso?",
            "resposta": "Use a opção de recuperação de senha.",
            "fonte": "Manual fictício de TI",
            "ativo": True,
        }]
        self.assertEqual(build_knowledge_gap_suggestions(candidates, active_articles=articles), [])

    def test_review_status_and_note_are_preserved(self):
        initial = build_knowledge_gap_suggestions([self.candidates[0]])[0]
        reviews = [{
            "group_key": initial["group_key"],
            "status": "em_analise",
            "admin_note": "Conferir com RH.",
        }]
        result = build_knowledge_gap_suggestions([self.candidates[0]], reviews)
        self.assertEqual(result[0]["status"], "em_analise")
        self.assertEqual(result[0]["admin_note"], "Conferir com RH.")

    def test_group_key_is_stable_for_same_oldest_question(self):
        first = build_knowledge_gap_suggestions(self.candidates)[0]["group_key"]
        second = build_knowledge_gap_suggestions(list(reversed(self.candidates)))[0]["group_key"]
        self.assertEqual(first, second)

    def test_examples_hide_email_and_long_number(self):
        candidate = dict(
            self.candidates[0],
            pergunta="Meu e-mail é pessoa@exemplo.com e meu telefone é (71) 99999-1234. Como incluir dependente?",
        )
        result = build_knowledge_gap_suggestions([candidate])
        rendered = result[0]["examples"][0]
        self.assertNotIn("pessoa@exemplo.com", rendered)
        self.assertNotIn("99999-1234", rendered)
        self.assertIn("[e-mail ocultado]", rendered)

    def test_invalid_threshold_is_rejected(self):
        with self.assertRaises(ValueError):
            build_knowledge_gap_suggestions(self.candidates, similarity_threshold=1.5)

    def test_empty_questions_and_invalid_recovery_status_are_ignored(self):
        rows = [
            {"pergunta": "   ", "processing_status": "encaminhar"},
            {"pergunta": "Pergunta inválida", "processing_status": "entrada_invalida"},
        ]
        self.assertEqual(build_knowledge_gap_suggestions(rows), [])

    def test_single_occurrence_is_labelled_for_monitoring(self):
        result = build_knowledge_gap_suggestions([self.candidates[0]])
        self.assertEqual(result[0]["recurrence_label"], "Ocorrência isolada")
        self.assertEqual(result[0]["occurrences"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
