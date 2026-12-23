"""Elementos visuais reutilizáveis."""
from html import escape

import streamlit as st

BADGES = {
    "respondido": ("green", "check_circle"), "encerrado": ("green", "task_alt"),
    "fallback_base": ("blue", "article"), "encaminhar": ("orange", "schedule"),
    "aguardando_confirmacao": ("orange", "help"), "aguardando_usuario": ("orange", "reply"),
    "esclarecer": ("orange", "help"), "em_atendimento": ("blue", "support_agent"),
    "erro_base": ("red", "error"), "erro_api": ("red", "error"), "incompleto": ("red", "error"),
}


def page_header(title: str, description: str) -> None:
    st.markdown(f'<div class="cd-head"><h2>{escape(title)}</h2><p>{escape(description)}</p></div>',
                unsafe_allow_html=True)


def status_badge(status: str, label: str) -> None:
    color, icon = BADGES.get(status, ("gray", "info"))
    st.badge(label, color=color, icon=f":material/{icon}:")


def hero() -> None:
    st.markdown(
        '<div class="cd-hero"><h1>ConectaDesk IA</h1>'
        "<p>Central inteligente de serviços internos da ConectaTech.</p>"
        "<ul><li>Orientações da Base de conhecimento</li><li>Apoio da Equipe de Suporte</li>"
        "<li>Acompanhamento das suas solicitações</li></ul></div>",
        unsafe_allow_html=True)


def flash(message: str, kind: str = "success") -> None:
    """Guarda um aviso para exibir depois do st.rerun()."""
    st.session_state.setdefault("ui_flash", []).append((kind, message))


def show_flashes() -> None:
    for kind, message in st.session_state.pop("ui_flash", []):
        getattr(st, kind)(message)
