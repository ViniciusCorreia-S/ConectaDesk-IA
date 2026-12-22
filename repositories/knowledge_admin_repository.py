"""Operações administrativas da base de conhecimento."""

from __future__ import annotations

from typing import Any

from services.knowledge_admin_service import validate_knowledge_article


ARTICLE_COLUMNS = (
    "id, departamento, assunto, palavras_chave, pergunta_exemplo, "
    "resposta, fonte, ativo, created_at, updated_at"
)
PAGE_SIZE = 200
MAX_ARTICLES = 10000


class KnowledgeAdminRepositoryError(RuntimeError):
    """Erro seguro ao gerenciar artigos da base de conhecimento."""


def _check_admin(role: str) -> None:
    if role != "admin":
        raise KnowledgeAdminRepositoryError(
            "Somente administradores podem gerenciar a Base de conhecimento."
        )


def _rows(response: Any) -> list[dict[str, Any]]:
    data = getattr(response, "data", None)
    if isinstance(data, dict):
        return [dict(data)]
    if isinstance(data, list):
        return [dict(row) for row in data if isinstance(row, dict)]
    return []


def _first_row(response: Any) -> dict[str, Any]:
    rows = _rows(response)
    if not rows:
        raise KnowledgeAdminRepositoryError(
            "O banco não retornou o artigo. Confira as permissões e tente novamente."
        )
    return rows[0]


def list_admin_knowledge_articles(
    client: Any,
    *,
    role: str,
    search: str = "",
    department: str = "Todos",
    active_filter: str = "Todos",
    page_size: int = PAGE_SIZE,
) -> list[dict[str, Any]]:
    """Lista ativos e inativos para administração, aplicando filtros locais."""
    _check_admin(role)
    if client is None:
        raise KnowledgeAdminRepositoryError("A conexão com o banco não está disponível.")
    if not isinstance(page_size, int) or isinstance(page_size, bool) or not 1 <= page_size <= 1000:
        raise KnowledgeAdminRepositoryError("O tamanho da página deve estar entre 1 e 1.000.")
    if department != "Todos" and department not in {
        "Recursos Humanos", "Tecnologia da Informação", "Financeiro", "Administrativo"
    }:
        raise KnowledgeAdminRepositoryError("O departamento informado não é válido.")
    if active_filter not in {"Todos", "Ativos", "Inativos"}:
        raise KnowledgeAdminRepositoryError("O filtro de situação não é válido.")
    if not isinstance(search, str) or len(search) > 200:
        raise KnowledgeAdminRepositoryError("O texto de pesquisa é muito longo.")

    articles: list[dict[str, Any]] = []
    offset = 0
    try:
        while True:
            response = (
                client.table("knowledge_articles")
                .select(ARTICLE_COLUMNS)
                .order("id")
                .range(offset, offset + page_size - 1)
                .execute()
            )
            page = _rows(response)
            articles.extend(page)
            if len(articles) > MAX_ARTICLES:
                raise RuntimeError("A base ultrapassou o limite de leitura administrativa.")
            if len(page) < page_size:
                break
            offset += page_size
    except Exception as error:
        raise KnowledgeAdminRepositoryError(
            "Não foi possível carregar os artigos. Verifique a conexão e as permissões administrativas."
        ) from error

    search_text = search.strip().casefold()
    visible: list[dict[str, Any]] = []
    for article in articles:
        if department != "Todos" and article.get("departamento") != department:
            continue
        is_active = article.get("ativo") is True
        if active_filter == "Ativos" and not is_active:
            continue
        if active_filter == "Inativos" and is_active:
            continue
        if search_text:
            searchable = " ".join(
                str(article.get(field) or "")
                for field in ("id", "departamento", "assunto", "palavras_chave", "pergunta_exemplo", "resposta", "fonte")
            ).casefold()
            if search_text not in searchable:
                continue
        visible.append(article)
    return visible


def create_knowledge_article(
    client: Any,
    *,
    role: str,
    article_data: dict[str, Any],
) -> dict[str, Any]:
    """Cria um artigo e recebe identificador sequencial gerado atomicamente no banco."""
    _check_admin(role)
    if client is None:
        raise KnowledgeAdminRepositoryError("A conexão com o banco não está disponível.")
    try:
        payload = validate_knowledge_article(article_data)
    except ValueError as error:
        raise KnowledgeAdminRepositoryError(str(error)) from error

    try:
        response = client.rpc(
            "create_knowledge_article",
            {
                "p_departamento": payload["departamento"],
                "p_assunto": payload["assunto"],
                "p_palavras_chave": payload["palavras_chave"],
                "p_pergunta_exemplo": payload["pergunta_exemplo"],
                "p_resposta": payload["resposta"],
                "p_fonte": payload["fonte"],
                "p_ativo": payload["ativo"],
            },
        ).execute()
        return _first_row(response)
    except KnowledgeAdminRepositoryError:
        raise
    except Exception as error:
        raise KnowledgeAdminRepositoryError(
            "Não foi possível cadastrar o artigo. Confira se a migração da Etapa 3.12 foi executada."
        ) from error


def update_knowledge_article(
    client: Any,
    *,
    role: str,
    article_id: str,
    article_data: dict[str, Any],
) -> dict[str, Any]:
    """Atualiza conteúdo ou situação; o identificador original permanece imutável."""
    _check_admin(role)
    if client is None:
        raise KnowledgeAdminRepositoryError("A conexão com o banco não está disponível.")
    if not isinstance(article_id, str) or not article_id.strip() or len(article_id) > 30:
        raise KnowledgeAdminRepositoryError("O identificador do artigo não é válido.")
    try:
        payload = validate_knowledge_article(article_data)
        response = (
            client.table("knowledge_articles")
            .update(payload)
            .eq("id", article_id.strip())
            .execute()
        )
        return _first_row(response)
    except KnowledgeAdminRepositoryError:
        raise
    except ValueError as error:
        raise KnowledgeAdminRepositoryError(str(error)) from error
    except Exception as error:
        raise KnowledgeAdminRepositoryError(
            "Não foi possível atualizar o artigo. Verifique as permissões e tente novamente."
        ) from error


def set_knowledge_article_active(
    client: Any,
    *,
    role: str,
    article_id: str,
    active: bool,
) -> dict[str, Any]:
    """Ativa ou desativa um artigo sem removê-lo do histórico."""
    _check_admin(role)
    if client is None:
        raise KnowledgeAdminRepositoryError("A conexão com o banco não está disponível.")
    if not isinstance(article_id, str) or not article_id.strip() or len(article_id) > 30:
        raise KnowledgeAdminRepositoryError("O identificador do artigo não é válido.")
    if not isinstance(active, bool):
        raise KnowledgeAdminRepositoryError("A situação do artigo não é válida.")
    try:
        response = (
            client.table("knowledge_articles")
            .update({"ativo": active})
            .eq("id", article_id.strip())
            .execute()
        )
        return _first_row(response)
    except KnowledgeAdminRepositoryError:
        raise
    except Exception as error:
        raise KnowledgeAdminRepositoryError(
            "Não foi possível alterar a situação do artigo. Verifique as permissões e tente novamente."
        ) from error
