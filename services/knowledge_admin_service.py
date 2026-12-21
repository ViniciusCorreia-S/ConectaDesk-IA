"""Validação simples dos dados administrados da base de conhecimento."""

from __future__ import annotations

from typing import Any


DEPARTMENTS = (
    "Recursos Humanos",
    "Tecnologia da Informação",
    "Financeiro",
    "Administrativo",
)

ARTICLE_TEXT_LIMITS = {
    "assunto": 160,
    "palavras_chave": 500,
    "pergunta_exemplo": 500,
    "resposta": 10000,
    "fonte": 250,
}


class KnowledgeArticleValidationError(ValueError):
    """Erro de validação dos campos de um artigo."""


def validate_knowledge_article(data: dict[str, Any]) -> dict[str, Any]:
    """Normaliza e valida os campos editáveis de um artigo.

    O identificador é gerado pelo banco e não pode ser informado pelo formulário.
    """
    if not isinstance(data, dict):
        raise KnowledgeArticleValidationError("Informe os dados do artigo.")

    department = str(data.get("departamento") or "").strip()
    if department not in DEPARTMENTS:
        raise KnowledgeArticleValidationError("Selecione um departamento válido.")

    cleaned: dict[str, Any] = {"departamento": department}
    labels = {
        "assunto": "Assunto",
        "palavras_chave": "Palavras-chave",
        "pergunta_exemplo": "Pergunta de exemplo",
        "resposta": "Resposta",
        "fonte": "Fonte documental",
    }
    for field, limit in ARTICLE_TEXT_LIMITS.items():
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            raise KnowledgeArticleValidationError(f"Preencha o campo {labels[field].lower()}.")
        value = value.strip()
        if len(value) > limit:
            raise KnowledgeArticleValidationError(
                f"O campo {labels[field]} deve ter no máximo {limit} caracteres."
            )
        cleaned[field] = value

    active = data.get("ativo", True)
    if not isinstance(active, bool):
        raise KnowledgeArticleValidationError("A situação do artigo não é válida.")
    cleaned["ativo"] = active
    return cleaned
