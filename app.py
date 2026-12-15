"""Ponto de entrada do ConectaDesk IA.

Esta primeira etapa implementa somente autenticação e proteção inicial do painel.
As funcionalidades de atendimento serão adicionadas em etapas posteriores.
"""

import streamlit as st

from repositories.supabase_client import get_supabase_client, get_missing_config
from services.auth_service import (
    get_authenticated_profile,
    sign_in,
    sign_out,
    sign_up,
    verify_signup_code,
    request_password_reset,
    complete_password_reset,
)


st.set_page_config(
    page_title="ConectaDesk IA",
    page_icon="💬",
    layout="centered",
    initial_sidebar_state="collapsed",
)


# Estilo inicial simples. A identidade visual completa será feita na etapa da interface.
st.markdown(
    """
    <style>
    .block-container { max-width: 900px; padding-top: 2.5rem; }
    div[data-testid="stForm"] { border: 1px solid rgba(128,128,128,.25); border-radius: 12px; }
    </style>
    """,
    unsafe_allow_html=True,
)


def show_setup_message(missing: list[str]) -> None:
    st.title("💬 ConectaDesk IA")
    st.subheader("Configure a conexão com o Supabase")
    st.info(
        "A estrutura do projeto foi criada. Para habilitar cadastro, login e recuperação "
        "de senha, informe as credenciais do seu projeto Supabase."
    )
    st.markdown("**Configurações ausentes:**")
    for item in missing:
        st.write(f"- `{item}`")
    st.markdown(
        "Consulte `docs/CONFIGURACAO_SUPABASE.md`. Não coloque chaves secretas "
        "ou senhas diretamente no código nem no GitHub."
    )


def show_auth_screen(client) -> None:
    st.title("💬 ConectaDesk IA")
    st.caption("Atendimento inteligente, humano e acessível.")
    st.write("Entre na sua conta ou crie seu cadastro para continuar.")

    login_tab, register_tab, recovery_tab = st.tabs(
        ["Entrar", "Criar conta", "Recuperar senha"]
    )

    with login_tab:
        st.subheader("Acesse sua conta")
        with st.form("login_form"):
            email = st.text_input("E-mail", key="login_email")
            password = st.text_input("Senha", type="password", key="login_password")
            submitted = st.form_submit_button("Entrar", use_container_width=True)

        if submitted:
            ok, message, user_id = sign_in(client, email, password)
            if ok and user_id:
                profile, profile_error = get_authenticated_profile(client, user_id)
                if profile:
                    st.session_state["current_profile"] = profile
                    st.success("Login realizado com sucesso.")
                    st.rerun()
                else:
                    # Não mantém uma sessão sem perfil válido e sem autorização conhecida.
                    sign_out(client)
                    st.error(profile_error or "Não foi possível carregar seu perfil.")
            else:
                st.error(message)

    with register_tab:
        st.subheader("Crie sua conta")
        pending_email = st.session_state.get("pending_signup_email")

        if pending_email:
            st.info(f"Enviamos um código de confirmação para **{pending_email}**.")
            with st.form("signup_verify_form"):
                code = st.text_input("Código recebido por e-mail", max_chars=8)
                verify_submitted = st.form_submit_button(
                    "Confirmar cadastro", use_container_width=True
                )
            if verify_submitted:
                ok, message, user_id = verify_signup_code(client, pending_email, code)
                if ok and user_id:
                    profile, profile_error = get_authenticated_profile(client, user_id)
                    if profile:
                        st.session_state["current_profile"] = profile
                        st.session_state.pop("pending_signup_email", None)
                        st.success("E-mail confirmado. Sua conta está pronta.")
                        st.rerun()
                    else:
                        st.error(profile_error or "Cadastro confirmado, mas não foi possível carregar o perfil.")
                else:
                    st.error(message)
            if st.button("Cancelar confirmação", key="cancel_signup"):
                st.session_state.pop("pending_signup_email", None)
                st.rerun()
        else:
            with st.form("register_form"):
                full_name = st.text_input("Nome completo")
                email = st.text_input("E-mail", key="register_email")
                password = st.text_input("Senha", type="password", key="register_password")
                confirm_password = st.text_input(
                    "Confirme sua senha", type="password", key="register_confirm_password"
                )
                register_submitted = st.form_submit_button(
                    "Criar minha conta", use_container_width=True
                )

            if register_submitted:
                ok, message, needs_confirmation = sign_up(
                    client, full_name, email, password, confirm_password
                )
                if ok and needs_confirmation:
                    st.session_state["pending_signup_email"] = email.strip().lower()
                    st.success(message)
                    st.rerun()
                elif ok:
                    # Se o projeto dispensar confirmação, o cadastro pode criar sessão imediata.
                    try:
                        user_response = client.auth.get_user()
                        user = getattr(user_response, "user", None)
                        if user:
                            profile, profile_error = get_authenticated_profile(client, str(user.id))
                            if profile:
                                st.session_state["current_profile"] = profile
                                st.success(message)
                                st.rerun()
                            else:
                                st.error(profile_error or message)
                        else:
                            st.success(message + " Faça login para continuar.")
                    except Exception:
                        st.success(message + " Faça login para continuar.")
                else:
                    st.error(message)

    with recovery_tab:
        st.subheader("Redefina sua senha")
        recovery_email = st.session_state.get("pending_recovery_email")

        if not recovery_email:
            with st.form("recovery_request_form"):
                email = st.text_input("Informe o e-mail da sua conta", key="recovery_email")
                request_submitted = st.form_submit_button(
                    "Enviar código de recuperação", use_container_width=True
                )
            if request_submitted:
                ok, message = request_password_reset(client, email)
                if ok:
                    st.session_state["pending_recovery_email"] = email.strip().lower()
                    st.success(message)
                    st.rerun()
                else:
                    st.error(message)
        else:
            st.info(f"Digite o código enviado para **{recovery_email}** e escolha uma nova senha.")
            with st.form("recovery_complete_form"):
                code = st.text_input("Código de recuperação", max_chars=8)
                new_password = st.text_input("Nova senha", type="password")
                confirm_password = st.text_input("Confirme a nova senha", type="password")
                complete_submitted = st.form_submit_button(
                    "Redefinir senha", use_container_width=True
                )
            if complete_submitted:
                ok, message = complete_password_reset(
                    client, recovery_email, code, new_password, confirm_password
                )
                if ok:
                    st.session_state.pop("pending_recovery_email", None)
                    st.success(message)
                    st.rerun()
                else:
                    st.error(message)
            if st.button("Voltar", key="cancel_recovery"):
                st.session_state.pop("pending_recovery_email", None)
                st.rerun()


