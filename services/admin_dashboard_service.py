"""Cálculo dos indicadores administrativos a partir dos registros do Supabase."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any, Iterable


AI_RESPONSE_STATUSES = {"respondido"}
ARTICLE_FALLBACK_STATUSES = {"fallback_base"}
SUPPORT_STATUSES = {"encaminhar", "em_atendimento", "aguardando_usuario", "encerrado"}
IN_PROGRESS_STATUSES = {"em_atendimento", "aguardando_usuario"}
COMPLETED_STATUSES = {"respondido", "fallback_base", "encerrado"}
DEPARTMENTS = (
    "Recursos Humanos",
    "Tecnologia da Informação",
    "Financeiro",
    "Administrativo",
)


def _parse_datetime(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def _trend_bucket(value: Any, group_by: str) -> tuple[str, str]:
    """Retorna chave cronológica e rótulo legível para o gráfico."""
    parsed = _parse_datetime(value)
    if parsed is None:
        return "0000-00-00", "Data não informada"
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    from zoneinfo import ZoneInfo
    parsed = parsed.astimezone(ZoneInfo("America/Bahia"))

    if group_by == "month":
        return parsed.strftime("%Y-%m"), parsed.strftime("%m/%Y")
    if group_by == "week":
        day = parsed.date()
        monday = day.fromordinal(day.toordinal() - day.weekday())
        return monday.isoformat(), f"Semana de {monday.strftime('%d/%m/%Y')}"
    return parsed.strftime("%Y-%m-%d"), parsed.strftime("%d/%m/%Y")


def build_admin_dashboard_metrics(
    requests: Iterable[dict[str, Any]],
    feedback: Iterable[dict[str, Any]],
    *,
    trend_group: str = "day",
) -> dict[str, Any]:
    """Calcula volume, estados, departamentos, tendências e satisfação.

    Os indicadores usam estados persistidos no banco. "Concluídos" inclui
    respostas automáticas concluídas e atendimentos humanos encerrados.
    "Solicitações para suporte" conta protocolos encaminhados, em andamento
    ou encerrados pela equipe (identificados pelo estado/atribuição).
    """
    if trend_group not in {"day", "week", "month"}:
        raise ValueError("trend_group deve ser day, week ou month.")

    request_rows = [row for row in requests if isinstance(row, dict)]
    feedback_rows = [row for row in feedback if isinstance(row, dict)]
    statuses = [str(row.get("status") or "") for row in request_rows]

    ai_responses = sum(status in AI_RESPONSE_STATUSES for status in statuses)
    article_fallbacks = sum(status in ARTICLE_FALLBACK_STATUSES for status in statuses)
    support_requests = sum(
        status in SUPPORT_STATUSES or bool(row.get("assigned_to"))
        for row, status in zip(request_rows, statuses)
    )
    in_progress = sum(status in IN_PROGRESS_STATUSES for status in statuses)
    completed = sum(status in COMPLETED_STATUSES for status in statuses)
    waiting_choice = sum(status == "aguardando_confirmacao" for status in statuses)
    not_forwarded = sum(status == "nao_encaminhado" for status in statuses)
    waiting_support = sum(status == "encaminhar" for status in statuses)

    department_counts = Counter()
    for row in request_rows:
        department = str(row.get("departamento") or "Não identificado").strip()
        department_counts[department or "Não identificado"] += 1
    ordered_departments = [name for name in DEPARTMENTS if department_counts.get(name)]
    extra_departments = sorted(
        name for name in department_counts if name not in DEPARTMENTS
    )
    ordered_departments.extend(extra_departments)
    department_data = [
        {"Departamento": name, "Solicitações": department_counts[name]}
        for name in ordered_departments
    ]

    valid_ratings: list[int] = []
    rating_distribution = {rating: 0 for rating in range(1, 6)}
    for row in feedback_rows:
        try:
            rating = int(row.get("rating"))
        except (TypeError, ValueError):
            continue
        if 1 <= rating <= 5:
            valid_ratings.append(rating)
            rating_distribution[rating] += 1

    average_rating = (
        round(sum(valid_ratings) / len(valid_ratings), 2)
        if valid_ratings
        else None
    )

    trend_counts: Counter[str] = Counter()
    trend_labels: dict[str, str] = {}
    for row in request_rows:
        sort_key, label = _trend_bucket(row.get("created_at"), trend_group)
        trend_counts[sort_key] += 1
        trend_labels[sort_key] = label
    trend_data = [
        {"Período": trend_labels[key], "Solicitações": trend_counts[key]}
        for key in sorted(trend_counts)
    ]

    def _sort_timestamp(row: dict[str, Any]) -> float:
        parsed = _parse_datetime(row.get("created_at"))
        if parsed is None:
            return 0.0
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.timestamp()

    sorted_recent = sorted(request_rows, key=_sort_timestamp, reverse=True)
    recent_requests = [
        {
            "Código": str(row.get("protocolo") or "Não disponível"),
            "Departamento": str(row.get("departamento") or "Não identificado"),
            "Status": str(row.get("status") or "Não informado"),
            "Criado em": str(row.get("created_at") or ""),
        }
        for row in sorted_recent[:10]
    ]

    return {
        "total_requests": len(request_rows),
        "ai_responses": ai_responses,
        "article_fallbacks": article_fallbacks,
        "support_requests": support_requests,
        "waiting_support": waiting_support,
        "in_progress": in_progress,
        "completed": completed,
        "waiting_choice": waiting_choice,
        "not_forwarded": not_forwarded,
        "average_rating": average_rating,
        "rating_count": len(valid_ratings),
        "rating_distribution": rating_distribution,
        "department_data": department_data,
        "trend_data": trend_data,
        "recent_requests": recent_requests,
    }
