"""Criação de um cliente Supabase isolado por sessão Streamlit."""

import os

import streamlit as st
from supabase import create_client
from supabase.lib.client_options import ClientOptions


def _read_setting(name: str) -> str:
    """Lê primeiro de st.secrets e depois das variáveis de ambiente."""
    try:
        value = st.secrets.get(name, "")
    except Exception:
        value = ""
    return str(value or os.getenv(name, "")).strip()


def get_missing_config() -> list[str]:
    required = ["SUPABASE_URL", "SUPABASE_ANON_KEY"]
    return [name for name in required if not _read_setting(name)]


def get_supabase_client():
    """Retorna um cliente separado para a sessão atual do navegador.

    Não usar st.cache_resource aqui: um cliente global poderia misturar sessões
    de autenticação de usuários diferentes.
    """
    if "_supabase_client" not in st.session_state:
        url = _read_setting("SUPABASE_URL")
        key = _read_setting("SUPABASE_ANON_KEY")
        if not url or not key:
            raise RuntimeError("Configuração Supabase ausente.")

        options = ClientOptions(
            flow_type="pkce",
            auto_refresh_token=True,
            persist_session=True,
        )
        st.session_state["_supabase_client"] = create_client(
            url,
            key,
            options=options,
        )
    return st.session_state["_supabase_client"]
