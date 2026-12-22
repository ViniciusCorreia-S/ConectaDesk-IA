"""Consultas e revisão administrativa das lacunas de conhecimento."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from repositories.knowledge_repository import list_knowledge_articles


CANDIDATE_COLUMNS = "id, pergunta, departamento, processing_status, status, created_at"
REVIEW_COLUMNS = (
    "group_key, canonical_question, status, admin_note, reviewed_by, created_at, updated_at"
)
ALLOWED_REVIEW_STATUSES = {"pendente", "em_analise", "artigo_cadastrado", "descartada"}
MAX_NOTE_LENGTH = 1000
PAGE_SIZE = 500
MAX_ROWS = 20000


class KnowledgeGapRepositoryError(RuntimeError):
    """Erro seguro ao consultar ou revisar lacunas de conhecimento."""


def _check_admin(role: str) -> None:
    if role != "admin":
        raise KnowledgeGapRepositoryError("Somente administradores podem acessar as dúvidas sem resposta.")


def list_knowledge_gap_candidates(
    client: Any,
    *,
    role: str,
    start_at: datetime | str | None = None,
    page_size: int = PAGE_SIZE,
) -> list[dict[str, Any]]:
    """Carrega somente perguntas cuja recuperação original não encontrou artigo.

    A consulta retorna apenas campos necessários à análise; não carrega nome,
    e-mail ou identificador do funcionário para a tela administrativa.
    """
    _check_admin(role)
    if client is None:
        raise KnowledgeGapRepositoryError("A conexão com o banco não está disponível.")
    if not isinstance(page_size, int) or isinstance(page_size, bool) or not 1 <= page_size <= 1000:
        raise KnowledgeGapRepositoryError("O tamanho da página deve estar entre 1 e 1.000.")
    if isinstance(start_at, datetime):
        if start_at.tzinfo is None:
            raise KnowledgeGapRepositoryError("A data precisa conter informação de fuso horário.")
        date_value = start_at.isoformat()
    elif isinstance(start_at, str) and start_at.strip():
        date_value = start_at.strip()
    elif start_at is None:
        date_value = None
    else:
        raise KnowledgeGapRepositoryError("O período informado não é válido.")

    rows: list[dict[str, Any]] = []
    offset = 0
    try:
        while True:
            query = (
                client.table("service_requests")
                .select(CANDIDATE_COLUMNS)
                .eq("processing_status", "encaminhar")
                .order("created_at", desc=False)
            )
            if date_value:
                query = query.gte("created_at", date_value)
            response = query.range(offset, offset + page_size - 1).execute()
            page = getattr(response, "data", None) or []
            if not isinstance(page, list):
                raise RuntimeError("Formato de dados inesperado.")
            rows.extend(dict(row) for row in page if isinstance(row, dict))
            if len(rows) > MAX_ROWS:
                raise RuntimeError("O histórico ultrapassou o limite de análise.")
            if len(page) < page_size:
                break
            offset += page_size
        return rows
    except Exception as error:
        raise KnowledgeGapRepositoryError(
            "Não foi possível carregar as perguntas sem correspondência. "
            "Verifique se a migração da Etapa 3.11 foi executada e as permissões do Supabase."
        ) from error


def list_knowledge_gap_reviews(client: Any, *, role: str, limit: int = 5000) -> list[dict[str, Any]]:
    _check_admin(role)
    if client is None:
        raise KnowledgeGapRepositoryError("A conexão com o banco não está disponível.")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 10000:
        raise KnowledgeGapRepositoryError("O limite de revisões deve estar entre 1 e 10.000.")
    try:
        response = (
            client.table("knowledge_gap_reviews")
            .select(REVIEW_COLUMNS)
            .order("updated_at", desc=True)
            .limit(limit)
            .execute()
        )
        rows = getattr(response, "data", None) or []
        return [dict(row) for row in rows if isinstance(row, dict)]
    except Exception as error:
        raise KnowledgeGapRepositoryError(
            "Não foi possível carregar as revisões das lacunas. Verifique a migração e as permissões administrativas."
        ) from error


def load_knowledge_gap_data(
    client: Any,
    *,
    role: str,
    start_at: datetime | str | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Carrega candidatos, revisões e artigos ativos para recalcular lacunas atuais."""
    _check_admin(role)
    try:
        candidates = list_knowledge_gap_candidates(
            client, role=role, start_at=start_at
        )
        reviews = list_knowledge_gap_reviews(client, role=role)
        articles = list_knowledge_articles(client, active_only=True)
        return {"candidates": candidates, "reviews": reviews, "articles": articles}
    except Exception as error:
        if isinstance(error, KnowledgeGapRepositoryError):
            raise
        raise KnowledgeGapRepositoryError(
            "Não foi possível consultar a Base de conhecimento e as dúvidas sem resposta. "
            "Verifique as migrações e permissões no Supabase."
        ) from error


def save_knowledge_gap_review(
    client: Any,
    *,
    role: str,
    admin_id: str,
    group_key: str,
    canonical_question: str,
    status: str,
    admin_note: str = "",
) -> dict[str, Any]:
    _check_admin(role)
    if client is None:
        raise KnowledgeGapRepositoryError("A conexão com o banco não está disponível.")
    if not isinstance(group_key, str) or len(group_key) != 64 or any(
        char not in "0123456789abcdef" for char in group_key
    ):
        raise KnowledgeGapRepositoryError("A identificação da sugestão não é válida.")
    if not isinstance(canonical_question, str) or not canonical_question.strip():
        raise KnowledgeGapRepositoryError("A pergunta de referência não é válida.")
    if len(canonical_question.strip()) > 1000:
        raise KnowledgeGapRepositoryError("A pergunta de referência excede o limite permitido.")
    if status not in ALLOWED_REVIEW_STATUSES:
        raise KnowledgeGapRepositoryError("A situação de revisão não é válida.")
    if not isinstance(admin_note, str) or len(admin_note.strip()) > MAX_NOTE_LENGTH:
        raise KnowledgeGapRepositoryError("A observação deve ter no máximo 1.000 caracteres.")
    if not str(admin_id or "").strip():
        raise KnowledgeGapRepositoryError("Não foi possível identificar o administrador.")

    payload = {
        "group_key": group_key,
        "canonical_question": canonical_question.strip(),
        "status": status,
        "admin_note": admin_note.strip() or None,
        "reviewed_by": str(admin_id).strip(),
    }
    try:
        response = client.table("knowledge_gap_reviews").upsert(
            payload, on_conflict="group_key"
        ).execute()
        rows = getattr(response, "data", None) or []
        if rows and isinstance(rows[0], dict):
            return dict(rows[0])
        return payload
    except Exception as error:
        raise KnowledgeGapRepositoryError(
            "Não foi possível salvar a revisão. Verifique as permissões no Supabase."
        ) from error
