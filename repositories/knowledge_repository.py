"""Acesso à base de conhecimento no Supabase, respeitando as políticas RLS.

Este módulo não cria clientes privilegiados. Recebe o cliente Supabase da sessão
Streamlit já autenticada e deixa o banco aplicar as permissões do usuário atual.
"""

from __future__ import annotations

from typing import Any

from services.knowledge_service import search_articles


ARTICLE_COLUMNS = (
    "id, departamento, assunto, palavras_chave, pergunta_exemplo, "
    "resposta, fonte, ativo, created_at, updated_at"
)


class KnowledgeRepositoryError(RuntimeError):
    """Erro seguro de leitura da base de conhecimento."""


def list_knowledge_articles(
    client: Any,
    *,
    active_only: bool = True,
) -> list[dict[str, Any]]:
    """Lista artigos visíveis para a sessão Supabase atual.

    active_only=True aplica também um filtro explícito para artigos ativos.
    active_only=False não remove o filtro no servidor: nesse caso, as políticas
    RLS continuam decidindo quais linhas o usuário autenticado pode enxergar.
    Assim, usuários comuns continuam sem acesso a artigos inativos.
    """
    if client is None:
        raise KnowledgeRepositoryError("A conexão com o banco não está disponível.")

    try:
        query = client.table("knowledge_articles").select(ARTICLE_COLUMNS)
        if active_only:
            query = query.eq("ativo", True)
        response = query.order("id").execute()
        rows = getattr(response, "data", None) or []
        return [dict(row) for row in rows if isinstance(row, dict)]
    except Exception as error:
        # Não expõe detalhes da requisição, cabeçalhos ou dados da sessão na interface.
        raise KnowledgeRepositoryError(
            "Não foi possível consultar a base de conhecimento. "
            "Verifique a conexão, o login e as permissões no Supabase."
        ) from error


def search_knowledge_base(
    client: Any,
    question: str,
    *,
    top_k: int = 3,
    min_score: float = 0.12,
    ambiguity_margin: float = 0.02,
) -> dict[str, Any]:
    """Consulta artigos ativos no Supabase e aplica a recuperação TF-IDF."""
    if not isinstance(question, str) or not question.strip():
        # A validação local evita uma chamada desnecessária ao banco.
        return search_articles(
            question,
            [],
            top_k=top_k,
            min_score=min_score,
            ambiguity_margin=ambiguity_margin,
        )

    articles = list_knowledge_articles(client, active_only=True)
    return search_articles(
        question,
        articles,
        top_k=top_k,
        min_score=min_score,
        ambiguity_margin=ambiguity_margin,
    )
