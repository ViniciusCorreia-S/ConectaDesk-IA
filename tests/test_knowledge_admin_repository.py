import unittest
from types import SimpleNamespace

from repositories.knowledge_admin_repository import (
    KnowledgeAdminRepositoryError,
    create_knowledge_article,
    list_admin_knowledge_articles,
    set_knowledge_article_active,
    update_knowledge_article,
)


VALID_ARTICLE = {
    "departamento": "Recursos Humanos",
    "assunto": "Inclusão de dependentes",
    "palavras_chave": "dependente; plano; saúde",
    "pergunta_exemplo": "Como incluir um dependente?",
    "resposta": "Siga o procedimento aprovado pelo RH.",
    "fonte": "Manual fictício de Recursos Humanos",
    "ativo": True,
}


class FakeQuery:
    def __init__(self, table):
        self.table = table
        self.filters = []
        self.offset = 0
        self.end = 999
        self.payload = None
        self.operation = "select"

    def select(self, columns):
        self.columns = columns
        self.operation = "select"
        return self

    def order(self, field):
        self.order_field = field
        return self

    def range(self, start, end):
        self.offset, self.end = start, end
        return self

    def eq(self, field, value):
        self.filters.append((field, value))
        return self

    def update(self, payload):
        self.payload = payload
        self.operation = "update"
        return self

    def execute(self):
        if self.table.error:
            raise self.table.error
        rows = list(self.table.rows)
        for field, value in self.filters:
            rows = [row for row in rows if row.get(field) == value]
        if self.operation == "update":
            for row in rows:
                row.update(self.payload)
            return SimpleNamespace(data=rows)
        rows.sort(key=lambda row: row.get("id", ""))
        return SimpleNamespace(data=rows[self.offset:self.end + 1])


class FakeTable:
    def __init__(self, rows, error=None):
        self.rows = rows
        self.error = error
        self.query = FakeQuery(self)

    def select(self, columns):
        return self.query.select(columns)

    def update(self, payload):
        return self.query.update(payload)


class FakeRpc:
    def __init__(self, response):
        self.response = response

    def execute(self):
        return self.response


class FakeClient:
    def __init__(self, rows=None, error=None, rpc_data=None):
        self.fake_table = FakeTable(list(rows or []), error)
        self.rpc_name = None
        self.rpc_params = None
        self.rpc_data = rpc_data

    def table(self, name):
        if name != "knowledge_articles":
            raise AssertionError(f"Tabela inesperada: {name}")
        return self.fake_table

    def rpc(self, name, params):
        self.rpc_name = name
        self.rpc_params = params
        return FakeRpc(SimpleNamespace(data=self.rpc_data))


class KnowledgeAdminRepositoryTests(unittest.TestCase):
    def test_lists_articles_including_inactive_for_admin(self):
        rows = [
            dict(VALID_ARTICLE, id="RH001", ativo=True),
            dict(VALID_ARTICLE, id="RH002", ativo=False, assunto="Artigo inativo"),
        ]
        client = FakeClient(rows)
        result = list_admin_knowledge_articles(client, role="admin")
        self.assertEqual(len(result), 2)
        self.assertEqual(client.fake_table.query.offset, 0)

    def test_filters_articles_by_search_department_and_status(self):
        rows = [
            dict(VALID_ARTICLE, id="RH001", ativo=True),
            dict(VALID_ARTICLE, id="TI001", departamento="Tecnologia da Informação", ativo=False),
            dict(VALID_ARTICLE, id="FIN001", departamento="Financeiro", assunto="Reembolso", ativo=True),
        ]
        client = FakeClient(rows)
        result = list_admin_knowledge_articles(
            client, role="admin", search="reembolso", department="Financeiro", active_filter="Ativos"
        )
        self.assertEqual([row["id"] for row in result], ["FIN001"])

    def test_rejects_non_admin_before_database_access(self):
        client = FakeClient()
        with self.assertRaises(KnowledgeAdminRepositoryError):
            list_admin_knowledge_articles(client, role="user")
        self.assertEqual(client.fake_table.query.offset, 0)

    def test_rejects_invalid_filter(self):
        with self.assertRaises(KnowledgeAdminRepositoryError):
            list_admin_knowledge_articles(FakeClient(), role="admin", active_filter="Removidos")

    def test_create_calls_database_function_and_returns_generated_id(self):
        generated = dict(VALID_ARTICLE, id="RH004", created_at="now")
        client = FakeClient(rpc_data=[generated])
        result = create_knowledge_article(client, role="admin", article_data=VALID_ARTICLE)
        self.assertEqual(client.rpc_name, "create_knowledge_article")
        self.assertEqual(client.rpc_params["p_departamento"], "Recursos Humanos")
        self.assertEqual(result["id"], "RH004")

    def test_create_rejects_non_admin_before_rpc(self):
        client = FakeClient()
        with self.assertRaises(KnowledgeAdminRepositoryError):
            create_knowledge_article(client, role="attendant", article_data=VALID_ARTICLE)
        self.assertIsNone(client.rpc_name)

    def test_create_rejects_invalid_payload_before_rpc(self):
        client = FakeClient()
        with self.assertRaises(KnowledgeAdminRepositoryError):
            create_knowledge_article(client, role="admin", article_data=dict(VALID_ARTICLE, resposta=""))
        self.assertIsNone(client.rpc_name)

    def test_update_changes_article_without_changing_identifier(self):
        row = dict(VALID_ARTICLE, id="RH001")
        client = FakeClient([row])
        changed = dict(VALID_ARTICLE, assunto="Assunto atualizado", ativo=False)
        result = update_knowledge_article(client, role="admin", article_id="RH001", article_data=changed)
        self.assertEqual(result["id"], "RH001")
        self.assertEqual(result["assunto"], "Assunto atualizado")
        self.assertFalse(result["ativo"])

    def test_deactivation_updates_active_flag_without_deleting_row(self):
        row = dict(VALID_ARTICLE, id="RH001", ativo=True)
        client = FakeClient([row])
        result = set_knowledge_article_active(client, role="admin", article_id="RH001", active=False)
        self.assertFalse(result["ativo"])
        self.assertEqual(len(client.fake_table.rows), 1)

    def test_rejects_invalid_activation_flag(self):
        with self.assertRaises(KnowledgeAdminRepositoryError):
            set_knowledge_article_active(FakeClient(), role="admin", article_id="RH001", active="false")

    def test_wraps_database_errors_without_exposing_details(self):
        client = FakeClient(error=RuntimeError("private database detail"))
        with self.assertRaises(KnowledgeAdminRepositoryError) as context:
            list_admin_knowledge_articles(client, role="admin")
        self.assertNotIn("private database detail", str(context.exception))

    def test_rejects_missing_client(self):
        with self.assertRaises(KnowledgeAdminRepositoryError):
            list_admin_knowledge_articles(None, role="admin")


if __name__ == "__main__":
    unittest.main(verbosity=2)
