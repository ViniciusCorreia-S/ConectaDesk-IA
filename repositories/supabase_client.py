"""Criação de um cliente Supabase isolado por sessão Streamlit."""

import os
from urllib.parse import urlencode, urlsplit, urlunsplit

import streamlit as st
from supabase import create_client


def _read_setting(name: str, default: str = "") -> str:
    """Lê primeiro de st.secrets e depois das variáveis de ambiente."""
    try:
        value = st.secrets.get(name, "")
    except Exception:
        value = ""
    return str(value or os.getenv(name, default)).strip()


def get_missing_config() -> list[str]:
    required = ["SUPABASE_URL", "SUPABASE_ANON_KEY"]
    return [name for name in required if not _read_setting(name)]


def build_auth_redirect_url(action: str) -> str:
    """Monta o retorno fixo da aplicação, sem aceitar URLs informadas pelo usuário."""
    if action not in {"signup", "recovery"}:
        raise ValueError("Ação de autenticação inválida.")

    base_url = _read_setting("APP_BASE_URL", "http://localhost:8501")
    parsed = urlsplit(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("APP_BASE_URL deve ser uma URL HTTP ou HTTPS válida.")
    if parsed.scheme == "http" and parsed.hostname not in {"localhost", "127.0.0.1"}:
        raise ValueError("Em ambiente público, APP_BASE_URL precisa utilizar HTTPS.")
    if parsed.username or parsed.password or parsed.fragment:
        raise ValueError("APP_BASE_URL contém informações que não são permitidas.")

    query = urlencode({"cd_action": action})
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", query, ""))


def get_supabase_client():
    """Retorna o cliente autenticado da sessão atual do Streamlit.

    O objeto fica no session_state, que é isolado por sessão de navegador.
    Não há armazenamento de verificadores PKCE ou tokens em arquivos.
    """
    client_key = "_supabase_client"
    if client_key not in st.session_state:
        url = _read_setting("SUPABASE_URL")
        key = _read_setting("SUPABASE_ANON_KEY")
        if not url or not key:
            raise RuntimeError("Configuração Supabase ausente.")
        st.session_state[client_key] = create_client(url, key)
    return st.session_state[client_key]