def show_authenticated_home(client) -> None:
    profile = st.session_state.get("current_profile", {})
    full_name = profile.get("full_name") or "Usuário"
    role = profile.get("role", "user")
    role_names = {
        "user": "Usuário",
        "attendant": "Atendente",
        "admin": "Administrador",
    }

    st.title("💬 ConectaDesk IA")
    st.success(f"Bem-vindo(a), {full_name}!")
    st.caption(f"Perfil de acesso: {role_names.get(role, 'Usuário')}")
    st.markdown(
        "Sua autenticação está funcionando. As áreas de atendimento, acompanhamento "
        "e administração serão implementadas nas próximas etapas."
    )

    st.divider()
    st.subheader("Próximas funcionalidades")
    if role == "user":
        st.write("- Atendimento inteligente")
        st.write("- Acompanhamento dos seus protocolos")
        st.write("- Avaliação dos atendimentos")
    elif role == "attendant":
        st.write("- Fila de solicitações encaminhadas")
        st.write("- Resumo das conversas e atualização de protocolos")
    elif role == "admin":
        st.write("- Gerenciamento de usuários e permissões")
        st.write("- Base de conhecimento e indicadores")

    if st.button("Sair da conta", type="secondary"):
        sign_out(client)
        st.session_state.pop("current_profile", None)
        st.rerun()


def main() -> None:
    missing = get_missing_config()
    if missing:
        show_setup_message(missing)
        st.stop()

    try:
        client = get_supabase_client()
    except Exception:
        st.title("💬 ConectaDesk IA")
        st.error(
            "Não foi possível iniciar a conexão com o Supabase. Confira as configurações "
            "e tente novamente."
        )
        st.stop()

    # Confere a identidade com o Supabase em vez de confiar apenas em dados da tela.
    if st.session_state.get("current_profile"):
        profile = st.session_state["current_profile"]
        try:
            user_response = client.auth.get_user()
            verified_user = getattr(user_response, "user", None)
            if not verified_user or str(verified_user.id) != str(profile.get("id")):
                st.session_state.pop("current_profile", None)
        except Exception:
            st.session_state.pop("current_profile", None)

    if st.session_state.get("current_profile"):
        show_authenticated_home(client)
    else:
        show_auth_screen(client)


if __name__ == "__main__":
    main()
