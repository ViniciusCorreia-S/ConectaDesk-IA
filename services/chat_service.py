"""Orquestra a recuperação no Supabase e a geração controlada pelo Gemini."""

from __future__ import annotations

from typing import Any, Callable

from repositories.knowledge_repository import (
    KnowledgeRepositoryError,
    search_knowledge_base,
)
from services.gemini_service import DEFAULT_MODEL_ID, generate_answer


SUPPORT_CHOICE_STATUSES = {
    "encaminhar",
    "fallback_base",
    "erro_base",
    "erro_api",
    "incompleto",
}


def requires_support_choice(result: dict[str, Any]) -> bool:
    """Indica quando o funcionário deve decidir se deseja ajuda humana."""
    return str(result.get("status") or "") in SUPPORT_CHOICE_STATUSES


def process_question(
    supabase_client: Any,
    question: str,
    gemini_api_key: str,
    *,
    model_id: str = DEFAULT_MODEL_ID,
    llm_client_factory: Callable[[str], Any] | None = None,
) -> dict[str, Any]:
    """Processa uma pergunta e devolve status, resposta e fonte rastreável."""
    if not isinstance(question, str) or not question.strip():
        return {
            "status": "entrada_invalida",
            "resposta": "Digite uma pergunta para iniciar o atendimento.",
            "fonte": None,
        }

    try:
        retrieval = search_knowledge_base(supabase_client, question)
    except KnowledgeRepositoryError:
        return {
            "status": "erro_base",
            "resposta": (
                "Não consegui consultar a base de conhecimento. "
                "Tente novamente mais tarde ou procure um atendente humano."
            ),
            "fonte": None,
        }

    retrieval_status = retrieval.get("status")
    if retrieval_status == "no_match":
        return {
            "status": "encaminhar",
            "resposta": (
                "Não encontrei uma orientação suficientemente relacionada na base de "
                "conhecimento. Para evitar uma informação incorreta, não vou inventar "
                "uma resposta. Você pode escolher se deseja enviar esta pergunta para "
                "a Equipe de Suporte."
            ),
            "fonte": None,
        }

    if retrieval_status == "ambiguous":
        suggestions = []
        for item in retrieval.get("results", []):
            article = item.get("article", {})
            department = str(article.get("departamento") or "").strip()
            subject = str(article.get("assunto") or "").strip()
            if department or subject:
                suggestions.append(" — ".join(value for value in (department, subject) if value))
        return {
            "status": "esclarecer",
            "resposta": (
                "Encontrei mais de um procedimento parecido. Você pode informar "
                "o departamento ou explicar um pouco melhor o que precisa?"
            ),
            "sugestoes": suggestions,
            "fonte": None,
        }

    if retrieval_status != "matched" or not retrieval.get("best_match"):
        return {
            "status": "erro_base",
            "resposta": "Não foi possível interpretar o resultado da consulta. Tente novamente.",
            "fonte": None,
        }

    article = retrieval["best_match"]
    generated = generate_answer(
        question,
        article,
        gemini_api_key,
        model_id=model_id,
        client_factory=llm_client_factory,
    )
    source = {
        "id": str(article.get("id") or ""),
        "departamento": str(article.get("departamento") or ""),
        "assunto": str(article.get("assunto") or ""),
        "fonte": str(article.get("fonte") or ""),
    }

    if generated.get("status") == "respondido":
        return {
            "status": "respondido",
            "resposta": generated["resposta"],
            "fonte": source,
        }

    # Plano de contingência: o conteúdo original aprovado continua disponível,
    # sem fingir que a resposta foi gerada pelo Gemini.
    base_answer = str(article.get("resposta") or "").strip()
    if base_answer:
        return {
            "status": "fallback_base",
            "resposta": base_answer,
            "aviso": (
                "A IA não conseguiu concluir a resposta. Para não deixar você sem "
                "orientação, exibimos o texto original do procedimento cadastrado."
            ),
            "fonte": source,
        }

    return {
        "status": generated.get("status", "erro_api"),
        "resposta": (
            "O procedimento foi localizado, mas a geração da resposta falhou. "
            "Tente novamente ou procure um atendente humano."
        ),
        "fonte": source,
    }
