"""Testes unitários do serviço de recuperação de conhecimento."""

import csv
import unittest
from pathlib import Path

from services.knowledge_service import (
    DEFAULT_AMBIGUITY_MARGIN,
    DEFAULT_MIN_SCORE,
    normalize_text,
    search_articles,
    tokenize,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = PROJECT_ROOT / "data" / "seed" / "base_conhecimento_conectadesk.csv"


def load_articles():
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as csv_file:
        return list(csv.DictReader(csv_file, delimiter=";"))


class KnowledgeServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.articles = load_articles()

    def test_loads_all_twelve_articles(self):
        self.assertEqual(len(self.articles), 12)

    def test_normalize_removes_accents_and_extra_spaces(self):
        self.assertEqual(normalize_text("  FÉRIAS   e   BENEFÍCIOS "), "ferias e beneficios")

    def test_tokenize_includes_phrase_bigram(self):
        terms = tokenize("prestação de contas")
        self.assertIn("prestacao", terms)
        self.assertIn("contas", terms)
        self.assertIn("prestacao_contas", terms)

    def test_tokenize_expands_common_synonym(self):
        terms = tokenize("devolver o valor que gastei")
        self.assertIn("devolver", terms)
        self.assertIn("reembolso", terms)
        self.assertIn("gastei", terms)
        self.assertIn("despesa", terms)

    def test_all_example_questions_retrieve_their_own_article(self):
        for article in self.articles:
            with self.subTest(article_id=article["id"]):
                result = search_articles(article["pergunta_exemplo"], self.articles)
                self.assertEqual(result["status"], "matched")
                self.assertEqual(result["best_match"]["id"], article["id"])

    def test_paraphrase_about_password_retrieves_ti001(self):
        result = search_articles(
            "Esqueci a senha que uso para entrar no sistema da empresa.", self.articles
        )
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["best_match"]["id"], "TI001")

    def test_paraphrase_about_vacation_retrieves_rh001(self):
        result = search_articles(
            "Quero agendar meu período de descanso do trabalho.", self.articles
        )
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["best_match"]["id"], "RH001")

    def test_paraphrase_about_room_retrieves_adm002(self):
        result = search_articles(
            "Preciso agendar um espaço para fazer uma reunião.", self.articles
        )
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["best_match"]["id"], "ADM002")

    def test_lexical_synonyms_help_find_reimbursement_article(self):
        result = search_articles(
            "Quero devolver um valor que gastei no trabalho.", self.articles
        )
        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["best_match"]["id"], "FIN003")

    def test_unknown_question_returns_no_match(self):
        result = search_articles(
            "Qual é a política de licença para estudos no exterior?", self.articles
        )
        self.assertEqual(result["status"], "no_match")
        self.assertIsNone(result["best_match"])

    def test_empty_question_is_invalid(self):
        result = search_articles("   ", self.articles)
        self.assertEqual(result["status"], "invalid_input")
        self.assertEqual(result["results"], [])

    def test_question_with_only_stopwords_is_invalid(self):
        result = search_articles("como de para e", self.articles)
        self.assertEqual(result["status"], "invalid_input")

    def test_inactive_articles_are_ignored(self):
        articles = [dict(article, ativo=False) for article in self.articles]
        result = search_articles("Como recupero minha senha corporativa?", articles)
        self.assertEqual(result["status"], "no_match")

    def test_results_are_ranked_in_descending_score_order(self):
        result = search_articles("Como recupero minha senha corporativa?", self.articles)
        scores = [item["score"] for item in result["results"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_results_include_article_source(self):
        result = search_articles("Como recupero minha senha corporativa?", self.articles)
        self.assertEqual(result["best_match"]["fonte"], "Manual fictício de Tecnologia da Informação")

    def test_top_k_limits_visible_results(self):
        result = search_articles("Como recupero minha senha corporativa?", self.articles, top_k=2)
        self.assertEqual(len(result["results"]), 2)

    def test_invalid_search_parameters_raise_value_error(self):
        with self.assertRaises(ValueError):
            search_articles("pergunta válida", self.articles, top_k=0)
        with self.assertRaises(ValueError):
            search_articles("pergunta válida", self.articles, min_score=1.2)
        with self.assertRaises(ValueError):
            search_articles("pergunta válida", self.articles, ambiguity_margin=-0.1)

    def test_low_threshold_does_not_automatically_select_when_ambiguous(self):
        # Constrói dois artigos quase idênticos para verificar o bloqueio de empate.
        articles = [
            {
                "id": "A001", "departamento": "TI", "assunto": "Acesso ao sistema",
                "palavras_chave": "acesso; sistema; login", "pergunta_exemplo": "Como acesso o sistema?",
                "resposta": "Orientação fictícia.", "fonte": "Manual A", "ativo": True,
            },
            {
                "id": "A002", "departamento": "TI", "assunto": "Acesso ao sistema",
                "palavras_chave": "acesso; sistema; login", "pergunta_exemplo": "Como acesso o sistema?",
                "resposta": "Outra orientação fictícia.", "fonte": "Manual B", "ativo": True,
            },
        ]
        result = search_articles(
            "Como acesso o sistema?", articles,
            min_score=DEFAULT_MIN_SCORE,
            ambiguity_margin=DEFAULT_AMBIGUITY_MARGIN,
        )
        self.assertEqual(result["status"], "ambiguous")
        self.assertIsNone(result["best_match"])
        self.assertEqual(len(result["results"]), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
