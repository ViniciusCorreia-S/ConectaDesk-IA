"""Coordena a preparação do contexto para atendimento humano."""

from __future__ import annotations

from typing import Any, Callable

from repositories.service_request_repository import (
    ServiceRequestRepositoryError,
    list_service_request_messages,
    save_service_request_summary,
)
from services.gemini_service import DEFAULT_MODEL_ID, generate_handoff_summary


def summarize_assigned_request(
    client: Any,
    request: dict[str, Any],
    api_key: str,
    *,
    model_id: str = DEFAULT_MODEL_ID,
    summary_generator: Callable[..., dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Resume pergunta e mensagens e persiste o texto para o atendente responsável.

    Se a API ou a gravação do resumo falhar, o atendimento continua disponível:
    a pergunta original e as mensagens permanecem acessíveis separadamente.
    """
    if not isinstance(request, dict) or not str(request.get("id") or "").strip():
        return {"status": "erro", "resumo": "", "salvo": False}

    question = str(request.get("pergunta") or "").strip()
    if not question:
        return {"status": "erro", "resumo": "", "salvo": False}

    try:
        messages = list_service_request_messages(client, str(request["id"]))
    except ServiceRequestRepositoryError:
        messages = []

    generator = summary_generator or generate_handoff_summary
    generated = generator(
        question,
        messages,
        api_key,
        model_id=model_id,
    )
    if generated.get("status") != "resumido" or not generated.get("resumo"):
        return {
            "status": generated.get("status", "erro_api"),
            "resumo": "",
            "salvo": False,
        }

    summary = str(generated["resumo"]).strip()[:1200]
    try:
        save_service_request_summary(client, str(request["id"]), summary)
        return {"status": "resumido", "resumo": summary, "salvo": True}
    except ServiceRequestRepositoryError:
        # O resumo ainda pode ser exibido nesta sessão, mas não é declarado persistido.
        return {"status": "resumido", "resumo": summary, "salvo": False}
