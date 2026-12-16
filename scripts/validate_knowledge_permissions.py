"""Valida consultas e políticas RLS da base de conhecimento no Supabase real.

O script pede credenciais pelo terminal (getpass), não as grava em arquivos e
cria temporariamente dois artigos de teste usando a conta administradora.
Os registros temporários são removidos ao final, inclusive em caso de falha.

Pré-requisitos:
- .streamlit/secrets.toml com SUPABASE_URL e SUPABASE_ANON_KEY;
- uma conta com role=admin;
- uma segunda conta confirmada com role=user;
- executar no terminal na raiz do projeto.
"""

from __future__ import annotations

import getpass
import sys
import tomllib
import uuid
from pathlib import Path
from typing import Any

from supabase import create_client

from repositories.knowledge_repository import list_knowledge_articles


ROOT = Path(__file__).resolve().parents[1]
SECRETS_FILE = ROOT / ".streamlit" / "secrets.toml"
EXPECTED_BASE_IDS = {
    "RH001", "RH002", "RH003",
    "TI001", "TI002", "TI003",
    "FIN001", "FIN002", "FIN003",
    "ADM001", "ADM002", "ADM003",
}


def load_project_config() -> tuple[str, str]:
    if not SECRETS_FILE.is_file():
        raise RuntimeError(
            "Arquivo .streamlit/secrets.toml não encontrado na raiz do projeto."
        )
    with SECRETS_FILE.open("rb") as secrets_file:
        values = tomllib.load(secrets_file)
    url = str(values.get("SUPABASE_URL", "")).strip()
    key = str(values.get("SUPABASE_ANON_KEY", "")).strip()
    if not url or not key:
        raise RuntimeError(
            "SUPABASE_URL ou SUPABASE_ANON_KEY não foi configurada em secrets.toml."
        )
    if key.startswith("sb_secret_"):
        raise RuntimeError(
            "Use a chave publicável/anon. Não execute este teste com sb_secret_."
        )
    return url, key


def login_user(url: str, key: str, label: str, expected_role: str):
    print(f"\nConta de {label}")
    email = input("E-mail: ").strip().lower()
    password = getpass.getpass("Senha (não será exibida): ")
    client = create_client(url, key)
    response = client.auth.sign_in_with_password(
        {"email": email, "password": password}
    )
    user = getattr(response, "user", None)
    if not user:
        raise RuntimeError(f"Não foi possível autenticar a conta de {label}.")

    profile_response = (
        client.table("profiles")
        .select("role")
        .eq("id", str(user.id))
        .limit(1)
        .execute()
    )
    profiles = profile_response.data or []
    if not profiles or profiles[0].get("role") != expected_role:
        raise RuntimeError(
            f"A conta de {label} precisa possuir role='{expected_role}'. "
            "Confira o perfil no Supabase antes de continuar."
        )
    print(f"[OK] Login e perfil '{expected_role}' confirmados.")
    return client


def select_rows(client: Any, article_id: str) -> list[dict[str, Any]]:
    response = (
        client.table("knowledge_articles")
        .select("id, assunto, ativo")
        .eq("id", article_id)
        .execute()
    )
    return response.data or []


def assert_condition(condition: bool, success: str, failure: str) -> None:
    if not condition:
        raise AssertionError(failure)
    print(f"[OK] {success}")


