"""Testes unitários da integração entre repositório Supabase e recuperação TF-IDF.

Os testes usam um cliente simulado; os testes contra o Supabase real são feitos
pelo script scripts/validate_knowledge_permissions.py.
"""

import unittest
from types import SimpleNamespace

from repositories.knowledge_repository import (
    ARTICLE_COLUMNS,
    KnowledgeRepositoryError,
    list_knowledge_articles,
    search_knowledge_base,
)


SAMPLE_ARTICLE = {
    "id": "TI001",
    "departamento": "Tecnologia da Informação",
    "assunto": "Recuperação de senha corporativa",
    "palavras_chave": "senha; recuperar; acesso; login",
    "pergunta_exemplo": "Como recupero minha senha corporativa?",
    "resposta": "Acesse a opção de recuperação de senha.",
    "fonte": "Manual fictício de Tecnologia da Informação",
    "ativo": True,
}


class FakeQuery:
    def __init__(self, data, error=None):
        self.data = data
        self.error = error
        self.selected_columns = None
        self.filters = []
        self.order_by = None

    def select(self, columns):
        self.selected_columns = columns
        return self

    def eq(self, field, value):
        self.filters.append((field, value))
        return self

    def order(self, field):
        self.order_by = field
        return self

    def execute(self):
        if self.error:
            raise self.error
        rows = list(self.data)
        for field, value in self.filters:
            rows = [row for row in rows if row.get(field) == value]
        if self.order_by:
            rows.sort(key=lambda row: row.get(self.order_by, ""))
        return SimpleNamespace(data=rows)


class FakeTable:
    def __init__(self, data, error=None):
        self.query = FakeQuery(data, error)

    def select(self, columns):
        return self.query.select(columns)


class FakeSupabaseClient:
    def __init__(self, data, error=None):
        self.fake_table = FakeTable(data, error)

    def table(self, table_name):
        if table_name != "knowledge_articles":
            raise AssertionError(f"Tabela inesperada: {table_name}")
        return self.fake_table


class KnowledgeRepositoryTests(unittest.TestCase):
    def test_lists_only_active_articles_by_default(self):
        inactive = dict(SAMPLE_ARTICLE, id="TI002", ativo=False)
        client = FakeSupabaseClient([inactive, SAMPLE_ARTICLE])

        rows = list_knowledge_articles(client)

        self.assertEqual([row["id"] for row in rows], ["TI001"])
        self.assertEqual(client.fake_table.query.filters, [("ativo", True)])
        self.assertEqual(client.fake_table.query.selected_columns, ARTICLE_COLUMNS)
        self.assertEqual(client.fake_table.query.order_by, "id")

    def test_can_request_all_rows_visible_under_rls(self):
        inactive = dict(SAMPLE_ARTICLE, id="TI002", ativo=False)
        client = FakeSupabaseClient([SAMPLE_ARTICLE, inactive])

        rows = list_knowledge_articles(client, active_only=False)

        self.assertEqual({row["id"] for row in rows}, {"TI001", "TI002"})
        self.assertEqual(client.fake_table.query.filters, [])

    def test_wraps_database_errors_without_exposing_raw_message(self):
        client = FakeSupabaseClient([], error=RuntimeError("private database detail"))

        with self.assertRaises(KnowledgeRepositoryError) as context:
            list_knowledge_articles(client)

        self.assertNotIn("private database detail", str(context.exception))

    def test_rejects_missing_client(self):
        with self.assertRaises(KnowledgeRepositoryError):
            list_knowledge_articles(None)

    def test_search_uses_supabase_articles_and_returns_source(self):
        client = FakeSupabaseClient([SAMPLE_ARTICLE])

        result = search_knowledge_base(client, "Esqueci minha senha corporativa")

        self.assertEqual(result["status"], "matched")
        self.assertEqual(result["best_match"]["id"], "TI001")
        self.assertEqual(
            result["best_match"]["fonte"],
            "Manual fictício de Tecnologia da Informação",
        )
        self.assertEqual(client.fake_table.query.filters, [("ativo", True)])

    def test_invalid_question_does_not_query_supabase(self):
        class NoCallClient:
            def table(self, table_name):
                raise AssertionError("O banco não deveria ser consultado")

        result = search_knowledge_base(NoCallClient(), "   ")

        self.assertEqual(result["status"], "invalid_input")

    def test_repository_returns_empty_list_when_no_visible_articles(self):
        client = FakeSupabaseClient([])
        self.assertEqual(list_knowledge_articles(client), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
