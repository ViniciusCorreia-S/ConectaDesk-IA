"""Leitura agregada de dados do painel administrativo do ConectaDesk IA.

O acesso é exclusivo ao perfil admin na aplicação e novamente protegido pelas
políticas RLS do Supabase. Nenhuma chave privilegiada é utilizada.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any


REQUEST_COLUMNS = (
    "id, protocolo, status, departamento, created_at, assigned_to, closed_at"
)
FEEDBACK_COLUMNS = "request_id, rating, created_at"
DEFAULT_PAGE_SIZE = 500
MAX_ROWS = 20000


class AdminDashboardRepositoryError(RuntimeError):
    """Erro seguro ao consultar os dados do painel administrativo."""


def _date_filter_value(value: datetime | str | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            raise AdminDashboardRepositoryError(
                "O início do período precisa conter informação de fuso horário."
            )
        return value.isoformat()
    if isinstance(value, str) and value.strip():
        return value.strip()
    raise AdminDashboardRepositoryError("O período informado não é válido.")


def _read_all_rows(
    client: Any,
    table_name: str,
    columns: str,
    *,
    start_at: str | None,
    page_size: int = DEFAULT_PAGE_SIZE,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0

    while True:
        query = client.table(table_name).select(columns)
        if start_at:
            query = query.gte("created_at", start_at)
        query = query.order("created_at", desc=True).range(offset, offset + page_size - 1)
        response = query.execute()
        page = getattr(response, "data", None) or []
        if not isinstance(page, list):
            raise RuntimeError("Formato de dados inesperado.")

        rows.extend(dict(item) for item in page if isinstance(item, dict))
        if len(rows) > MAX_ROWS:
            raise RuntimeError("O volume consultado ultrapassou o limite do painel.")
        if len(page) < page_size:
            break
        offset += page_size

    return rows


def load_admin_dashboard_data(
    client: Any,
    role: str,
    *,
    start_at: datetime | str | None = None,
    page_size: int = DEFAULT_PAGE_SIZE,
) -> dict[str, list[dict[str, Any]]]:
    """Carrega solicitações e avaliações para o painel, com paginação.

    A verificação de role melhora o tratamento na camada Python; a segurança
    efetiva da leitura depende também das políticas RLS aplicadas no Supabase.
    """
    if role != "admin":
        raise AdminDashboardRepositoryError(
            "Somente administradores podem acessar as métricas do Dashboard."
        )
    if client is None:
        raise AdminDashboardRepositoryError(
            "A conexão com o banco não está disponível."
        )
    if not isinstance(page_size, int) or isinstance(page_size, bool) or not 1 <= page_size <= 1000:
        raise AdminDashboardRepositoryError("O tamanho da página deve estar entre 1 e 1.000.")

    date_value = _date_filter_value(start_at)
    try:
        requests = _read_all_rows(
            client,
            "service_requests",
            REQUEST_COLUMNS,
            start_at=date_value,
            page_size=page_size,
        )
        feedback = _read_all_rows(
            client,
            "service_request_feedback",
            FEEDBACK_COLUMNS,
            start_at=date_value,
            page_size=page_size,
        )
        return {"requests": requests, "feedback": feedback}
    except Exception as error:
        raise AdminDashboardRepositoryError(
            "Não foi possível carregar as métricas. Verifique a conexão, o período e as permissões de administrador no Supabase."
        ) from error
