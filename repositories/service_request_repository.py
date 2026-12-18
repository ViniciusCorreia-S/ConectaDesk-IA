"""Persistência de atendimentos e operações da fila humana no Supabase."""

from __future__ import annotations

from typing import Any


REQUEST_COLUMNS = (
    "id, protocolo, user_id, solicitante_nome, pergunta, resposta, status, departamento, "
    "artigo_id, fonte, assigned_to, assigned_at, resumo_atendimento, closed_at, "
    "closed_by, created_at, updated_at"
)
MESSAGE_COLUMNS = "id, request_id, sender_id, sender_role, message, created_at"
OPEN_SUPPORT_STATUSES = ("encaminhar", "em_atendimento", "aguardando_usuario")

ALLOWED_STATUSES = {
    "respondido",
    "fallback_base",
    "encaminhar",
    "esclarecer",
    "erro_base",
    "erro_api",
    "incompleto",
    "entrada_invalida",
    "em_atendimento",
    "aguardando_usuario",
    "encerrado",
}


class ServiceRequestRepositoryError(RuntimeError):
    """Erro seguro ao salvar, consultar ou atualizar um atendimento."""


def _rpc_row(response: Any) -> dict[str, Any]:
    data = getattr(response, "data", None)
    if isinstance(data, list) and data:
        data = data[0]
    if isinstance(data, dict):
        return dict(data)
    raise RuntimeError("O banco não retornou o resultado esperado.")


def create_service_request(
    client: Any,
    user_id: str,
    question: str,
    result: dict[str, Any],
) -> dict[str, Any]:
    """Registra a pergunta; o protocolo e o nome do solicitante são definidos no banco."""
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
    """Lista os atendimentos do funcionário autenticado, do mais recente ao mais antigo."""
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


def list_support_requests(
    client: Any,
    *,
    limit: int = 100,
) -> list[dict[str, Any]]:
    """Lista solicitações abertas visíveis à equipe de suporte, respeitando RLS."""
    if client is None:
        raise ServiceRequestRepositoryError("A conexão com o banco não está disponível.")
    if not isinstance(limit, int) or not 1 <= limit <= 200:
        raise ServiceRequestRepositoryError("O limite da fila deve estar entre 1 e 200.")
    try:
        response = (
            client.table("service_requests")
            .select(REQUEST_COLUMNS)
            .in_("status", list(OPEN_SUPPORT_STATUSES))
            .order("created_at", desc=False)
            .limit(limit)
            .execute()
        )
        rows = getattr(response, "data", None) or []
        return [dict(row) for row in rows if isinstance(row, dict)]
    except Exception as error:
        raise ServiceRequestRepositoryError(
            "Não foi possível carregar a fila. Verifique seu perfil e as permissões no Supabase."
        ) from error


def list_service_request_messages(client: Any, request_id: str) -> list[dict[str, Any]]:
    """Lista mensagens de um protocolo; a RLS valida se o usuário pode vê-las."""
    if client is None or not str(request_id or "").strip():
        raise ServiceRequestRepositoryError("Não foi possível identificar o atendimento.")
    try:
        response = (
            client.table("service_request_messages")
            .select(MESSAGE_COLUMNS)
            .eq("request_id", str(request_id).strip())
            .order("created_at", desc=False)
            .limit(100)
            .execute()
        )
        rows = getattr(response, "data", None) or []
        return [dict(row) for row in rows if isinstance(row, dict)]
    except Exception as error:
        raise ServiceRequestRepositoryError(
            "Não foi possível carregar as mensagens deste atendimento."
        ) from error


def claim_service_request(client: Any, request_id: str) -> dict[str, Any]:
    """Assume atomicamente um atendimento ainda não atribuído."""
    if client is None or not str(request_id or "").strip():
        raise ServiceRequestRepositoryError("Não foi possível identificar o atendimento.")
    try:
        response = client.rpc(
            "claim_service_request", {"p_request_id": str(request_id).strip()}
        ).execute()
        return _rpc_row(response)
    except Exception as error:
        raise ServiceRequestRepositoryError(
            "Não foi possível assumir o atendimento. Ele pode já ter sido assumido por outra pessoa."
        ) from error


def post_service_request_message(
    client: Any,
    request_id: str,
    message: str,
) -> dict[str, Any]:
    """Registra uma mensagem do funcionário ou atendente por função validada no banco."""
    if client is None or not str(request_id or "").strip():
        raise ServiceRequestRepositoryError("Não foi possível identificar o atendimento.")
    if not isinstance(message, str) or not message.strip():
        raise ServiceRequestRepositoryError("Digite uma mensagem antes de enviar.")
    if len(message.strip()) > 4000:
        raise ServiceRequestRepositoryError("A mensagem deve possuir no máximo 4.000 caracteres.")
    try:
        response = client.rpc(
            "post_service_request_message",
            {"p_request_id": str(request_id).strip(), "p_message": message.strip()},
        ).execute()
        return _rpc_row(response)
    except Exception as error:
        raise ServiceRequestRepositoryError(
            "Não foi possível enviar a mensagem. Verifique se o atendimento continua aberto."
        ) from error


def save_service_request_summary(
    client: Any,
    request_id: str,
    summary: str,
) -> dict[str, Any]:
    """Salva o resumo produzido pela IA somente para o responsável pelo chamado ou admin."""
    if client is None or not str(request_id or "").strip():
        raise ServiceRequestRepositoryError("Não foi possível identificar o atendimento.")
    if not isinstance(summary, str) or not 15 <= len(summary.strip()) <= 1200:
        raise ServiceRequestRepositoryError("O resumo deve possuir entre 15 e 1.200 caracteres.")
    try:
        response = client.rpc(
            "save_service_request_summary",
            {"p_request_id": str(request_id).strip(), "p_summary": summary.strip()},
        ).execute()
        return _rpc_row(response)
    except Exception as error:
        raise ServiceRequestRepositoryError(
            "Não foi possível salvar o resumo do atendimento."
        ) from error


def close_service_request(client: Any, request_id: str) -> dict[str, Any]:
    """Encerra o atendimento por operação autorizada no banco."""
    if client is None or not str(request_id or "").strip():
        raise ServiceRequestRepositoryError("Não foi possível identificar o atendimento.")
    try:
        response = client.rpc(
            "close_service_request", {"p_request_id": str(request_id).strip()}
        ).execute()
        return _rpc_row(response)
    except Exception as error:
        raise ServiceRequestRepositoryError(
            "Não foi possível encerrar o atendimento. Verifique a atribuição e o status atual."
        ) from error
