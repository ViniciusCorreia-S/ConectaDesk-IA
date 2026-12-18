"""Persistência de atendimentos no Supabase, respeitando as políticas RLS."""

from __future__ import annotations

from typing import Any


REQUEST_COLUMNS = (
    "id, protocolo, user_id, pergunta, resposta, status, departamento, "
    "artigo_id, fonte, created_at, updated_at"
)

ALLOWED_STATUSES = {
    "respondido",
    "fallback_base",
    "encaminhar",
    "esclarecer",
    "erro_base",
    "erro_api",
    "incompleto",
    "entrada_invalida",
}


class ServiceRequestRepositoryError(RuntimeError):
    """Erro seguro ao salvar ou consultar um atendimento."""


def create_service_request(
    client: Any,
    user_id: str,
    question: str,
    result: dict[str, Any],
) -> dict[str, Any]:
    """Registra pergunta, resposta, estado e referência do artigo utilizado.

    O protocolo é gerado no PostgreSQL. O user_id enviado é novamente validado
    pela política RLS, que exige que corresponda a auth.uid().
    """
    if client is None:
        raise ServiceRequestRepositoryError("A conexão com o banco não está disponível.")
    if not str(user_id or "").strip():
        raise ServiceRequestRepositoryError("Não foi possível identificar o usuário autenticado.")
    if not isinstance(question, str) or not question.strip():
        raise ServiceRequestRepositoryError("A pergunta do atendimento está vazia.")
    if not isinstance(result, dict):
        raise ServiceRequestRepositoryError("O resultado do atendimento é inválido.")

    status = str(result.get("status") or "erro_api").strip()
    if status not in ALLOWED_STATUSES:
        raise ServiceRequestRepositoryError("O status do atendimento não é reconhecido.")

    source = result.get("fonte") if isinstance(result.get("fonte"), dict) else {}
    payload = {
        "user_id": str(user_id).strip(),
        "pergunta": question.strip(),
        "resposta": str(result.get("resposta") or "").strip(),
        "status": status,
        "departamento": str(source.get("departamento") or "").strip() or None,
        "artigo_id": str(source.get("id") or "").strip() or None,
        "fonte": str(source.get("fonte") or "").strip() or None,
    }

    try:
        response = client.table("service_requests").insert(payload).execute()
        rows = getattr(response, "data", None) or []
        if not rows or not isinstance(rows[0], dict):
            raise RuntimeError("O banco não retornou o registro criado.")
        saved = dict(rows[0])
        if not saved.get("protocolo"):
            raise RuntimeError("O banco não retornou o protocolo.")
        return saved
    except Exception as error:
        raise ServiceRequestRepositoryError(
            "Não foi possível salvar o atendimento. Verifique a conexão e as permissões no Supabase."
        ) from error


def list_user_service_requests(
    client: Any,
    user_id: str,
    *,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Lista os atendimentos do usuário autenticado, do mais recente ao mais antigo."""
    if client is None:
        raise ServiceRequestRepositoryError("A conexão com o banco não está disponível.")
    if not str(user_id or "").strip():
        raise ServiceRequestRepositoryError("Não foi possível identificar o usuário autenticado.")
    if not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ServiceRequestRepositoryError("O limite de registros deve estar entre 1 e 100.")

    try:
        response = (
            client.table("service_requests")
            .select(REQUEST_COLUMNS)
            .eq("user_id", str(user_id).strip())
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        rows = getattr(response, "data", None) or []
        return [dict(row) for row in rows if isinstance(row, dict)]
    except Exception as error:
        raise ServiceRequestRepositoryError(
            "Não foi possível consultar seus atendimentos. Verifique a conexão e as permissões no Supabase."
        ) from error
