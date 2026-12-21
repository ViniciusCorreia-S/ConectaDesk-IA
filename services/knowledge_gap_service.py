"""Identifica grupos de perguntas sem correspondência na base de conhecimento.

A comparação é lexical e determinística. Não é busca semântica nem prova de
que duas perguntas possuem o mesmo significado; por isso, as sugestões exigem
revisão humana antes de qualquer inclusão na base.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any, Iterable

from services.knowledge_service import normalize_text, search_articles, tokenize

REVIEW_STATUSES = {"pendente", "em_analise", "artigo_cadastrado", "descartada"}
DEFAULT_SIMILARITY_THRESHOLD = 0.28
MAX_EXAMPLES = 3

# Pequenas equivalências explícitas para variações frequentes no cenário.
GAP_SYNONYMS = {
    "adicionar": ("incluir",),
    "filho": ("dependente",),
    "tirar": ("ferias", "solicitar"),
    "descanso": ("ferias",),
    "redefinir": ("recuperar",),
    "resetar": ("recuperar",),
    "devolver": ("reembolso",),
    "ressarcir": ("reembolso",),
    "ressarcimento": ("reembolso",),
}

EMAIL_PATTERN = re.compile(r"\b[\w.+%-]+@[\w.-]+\.[A-Za-z]{2,}\b")
LONG_NUMBER_PATTERN = re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)")


def _parse_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except (TypeError, ValueError):
        return None


def _timestamp(row: dict[str, Any]) -> float:
    parsed = _parse_datetime(row.get("created_at"))
    return parsed.timestamp() if parsed else 0.0


def _question_terms(question: str) -> set[str]:
    terms = set(tokenize(question))
    normalized = normalize_text(question)
    for word in re.findall(r"[a-z0-9]+", normalized):
        terms.update(GAP_SYNONYMS.get(word, ()))
    return terms


def _jaccard_similarity(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def _group_key(canonical_question: str) -> str:
    normalized = normalize_text(canonical_question)
    return sha256(normalized.encode("utf-8")).hexdigest()


def _safe_question_for_display(question: str) -> str:
    """Oculta e-mails e sequências numéricas longas nos exemplos administrativos."""
    safe = EMAIL_PATTERN.sub("[e-mail ocultado]", question)
    return LONG_NUMBER_PATTERN.sub("[número ocultado]", safe)


def _is_currently_answered(question: str, active_articles: list[dict[str, Any]]) -> bool:
    if not active_articles:
        return False
    try:
        result = search_articles(question, active_articles)
        return result.get("status") == "matched"
    except (TypeError, ValueError):
        return False


def build_knowledge_gap_suggestions(
    candidates: Iterable[dict[str, Any]],
    reviews: Iterable[dict[str, Any]] = (),
    active_articles: Iterable[dict[str, Any]] = (),
    *,
    similarity_threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
) -> list[dict[str, Any]]:
    """Agrupa somente perguntas cujo resultado original foi `encaminhar`.

    `processing_status` preserva o resultado da recuperação, independente da
    escolha posterior do funcionário. Erro de API, resposta incompleta,
    ambiguidade e entrada inválida não são classificados como lacunas.
    Perguntas que a base ativa já consegue responder são removidas da lista.
    """
    if not 0.0 <= similarity_threshold <= 1.0:
        raise ValueError("similarity_threshold deve estar entre 0 e 1.")

    review_by_key = {
        str(row.get("group_key")): row
        for row in reviews
        if isinstance(row, dict) and row.get("group_key")
    }
    articles = [dict(row) for row in active_articles if isinstance(row, dict)]

    valid_rows: list[dict[str, Any]] = []
    for row in candidates:
        if not isinstance(row, dict):
            continue
        if str(row.get("processing_status") or "") != "encaminhar":
            continue
        question = str(row.get("pergunta") or "").strip()
        terms = _question_terms(question)
        if not question or not terms:
            continue
        if _is_currently_answered(question, articles):
            continue
        normalized = dict(row)
        normalized["pergunta"] = question
        normalized["_terms"] = terms
        normalized["_normalized"] = normalize_text(question)
        valid_rows.append(normalized)

    valid_rows.sort(key=lambda row: (_timestamp(row), str(row.get("id") or "")))

    clusters: list[dict[str, Any]] = []
    for row in valid_rows:
        matching_cluster = None
        best_similarity = 0.0
        for cluster in clusters:
            similarity = _jaccard_similarity(row["_terms"], cluster["canonical_terms"])
            overlap = len(row["_terms"] & cluster["canonical_terms"])
            exact_match = row["_normalized"] == cluster["canonical_normalized"]
            if exact_match or (overlap >= 2 and similarity >= similarity_threshold):
                if exact_match:
                    best_similarity = 1.0
                    matching_cluster = cluster
                    break
                if similarity > best_similarity:
                    best_similarity = similarity
                    matching_cluster = cluster
        if matching_cluster is not None:
            matching_cluster["rows"].append(row)
        else:
            clusters.append(
                {
                    "canonical_question": row["pergunta"],
                    "canonical_terms": row["_terms"],
                    "canonical_normalized": row["_normalized"],
                    "rows": [row],
                }
            )

    suggestions: list[dict[str, Any]] = []
    for cluster in clusters:
        rows = cluster["rows"]
        canonical = cluster["canonical_question"]
        key = _group_key(canonical)
        review = review_by_key.get(key, {})
        departments = Counter(
            str(row.get("departamento") or "Não identificado").strip()
            or "Não identificado"
            for row in rows
        )
        examples: list[str] = []
        for row in rows:
            question = _safe_question_for_display(row["pergunta"])
            if question not in examples and len(examples) < MAX_EXAMPLES:
                examples.append(question)

        first_row = min(rows, key=_timestamp)
        last_row = max(rows, key=_timestamp)
        suggestions.append(
            {
                "group_key": key,
                "canonical_question": _safe_question_for_display(canonical),
                "occurrences": len(rows),
                "recurrence_label": "Recorrente" if len(rows) >= 2 else "Ocorrência isolada",
                "examples": examples,
                "departments": [name for name, _ in departments.most_common()],
                "first_seen": first_row.get("created_at"),
                "last_seen": last_row.get("created_at"),
                "status": str(review.get("status") or "pendente"),
                "admin_note": str(review.get("admin_note") or ""),
            }
        )

    suggestions.sort(
        key=lambda row: (row["occurrences"], str(row.get("last_seen") or "")),
        reverse=True,
    )
    return suggestions