def run_validation() -> int:
    url, key = load_project_config()
    print("Validação real das consultas e políticas RLS — ConectaDesk IA")
    print("As senhas serão solicitadas pelo terminal e não serão armazenadas.")

    # Uma chave publicável sem sessão não deve ler a tabela protegida.
    anonymous_client = create_client(url, key)
    anonymous_was_denied = False
    try:
        anonymous_client.table("knowledge_articles").select("id").limit(1).execute()
    except Exception:
        anonymous_was_denied = True
    assert_condition(
        anonymous_was_denied,
        "Visitante não autenticado não consegue consultar a base.",
        "A consulta anônima não foi bloqueada como esperado; confira os GRANTs e RLS.",
    )

    admin_client = login_user(url, key, "administrador", "admin")
    user_client = login_user(url, key, "usuário comum", "user")

    admin_before = list_knowledge_articles(admin_client, active_only=False)
    admin_ids = {article["id"] for article in admin_before}
    assert_condition(
        EXPECTED_BASE_IDS.issubset(admin_ids),
        "Administrador consultou os 12 procedimentos originais.",
        "A consulta administrativa não encontrou todos os 12 artigos esperados.",
    )

    print(
        "\nO teste seguinte criará temporariamente dois artigos (um ativo e um "
        "inativo), verificará as permissões e os removerá ao final."
    )
    consent = input("Autoriza criar e remover esses dois registros temporários? (s/n): ")
    if consent.strip().lower() not in {"s", "sim"}:
        print("Teste de escrita cancelado. Nenhum artigo temporário foi criado.")
        return 2

    suffix = uuid.uuid4().hex[:8].upper()
    active_id = f"TSTACT{suffix}"
    inactive_id = f"TSTINA{suffix}"
    denied_insert_id = f"TSTDEN{suffix}"

    def temporary_article(article_id: str, active: bool) -> dict[str, Any]:
        return {
            "id": article_id,
            "departamento": "Teste de permissões",
            "assunto": f"Artigo temporário {article_id}",
            "palavras_chave": "teste; permissao; rls",
            "pergunta_exemplo": "Este artigo é utilizado somente para validar as permissões?",
            "resposta": "Registro temporário de validação, removido ao final do teste.",
            "fonte": "Teste automatizado temporário",
            "ativo": active,
        }

    try:
        admin_client.table("knowledge_articles").insert(
            [temporary_article(active_id, True), temporary_article(inactive_id, False)]
        ).execute()
        print("[OK] Administrador inseriu artigos temporários ativo e inativo.")

        admin_all = list_knowledge_articles(admin_client, active_only=False)
        admin_all_ids = {article["id"] for article in admin_all}
        assert_condition(
            {active_id, inactive_id}.issubset(admin_all_ids),
            "Administrador consegue consultar artigos ativos e inativos.",
            "Administrador não conseguiu visualizar ambos os artigos temporários.",
        )

        user_visible = list_knowledge_articles(user_client, active_only=False)
        user_visible_ids = {article["id"] for article in user_visible}
        assert_condition(
            EXPECTED_BASE_IDS.issubset(user_visible_ids),
            "Usuário comum consulta os 12 procedimentos originais.",
            "A consulta do usuário comum não encontrou todos os artigos ativos esperados.",
        )
        assert_condition(
            active_id in user_visible_ids and inactive_id not in user_visible_ids,
            "Usuário comum visualiza o artigo ativo, mas não o inativo (RLS).",
            "A política RLS não restringiu corretamente os artigos inativos.",
        )

        insert_denied = False
        try:
            user_client.table("knowledge_articles").insert(
                temporary_article(denied_insert_id, True)
            ).execute()
        except Exception:
            insert_denied = True
        denied_insert_rows = select_rows(admin_client, denied_insert_id)
        assert_condition(
            insert_denied and not denied_insert_rows,
            "Usuário comum não consegue inserir artigos.",
            "A política permitiu ou não bloqueou claramente a inserção pelo usuário comum.",
        )

        update_response = (
            user_client.table("knowledge_articles")
            .update({"assunto": "ALTERAÇÃO NÃO AUTORIZADA"})
            .eq("id", active_id)
            .select("id")
            .execute()
        )
        update_rows = getattr(update_response, "data", None) or []
        admin_after_update_attempt = select_rows(admin_client, active_id)
        assert_condition(
            not update_rows
            and admin_after_update_attempt
            and admin_after_update_attempt[0]["assunto"]
            == f"Artigo temporário {active_id}",
            "Usuário comum não consegue editar artigos.",
            "A tentativa de edição alterou ou retornou um artigo protegido.",
        )

        delete_response = (
            user_client.table("knowledge_articles")
            .delete()
            .eq("id", active_id)
            .select("id")
            .execute()
        )
        delete_rows = getattr(delete_response, "data", None) or []
        admin_after_delete_attempt = select_rows(admin_client, active_id)
        assert_condition(
            not delete_rows and bool(admin_after_delete_attempt),
            "Usuário comum não consegue excluir artigos.",
            "A tentativa de exclusão removeu ou retornou um artigo protegido.",
        )

        update_admin = (
            admin_client.table("knowledge_articles")
            .update({"assunto": f"Artigo temporário atualizado {active_id}"})
            .eq("id", active_id)
            .select("id, assunto")
            .execute()
        )
        assert_condition(
            bool(getattr(update_admin, "data", None)),
            "Administrador consegue editar artigos.",
            "Administrador não conseguiu editar o artigo temporário.",
        )

        delete_admin = (
            admin_client.table("knowledge_articles")
            .delete()
            .in_("id", [active_id, inactive_id])
            .select("id")
            .execute()
        )
        deleted_ids = {row["id"] for row in (getattr(delete_admin, "data", None) or [])}
        assert_condition(
            {active_id, inactive_id}.issubset(deleted_ids),
            "Administrador consegue excluir artigos temporários.",
            "Administrador não conseguiu remover os artigos temporários.",
        )

        # Consulta real do repositório + TF-IDF com os dados do Supabase.
        from repositories.knowledge_repository import search_knowledge_base

        search_result = search_knowledge_base(
            user_client, "Esqueci a senha que utilizo para acessar a empresa."
        )
        assert_condition(
            search_result.get("status") == "matched"
            and search_result.get("best_match", {}).get("id") == "TI001",
            "Busca real no Supabase recuperou TI001 para a pergunta reformulada.",
            "A busca real não recuperou o procedimento TI001 esperado.",
        )

        print("\nRESULTADO: todos os testes de consulta e permissões passaram.")
        return 0
    finally:
        # Limpeza adicional: caso qualquer teste falhe, remove o que ainda existir.
        try:
            admin_client.table("knowledge_articles").delete().in_(
                "id", [active_id, inactive_id, denied_insert_id]
            ).execute()
        except Exception:
            print(
                "[AVISO] Não foi possível confirmar a limpeza automática dos registros "
                "temporários. Confira os IDs TSTACT/TSTINA/TSTDEN no Supabase."
            )
        try:
            admin_client.auth.sign_out({"scope": "local"})
        except Exception:
            pass
        try:
            user_client.auth.sign_out({"scope": "local"})
        except Exception:
            pass


if __name__ == "__main__":
    try:
        raise SystemExit(run_validation())
    except KeyboardInterrupt:
        print("\nValidação interrompida pelo usuário.")
        raise SystemExit(130)
    except Exception as error:
        print(f"\nFALHA NA VALIDAÇÃO: {error}")
        print(
            "Confira os papéis das duas contas, as políticas RLS e a conexão. "
            "Nenhuma senha foi gravada pelo script."
        )
        raise SystemExit(1)
