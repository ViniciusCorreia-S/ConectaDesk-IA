"""Ponto de entrada do ConectaDesk IA.

Esta etapa inclui autenticação Supabase e atendimento por chat conectado à
base de conhecimento e ao Gemini.
"""

import os

import streamlit as st

from services.chat_service import process_question, requires_support_choice
from repositories.admin_dashboard_repository import (
    AdminDashboardRepositoryError,
    load_admin_dashboard_data,
)
from services.admin_dashboard_service import build_admin_dashboard_metrics
from repositories.knowledge_gap_repository import (
    KnowledgeGapRepositoryError,
    load_knowledge_gap_data,
    save_knowledge_gap_review,
)
from repositories.knowledge_admin_repository import (
    KnowledgeAdminRepositoryError,
    create_knowledge_article,
    list_admin_knowledge_articles,
    update_knowledge_article,
)
from services.knowledge_admin_service import DEPARTMENTS
from services.knowledge_gap_service import build_knowledge_gap_suggestions
from repositories.service_request_repository import (
    ServiceRequestRepositoryError,
    claim_service_request,
    close_service_request,
    create_service_request,
    create_service_request_feedback,
    decide_service_request_support,
    list_service_request_messages,
    list_support_requests,
    list_user_service_requests,
    list_user_service_request_feedback,
    post_service_request_message,
)
from services.human_support_service import summarize_assigned_request

from repositories.supabase_client import (
    build_auth_redirect_url,
    get_missing_config,
    get_supabase_client,
)
from services.auth_service import (
    complete_password_reset,
    get_authenticated_profile,
    request_password_reset,
    sign_in,
    sign_out,
    sign_up,
    verify_email_token_hash,
)


BRAND_ICON_URL = "https://cdn-icons-png.flaticon.com/256/2103/2103658.png"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"

CHAT_VIEW = "Chat"
HISTORY_VIEW = "Histórico"
SUPPORT_VIEW = "Central de Suporte"
ADMIN_VIEW = "Dashboard"
EVALUATABLE_REQUEST_STATUSES = {"respondido", "fallback_base", "encerrado"}

st.set_page_config(
    page_title="ConectaDesk IA",
    page_icon=BRAND_ICON_URL,
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    .block-container { max-width: 900px; padding-top: 2.5rem; }
    div[data-testid="stForm"] { border: 1px solid rgba(128,128,128,.25); border-radius: 12px; }
    </style>
    """,
    unsafe_allow_html=True,
)


def show_brand_title(*, compact: bool = False) -> None:
    """Exibe o ícone escolhido ao lado do nome do ConectaDesk IA."""
    icon_size = 30 if compact else 46
    icon_col, title_col = st.columns([1, 6] if compact else [1, 8], vertical_alignment="center")
    with icon_col:
        st.image(BRAND_ICON_URL, width=icon_size, alt="Ícone do ConectaDesk IA")
    with title_col:
        if compact:
            st.markdown("### ConectaDesk IA")
        else:
            st.title("ConectaDesk IA")


def _query_value(name: str) -> str:
    value = st.query_params.get(name, "")
    return str(value or "").strip()


def show_setup_message(missing: list[str]) -> None:
    show_brand_title()
    st.subheader("Configure a conexão com o Supabase")
    st.info(
        "A estrutura do projeto foi criada. Para habilitar cadastro, login e recuperação "
        "de senha, informe as configurações do seu projeto Supabase."
    )
    st.markdown("**Configurações ausentes:**")
    for item in missing:
        st.write(f"- `{item}`")
    st.markdown(
        "Consulte `docs/CONFIGURACAO_SUPABASE.md`. Não coloque chaves secretas "
        "ou senhas diretamente no código nem no GitHub."
    )


def process_auth_callback(client) -> None:
    """Valida token_hash de confirmação ou recuperação recebido na URL.

    O token_hash é de uso único. Ele é mantido apenas em memória durante esta
    execução e os parâmetros são removidos da URL logo após o processamento.
    """
    token_hash = _query_value("token_hash")
    token_type = _query_value("type")
    action = _query_value("cd_action")
    auth_error = _query_value("error_description") or _query_value("error")

    if not token_hash and not auth_error:
        return

    # Limpa a URL antes de fazer outras operações, evitando reutilização acidental.
    st.query_params.clear()

    if auth_error:
        st.session_state["auth_flash_error"] = (
            "O Supabase não conseguiu validar o link. Ele pode ter expirado ou já ter sido usado. "
            "Solicite um novo e-mail e tente novamente."
        )
        return

    expected_types = {"signup": "email", "recovery": "recovery"}
    if action not in expected_types or token_type != expected_types[action]:
        st.session_state["auth_flash_error"] = (
            "O link de autenticação está incompleto ou possui um tipo inválido. "
            "Inicie novamente o cadastro ou a recuperação."
        )
        return

    ok, message, user_id = verify_email_token_hash(client, token_hash, token_type)
    if not ok or not user_id:
        st.session_state["auth_flash_error"] = message
        return

    if action == "recovery":
        st.session_state["password_reset_ready"] = True
        st.session_state["auth_flash_success"] = (
            "Link validado. Agora escolha sua nova senha."
        )
        return

    profile, profile_error = get_authenticated_profile(client, user_id)
    if profile:
        st.session_state["current_profile"] = profile
        st.session_state["auth_flash_success"] = (
            "E-mail confirmado. Sua conta do ConectaDesk IA está pronta."
        )
    else:
        st.session_state["auth_flash_error"] = (
            profile_error or "O e-mail foi confirmado, mas não foi possível carregar seu perfil."
        )


def _show_flash_messages() -> None:
    error_message = st.session_state.pop("auth_flash_error", None)
    success_message = st.session_state.pop("auth_flash_success", None)
    if error_message:
        st.error(error_message)
    if success_message:
        st.success(success_message)


def _get_privacy_notice_version() -> str:
    """Obtém a versão do módulo de privacidade, usando 1.0 como padrão."""
    try:
        from services import privacy_notice
    except ImportError:
        return "1.0"

    for attribute in (
        "PRIVACY_NOTICE_VERSION",
        "NOTICE_VERSION",
        "CURRENT_NOTICE_VERSION",
        "AVISO_PRIVACIDADE_VERSION",
    ):
        value = getattr(privacy_notice, attribute, None)
        if value:
            return str(value).strip()
    return "1.0"


def _load_privacy_notice_markdown() -> str:
    """Carrega o aviso completo da documentação local do projeto."""
    from pathlib import Path

    notice_path = Path(__file__).resolve().parent / "docs" / "AVISO_DE_PRIVACIDADE.md"
    try:
        content = notice_path.read_text(encoding="utf-8").strip()
        if content:
            return content
    except OSError:
        pass

    return """# Aviso de Privacidade — ConectaDesk IA

**Versão 1.0**

O ConectaDesk IA é um protótipo de atendimento interno da ConectaTech, organização fictícia utilizada no projeto. No uso real, a organização responsável deverá identificar formalmente o controlador e disponibilizar um canal de contato para assuntos de privacidade.

### Dados tratados

O sistema pode tratar nome, endereço de e-mail, dados de autenticação, perguntas enviadas no Chat, mensagens trocadas com a Equipe de Suporte, histórico de atendimentos e avaliações.

### Finalidades

Os dados são utilizados para criar e proteger contas, responder dúvidas internas, encaminhar solicitações à Equipe de Suporte, manter o histórico e administrar a Base de conhecimento e os indicadores operacionais.

### Serviços utilizados

A aplicação utiliza Supabase para autenticação e armazenamento e Google Gemini para auxiliar na elaboração de respostas. As informações encaminhadas a esses fornecedores são tratadas conforme suas condições e configurações aplicáveis. Não informe senhas, dados pessoais sensíveis ou informações confidenciais nas perguntas enviadas à IA.

### Armazenamento, segurança e compartilhamento

Os dados podem ser armazenados nos serviços de hospedagem, autenticação e banco de dados utilizados pelo projeto. O acesso é limitado por autenticação, perfis e políticas de segurança. Os dados podem ser processados pelos fornecedores necessários à operação do serviço.

### Direitos dos titulares

O titular pode solicitar informações sobre o tratamento, confirmação de existência, acesso, correção, anonimização, bloqueio ou eliminação, quando aplicável, além dos demais direitos previstos na legislação. O canal de contato e os prazos de retenção deverão ser definidos pela organização responsável antes do uso empresarial.

### Ciência do aviso

Ao marcar a caixa no cadastro, você declara que leu e está ciente das informações deste aviso. Essa ciência não representa consentimento genérico para todo tratamento de dados; as bases legais devem ser definidas pela organização responsável conforme cada finalidade.
"""


def _sign_up_with_privacy_notice(
    client,
    full_name: str,
    email: str,
    password: str,
    confirm_password: str,
    redirect_to: str,
    notice_version: str,
):
    """Envia a versão do aviso à função de cadastro sem presumir o nome do parâmetro.

    O auth_service local atualizado deve aceitar um parâmetro de versão do aviso
    (por exemplo, privacy_notice_version). A inspeção também permite compatibilidade
    com variações de nomenclatura sem alterar o restante da autenticação.
    """
    import inspect

    try:
        parameters = inspect.signature(sign_up).parameters
    except (TypeError, ValueError) as error:
        raise RuntimeError(
            "Não foi possível verificar a versão do serviço de autenticação. "
            "Confira o arquivo services/auth_service.py atualizado."
        ) from error

    version_parameter = next(
        (
            name
            for name in parameters
            if "version" in name.lower()
            and any(token in name.lower() for token in ("privacy", "notice", "aviso", "lgpd"))
        ),
        None,
    )
    accepts_kwargs = any(
        parameter.kind == inspect.Parameter.VAR_KEYWORD
        for parameter in parameters.values()
    )
    if version_parameter:
        privacy_kwargs = {version_parameter: notice_version}
    elif accepts_kwargs:
        privacy_kwargs = {"privacy_notice_version": notice_version}
    else:
        raise RuntimeError(
            "O serviço de autenticação não está preparado para registrar a versão do "
            "Aviso de Privacidade. Confira se services/auth_service.py foi atualizado."
        )

    for name, parameter in parameters.items():
        normalized = name.lower()
        is_privacy_field = any(token in normalized for token in ("privacy", "notice", "aviso", "lgpd"))
        is_acknowledgement = any(
            token in normalized
            for token in ("accept", "acknowledg", "acknowledgement", "agree", "consent", "ciente", "read")
        )
        if is_privacy_field and is_acknowledgement and name not in privacy_kwargs:
            privacy_kwargs[name] = True

    return sign_up(
        client,
        full_name,
        email,
        password,
        confirm_password,
        redirect_to,
        **privacy_kwargs,
    )


def show_password_reset_screen(client) -> None:
    show_brand_title()
    st.subheader("Criar nova senha")
    st.info("Seu link de recuperação foi validado. Informe uma nova senha para sua conta.")

    with st.form("password_reset_form"):
        new_password = st.text_input("Nova senha", type="password")
        confirm_password = st.text_input("Confirme a nova senha", type="password")
        submitted = st.form_submit_button("Salvar nova senha", use_container_width=True)

    if submitted:
        ok, message = complete_password_reset(client, new_password, confirm_password)
        if ok:
            st.session_state.pop("password_reset_ready", None)
            st.session_state.pop("current_profile", None)
            st.session_state["auth_flash_success"] = message
            st.rerun()
        else:
            st.error(message)

    if st.button("Voltar para o login", key="cancel_password_reset"):
        sign_out(client)
        st.session_state.pop("password_reset_ready", None)
        st.rerun()


def show_auth_screen(client) -> None:
    show_brand_title()
    st.caption("Orientações rápidas e apoio da Equipe de Suporte quando necessário.")
    st.write("Entre na sua conta ou crie seu cadastro para continuar.")
    _show_flash_messages()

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
                    sign_out(client)
                    st.error(profile_error or "Não foi possível carregar seu perfil.")
            else:
                st.error(message)

    with register_tab:
        st.subheader("Crie sua conta")
        pending_email = st.session_state.get("pending_signup_email")
        if pending_email:
            st.info(
                f"Enviamos um link de confirmação para **{pending_email}**. "
                "Abra o link no mesmo endereço do ConectaDesk IA em que iniciou o cadastro."
            )
            if st.button("Voltar ao formulário", key="cancel_signup_notice"):
                st.session_state.pop("pending_signup_email", None)
                st.session_state["register_form_version"] = int(
                    st.session_state.get("register_form_version", 0)
                ) + 1
                st.rerun()
        else:
            st.markdown("**Proteção dos seus dados pessoais**")
            st.caption(
                "Antes de criar sua conta, consulte o Aviso de Privacidade para entender "
                "como seus dados são tratados."
            )
            notice_version = _get_privacy_notice_version()
            with st.expander(f"Ler Aviso de Privacidade — versão {notice_version}"):
                st.markdown(_load_privacy_notice_markdown())

            form_version = int(st.session_state.get("register_form_version", 0))
            privacy_checkbox_key = f"register_privacy_acknowledged_{form_version}"
            with st.form("register_form"):
                full_name = st.text_input("Nome completo")
                email = st.text_input("E-mail", key="register_email")
                password = st.text_input("Senha", type="password", key="register_password")
                confirm_password = st.text_input(
                    "Confirme sua senha", type="password", key="register_confirm_password"
                )
                privacy_acknowledged = st.checkbox(
                    "Li e estou ciente do Aviso de Privacidade do ConectaDesk IA.",
                    key=privacy_checkbox_key,
                )
                register_submitted = st.form_submit_button(
                    "Criar minha conta", use_container_width=True
                )

            if register_submitted:
                if not privacy_acknowledged:
                    st.error(
                        "Para criar sua conta, leia o Aviso de Privacidade e marque a caixa de ciência."
                    )
                else:
                    try:
                        redirect_to = build_auth_redirect_url("signup")
                        ok, message, needs_confirmation = _sign_up_with_privacy_notice(
                            client,
                            full_name,
                            email,
                            password,
                            confirm_password,
                            redirect_to,
                            notice_version,
                        )
                    except (RuntimeError, ValueError) as error:
                        st.error(str(error))
                    else:
                        if ok:
                            st.session_state["register_form_version"] = form_version + 1
                        if ok and needs_confirmation:
                            st.session_state["pending_signup_email"] = email.strip().lower()
                            st.success(message)
                            st.info(
                                "Abra o link recebido por e-mail. A confirmação será processada "
                                "quando você retornar a esta aplicação."
                            )
                        elif ok:
                            try:
                                user_response = client.auth.get_user()
                                user = getattr(user_response, "user", None)
                                if user:
                                    profile, profile_error = get_authenticated_profile(
                                        client, str(user.id)
                                    )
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
        with st.form("recovery_request_form"):
            email = st.text_input("Informe o e-mail da sua conta", key="recovery_email")
            request_submitted = st.form_submit_button(
                "Enviar link de recuperação", use_container_width=True
            )
        if request_submitted:
            try:
                redirect_to = build_auth_redirect_url("recovery")
                ok, message = request_password_reset(client, email, redirect_to)
            except (RuntimeError, ValueError) as error:
                st.error(str(error))
            else:
                if ok:
                    st.success(message)
                    st.info(
                        "Caso o e-mail esteja cadastrado, abra o link recebido. "
                        "O ConectaDesk IA apresentará o formulário para criar uma nova senha."
                    )
                else:
                    st.error(message)


def _read_secret(name: str, default: str = "") -> str:
    """Lê configuração do Streamlit Secrets ou, alternativamente, do ambiente."""
    try:
        value = st.secrets.get(name, "")
    except Exception:
        value = ""
    return str(value or os.getenv(name, default)).strip()


def _format_request_datetime(value: str) -> str:
    """Formata a data do Supabase para o fuso horário de Salvador."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.astimezone(ZoneInfo("America/Bahia")).strftime("%d/%m/%Y às %H:%M")
    except (TypeError, ValueError):
        return str(value or "Data não disponível")


def _status_label(status: str) -> str:
    labels = {
        "respondido": "Respondido pela IA",
        "fallback_base": "Resposta baseada no artigo cadastrado",
        "encaminhar": "Aguardando a Equipe de Suporte",
        "aguardando_confirmacao": "Aguardando sua decisão",
        "nao_encaminhado": "Não enviado ao suporte",
        "esclarecer": "Aguardando mais informações",
        "erro_base": "Não foi possível consultar as orientações",
        "erro_api": "IA indisponível no momento",
        "incompleto": "Resposta não concluída",
        "entrada_invalida": "Revise sua pergunta",
        "em_atendimento": "Em atendimento pela Equipe de Suporte",
        "aguardando_usuario": "Aguardando sua resposta",
        "encerrado": "Concluído",
    }
    return labels.get(status, status or "Status não informado")


def _show_request_messages(client, request_id: str) -> None:
    try:
        messages = list_service_request_messages(client, request_id)
    except ServiceRequestRepositoryError:
        st.warning("Não foi possível carregar as mensagens desta solicitação.")
        return

    if not messages:
        st.caption("Ainda não há mensagens adicionais nesta solicitação.")
        return

    role_labels = {
        "user": "Funcionário",
        "attendant": "Equipe de Suporte",
        "admin": "Administração",
    }
    for item in messages:
        role = str(item.get("sender_role") or "")
        speaker = role_labels.get(role, "Participante")
        with st.chat_message("user" if role == "user" else "assistant"):
            st.caption(speaker)
            st.write(item.get("message") or "")
            if item.get("created_at"):
                st.caption(_format_request_datetime(item["created_at"]))



def _apply_support_choice_to_chat(request_id: str, new_status: str) -> None:
    """Atualiza a mensagem correspondente após a decisão ser confirmada no banco."""
    for item in st.session_state.get("chat_messages", []):
        if str(item.get("request_id") or "") == str(request_id):
            item["status"] = new_status
            item["requires_support_choice"] = False
            item["support_choice_status"] = new_status


def _render_support_choice(client, request_id: str, *, key_prefix: str) -> None:
    """Apresenta a escolha e persiste a decisão pela função segura do Supabase."""
    st.info("Você gostaria de enviar esta solicitação para a Equipe de Suporte?")
    yes_col, no_col = st.columns(2)
    with yes_col:
        send = st.button(
            "Sim, enviar para o suporte",
            key=f"{key_prefix}_yes_{request_id}",
            use_container_width=True,
            type="primary",
        )
    with no_col:
        decline = st.button(
            "Não, obrigado",
            key=f"{key_prefix}_no_{request_id}",
            use_container_width=True,
        )

    if send or decline:
        try:
            saved = decide_service_request_support(client, request_id, send)
            new_status = str(saved.get("status") or ("encaminhar" if send else "nao_encaminhado"))
            _apply_support_choice_to_chat(request_id, new_status)
            if send:
                st.success("Sua solicitação foi enviada para a Equipe de Suporte.")
            else:
                st.success("Tudo certo. Sua pergunta não foi enviada ao suporte.")
            st.rerun()
        except ServiceRequestRepositoryError as error:
            st.error(str(error))


def _dashboard_period_start(period_label: str):
    """Retorna o início do período no fuso horário da aplicação."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    now = datetime.now(ZoneInfo("America/Bahia"))
    days_by_label = {
        "Últimos 7 dias": 7,
        "Últimos 30 dias": 30,
        "Últimos 90 dias": 90,
    }
    days = days_by_label.get(period_label)
    return now - timedelta(days=days) if days else None


def show_admin_dashboard(client, profile: dict) -> None:
    """Área administrativa com métricas, dúvidas sem resposta e Base de conhecimento."""
    st.subheader("Dashboard")
    st.caption(
        "Acompanhe os atendimentos, revise dúvidas sem resposta e mantenha a Base de conhecimento atualizada."
    )
    admin_sections = ["Métricas", "Dúvidas sem resposta", "Base de conhecimento"]
    # Mantém a navegação compatível com valores de sessão da nomenclatura anterior.
    legacy_sections = {
        "Indicadores": "Métricas",
        "Lacunas de conhecimento": "Dúvidas sem resposta",
        "Artigos e Orientações": "Base de conhecimento",
    }
    previous_section = st.session_state.get("admin_section")
    if previous_section in legacy_sections:
        st.session_state["admin_section"] = legacy_sections[previous_section]
    requested_section = st.session_state.pop("requested_admin_section", None)
    requested_section = legacy_sections.get(requested_section, requested_section)
    if requested_section in admin_sections:
        # Define a seção antes de criar o widget de rádio nesta execução.
        st.session_state["admin_section"] = requested_section
    admin_section = st.radio(
        "Área administrativa",
        admin_sections,
        horizontal=True,
        key="admin_section",
        label_visibility="collapsed",
    )
    if admin_section == "Dúvidas sem resposta":
        show_knowledge_gaps(client, profile)
        return
    if admin_section == "Base de conhecimento":
        show_knowledge_articles(client, profile)
        return

    filter_col, refresh_col = st.columns([3, 1], vertical_alignment="bottom")
    with filter_col:
        period_label = st.selectbox(
            "Período de análise",
            ["Últimos 7 dias", "Últimos 30 dias", "Últimos 90 dias", "Todo o período"],
            index=1,
            key="admin_dashboard_period",
        )
    with refresh_col:
        if st.button("Atualizar", key="refresh_admin_dashboard", use_container_width=True):
            st.rerun()

    start_at = _dashboard_period_start(period_label)
    with st.spinner("Consultando as métricas no Supabase..."):
        try:
            data = load_admin_dashboard_data(
                client,
                str(profile.get("role") or ""),
                start_at=start_at,
            )
        except AdminDashboardRepositoryError as error:
            st.error(str(error))
            return

    group_by = "day" if period_label == "Últimos 7 dias" else (
        "week" if period_label in {"Últimos 30 dias", "Últimos 90 dias"} else "month"
    )
    metrics = build_admin_dashboard_metrics(
        data.get("requests", []),
        data.get("feedback", []),
        trend_group=group_by,
    )

    st.caption(
        f"Período: {period_label.lower()}. As métricas consideram registros persistidos "
        "e visíveis ao perfil administrador."
    )
    if metrics["total_requests"] == 0:
        st.info("Ainda não há solicitações registradas no período selecionado.")
    rating_value = (
        f"{metrics['average_rating']:.2f} / 5"
        if metrics["average_rating"] is not None
        else "Sem avaliações"
    )
    rating_help = (
        f"{metrics['rating_count']} avaliação(ões) no período selecionado."
        if metrics["rating_count"]
        else "Ainda não há avaliações no período selecionado."
    )

    kpi_cols = st.columns(4)
    kpi_cols[0].metric("Total de solicitações", metrics["total_requests"])
    kpi_cols[1].metric("Respostas concluídas pela IA", metrics["ai_responses"])
    kpi_cols[2].metric("Orientações apresentadas do artigo", metrics["article_fallbacks"])
    kpi_cols[3].metric("Enviadas ao suporte", metrics["support_requests"])

    status_cols = st.columns(4)
    status_cols[0].metric("Média das avaliações", rating_value, help=rating_help)
    status_cols[1].metric("Aguardando suporte", metrics["waiting_support"])
    status_cols[2].metric("Em atendimento", metrics["in_progress"])
    status_cols[3].metric("Concluídas", metrics["completed"])
    st.caption(
        f"Aguardando decisão do funcionário: {metrics['waiting_choice']} · "
        f"Não enviadas ao suporte: {metrics['not_forwarded']}"
    )

    st.divider()
    left_col, right_col = st.columns(2)
    with left_col:
        st.markdown("**Solicitações por departamento**")
        department_data = metrics["department_data"]
        if department_data:
            st.bar_chart(
                {
                    "Departamento": [row["Departamento"] for row in department_data],
                    "Solicitações": [row["Solicitações"] for row in department_data],
                },
                x="Departamento",
                y="Solicitações",
                use_container_width=True,
            )
        else:
            st.caption("Ainda não há dados por departamento para este período.")
    with right_col:
        st.markdown("**Evolução das solicitações**")
        trend_data = metrics["trend_data"]
        if trend_data:
            st.line_chart(
                {
                    "Período": [row["Período"] for row in trend_data],
                    "Solicitações": [row["Solicitações"] for row in trend_data],
                },
                x="Período",
                y="Solicitações",
                use_container_width=True,
            )
        else:
            st.caption("Ainda não há movimentação para exibir neste período.")

    st.divider()
    st.markdown("**Avaliações dos funcionários**")
    rating_data = [
        {"Nota": f"{rating} estrela(s)", "Avaliações": count}
        for rating, count in metrics["rating_distribution"].items()
    ]
    if metrics["rating_count"]:
        st.bar_chart(
            {
                "Nota": [row["Nota"] for row in rating_data],
                "Avaliações": [row["Avaliações"] for row in rating_data],
            },
            x="Nota",
            y="Avaliações",
            use_container_width=True,
        )
    else:
        st.caption("Ainda não foram registradas avaliações no período selecionado.")

    st.divider()
    st.markdown("**Atividades recentes**")
    recent_requests = metrics["recent_requests"]
    if recent_requests:
        recent_display = [
            {
                "Código": row["Código"],
                "Departamento": row["Departamento"],
                "Situação": _status_label(row["Status"]),
                "Data": _format_request_datetime(row["Criado em"]),
            }
            for row in recent_requests
        ]
        st.dataframe(recent_display, use_container_width=True, hide_index=True)
        st.caption("A tabela apresenta somente código, departamento, situação e data; não exibe perguntas ou dados pessoais.")
    else:
        st.caption("Nenhuma atividade registrada no período selecionado.")


def _knowledge_gap_status_label(status: str) -> str:
    labels = {
        "pendente": "Pendente de análise",
        "em_analise": "Em análise",
        "artigo_cadastrado": "Artigo já cadastrado",
        "descartada": "Descartada",
    }
    return labels.get(status, "Pendente de análise")


def show_knowledge_gaps(client, profile: dict) -> None:
    """Exibe sugestões de lacunas somente no painel administrativo."""
    st.divider()
    st.subheader("Dúvidas sem resposta")
    st.caption(
        "Perguntas que não encontraram uma orientação adequada são agrupadas por semelhança textual. "
        "A análise considera o histórico completo e consulta novamente a Base de conhecimento ativa."
    )

    try:
        gap_data = load_knowledge_gap_data(
            client,
            role=str(profile.get("role") or ""),
        )
        suggestions = build_knowledge_gap_suggestions(
            gap_data.get("candidates", []),
            gap_data.get("reviews", []),
            gap_data.get("articles", []),
        )
    except KnowledgeGapRepositoryError as error:
        st.warning(
            "Não foi possível carregar as dúvidas sem resposta. "
            "Confira se a migração da Etapa 3.11 foi executada no Supabase."
        )
        st.caption(str(error))
        return

    if not suggestions:
        st.success("Nenhuma dúvida sem resposta pendente foi identificada no histórico analisado.")
        return

    pending_count = sum(item["status"] == "pendente" for item in suggestions)
    recurring_count = sum(item["occurrences"] >= 2 for item in suggestions)
    metric_cols = st.columns(3)
    metric_cols[0].metric("Grupos identificados", len(suggestions))
    metric_cols[1].metric("Perguntas recorrentes", recurring_count)
    metric_cols[2].metric("Pendentes de análise", pending_count)

    filter_col, refresh_col = st.columns([3, 1], vertical_alignment="bottom")
    with filter_col:
        gap_filter = st.selectbox(
            "Filtrar sugestões",
            ["Todas", "Somente recorrentes", "Pendentes de análise", "Em análise", "Artigo já cadastrado", "Descartadas"],
            key="knowledge_gap_filter",
        )
    with refresh_col:
        if st.button("Atualizar lista", key="refresh_knowledge_gaps", use_container_width=True):
            st.rerun()

    status_filter_map = {
        "Pendentes de análise": "pendente",
        "Em análise": "em_analise",
        "Artigo já cadastrado": "artigo_cadastrado",
        "Descartadas": "descartada",
    }
    visible_suggestions = suggestions
    if gap_filter == "Somente recorrentes":
        visible_suggestions = [item for item in suggestions if item["occurrences"] >= 2]
    elif gap_filter in status_filter_map:
        expected_status = status_filter_map[gap_filter]
        visible_suggestions = [item for item in suggestions if item["status"] == expected_status]

    if not visible_suggestions:
        st.info("Nenhuma sugestão corresponde ao filtro selecionado.")
        return

    profile_id = str(profile.get("id") or "")
    for item in visible_suggestions:
        departments = ", ".join(item.get("departments") or []) or "Não identificado"
        title = (
            f"{item['recurrence_label']} · {item['occurrences']} ocorrência(s) · "
            f"{departments}"
        )
        with st.expander(title):
            st.markdown("**Pergunta de referência**")
            st.write(item.get("canonical_question") or "Pergunta não disponível.")
            examples = item.get("examples") or []
            if examples:
                st.markdown("**Exemplos de perguntas semelhantes**")
                for example in examples:
                    st.write(f"• {example}")
            st.caption(
                f"Primeira ocorrência: {_format_request_datetime(item.get('first_seen') or '')} · "
                f"Última ocorrência: {_format_request_datetime(item.get('last_seen') or '')}"
            )
            st.caption("A identificação é textual; perguntas semelhantes podem exigir conferência humana.")

            current_status = item.get("status") or "pendente"
            choices = ["pendente", "em_analise", "artigo_cadastrado", "descartada"]
            if current_status not in choices:
                current_status = "pendente"
            with st.form(f"knowledge_gap_review_{item['group_key']}"):
                selected_status = st.selectbox(
                    "Situação da revisão",
                    choices,
                    index=choices.index(current_status),
                    format_func=_knowledge_gap_status_label,
                    key=f"knowledge_gap_status_{item['group_key']}",
                )
                admin_note = st.text_area(
                    "Observação administrativa (opcional)",
                    value=item.get("admin_note") or "",
                    max_chars=1000,
                    key=f"knowledge_gap_note_{item['group_key']}",
                    placeholder="Registre o que precisa ser verificado ou a decisão tomada...",
                )
                submitted = st.form_submit_button("Salvar revisão", use_container_width=True)
            if submitted:
                try:
                    save_knowledge_gap_review(
                        client,
                        role=str(profile.get("role") or ""),
                        admin_id=profile_id,
                        group_key=item["group_key"],
                        canonical_question=item["canonical_question"],
                        status=selected_status,
                        admin_note=admin_note,
                    )
                    st.success("Revisão registrada.")
                    st.rerun()
                except KnowledgeGapRepositoryError as error:
                    st.error(str(error))

            if st.button(
                "Criar artigo a partir desta sugestão",
                key=f"create_article_from_gap_{item['group_key']}",
                use_container_width=True,
            ):
                suggested_departments = item.get("departments") or []
                preferred_department = next(
                    (name for name in suggested_departments if name in DEPARTMENTS),
                    DEPARTMENTS[0],
                )
                st.session_state["knowledge_article_prefill"] = {
                    "departamento": preferred_department,
                    "pergunta_exemplo": item.get("canonical_question") or "",
                    "group_key": item.get("group_key"),
                    "canonical_question": item.get("canonical_question") or "",
                    "admin_note": item.get("admin_note") or "",
                }
                st.session_state["requested_admin_section"] = "Base de conhecimento"
                st.rerun()


def show_knowledge_articles(client, profile: dict) -> None:
    """Permite ao administrador cadastrar, editar, ativar e desativar artigos."""
    st.subheader("Base de conhecimento")
    st.caption(
        "Gerencie os procedimentos utilizados pelo Chat. Somente conteúdos ativos são consultados pela IA. "
        "A desativação preserva o artigo e o histórico dos atendimentos."
    )
    role = str(profile.get("role") or "")
    admin_id = str(profile.get("id") or "")
    if role != "admin":
        st.error("Somente administradores podem gerenciar a Base de conhecimento.")
        return

    prefill = st.session_state.get("knowledge_article_prefill") or {}
    form_version = int(st.session_state.get("knowledge_article_form_version", 0))
    form_suffix = str(form_version)
    with st.expander("Cadastrar novo artigo", expanded=bool(prefill)):
        if prefill:
            st.info(
                "A pergunta de exemplo foi preenchida a partir de uma lacuna identificada. "
                "Revise todos os campos e confirme a fonte antes de cadastrar."
            )
        with st.form(f"create_knowledge_article_form_{form_suffix}"):
            department_default = prefill.get("departamento")
            department_index = DEPARTMENTS.index(department_default) if department_default in DEPARTMENTS else 0
            new_department = st.selectbox(
                "Departamento",
                DEPARTMENTS,
                index=department_index,
                key=f"new_article_department_{form_suffix}",
            )
            new_subject = st.text_input(
                "Assunto",
                value=str(prefill.get("assunto") or ""),
                max_chars=160,
                key=f"new_article_subject_{form_suffix}",
                placeholder="Ex.: Inclusão de dependentes no plano de saúde",
            )
            new_keywords = st.text_input(
                "Palavras-chave (separe por ponto e vírgula)",
                max_chars=500,
                key=f"new_article_keywords_{form_suffix}",
                placeholder="Ex.: dependente; plano de saúde; inclusão; benefício",
            )
            new_example = st.text_area(
                "Pergunta de exemplo",
                value=str(prefill.get("pergunta_exemplo") or ""),
                max_chars=500,
                key=f"new_article_example_{form_suffix}",
            )
            new_answer = st.text_area(
                "Resposta / procedimento aprovado",
                max_chars=10000,
                height=180,
                key=f"new_article_answer_{form_suffix}",
                placeholder="Insira somente orientações verificadas e aprovadas pela área responsável.",
            )
            new_source = st.text_input(
                "Fonte documental",
                max_chars=250,
                key=f"new_article_source_{form_suffix}",
                placeholder="Ex.: Manual de Recursos Humanos, versão e data",
            )
            create_submitted = st.form_submit_button(
                "Cadastrar artigo", type="primary", use_container_width=True
            )
        if create_submitted:
            try:
                created = create_knowledge_article(
                    client,
                    role=role,
                    article_data={
                        "departamento": new_department,
                        "assunto": new_subject,
                        "palavras_chave": new_keywords,
                        "pergunta_exemplo": new_example,
                        "resposta": new_answer,
                        "fonte": new_source,
                        "ativo": True,
                    },
                )
                article_id = str(created.get("id") or "")
                linked_gap = False
                if prefill.get("group_key") and prefill.get("canonical_question"):
                    try:
                        previous_note = str(prefill.get("admin_note") or "").strip()
                        completion_note = f"Artigo {article_id} cadastrado e ativado."
                        combined_note = "\n".join(
                            part for part in (previous_note, completion_note) if part
                        )[:1000]
                        save_knowledge_gap_review(
                            client,
                            role=role,
                            admin_id=admin_id,
                            group_key=str(prefill["group_key"]),
                            canonical_question=str(prefill["canonical_question"]),
                            status="artigo_cadastrado",
                            admin_note=combined_note,
                        )
                        linked_gap = True
                    except KnowledgeGapRepositoryError:
                        linked_gap = False
                st.session_state.pop("knowledge_article_prefill", None)
                st.session_state["knowledge_article_form_version"] = form_version + 1
                st.success(f"Artigo {article_id} cadastrado e ativado.")
                if linked_gap:
                    st.info("A lacuna de conhecimento relacionada foi marcada como artigo cadastrado.")
                elif prefill.get("group_key"):
                    st.warning(
                        "O artigo foi cadastrado, mas não foi possível atualizar a revisão da lacuna. "
                        "Você poderá marcar essa revisão manualmente."
                    )
                st.rerun()
            except KnowledgeAdminRepositoryError as error:
                st.error(str(error))

    search_col, department_col, status_col = st.columns([2, 1, 1])
    with search_col:
        article_search = st.text_input(
            "Pesquisar artigos", key="knowledge_article_search",
            placeholder="ID, assunto, palavra-chave ou pergunta...",
        )
    with department_col:
        article_department = st.selectbox(
            "Departamento", ["Todos", *DEPARTMENTS], key="knowledge_article_department"
        )
    with status_col:
        article_status = st.selectbox(
            "Situação", ["Todos", "Ativos", "Inativos"], key="knowledge_article_status"
        )

    try:
        articles = list_admin_knowledge_articles(
            client,
            role=role,
            search=article_search,
            department=article_department,
            active_filter=article_status,
        )
    except KnowledgeAdminRepositoryError as error:
        st.error(str(error))
        st.caption("Confira a migração da Etapa 3.12 e as permissões administrativas no Supabase.")
        return

    active_count = sum(article.get("ativo") is True for article in articles)
    inactive_count = len(articles) - active_count
    metric_cols = st.columns(3)
    metric_cols[0].metric("Artigos encontrados", len(articles))
    metric_cols[1].metric("Ativos", active_count)
    metric_cols[2].metric("Inativos", inactive_count)
    if not articles:
        st.info("Nenhum artigo corresponde aos filtros selecionados.")
        return

    for article in articles:
        article_id = str(article.get("id") or "")
        article_active = article.get("ativo") is True
        label = "Ativo" if article_active else "Inativo"
        with st.expander(f"{article_id} · {article.get('assunto') or 'Sem assunto'} · {label}"):
            with st.form(f"edit_knowledge_article_{article_id}"):
                current_department = article.get("departamento")
                department_index = DEPARTMENTS.index(current_department) if current_department in DEPARTMENTS else 0
                edit_department = st.selectbox(
                    "Departamento", DEPARTMENTS, index=department_index,
                    key=f"edit_department_{article_id}",
                )
                edit_subject = st.text_input(
                    "Assunto", value=str(article.get("assunto") or ""), max_chars=160,
                    key=f"edit_subject_{article_id}",
                )
                edit_keywords = st.text_input(
                    "Palavras-chave", value=str(article.get("palavras_chave") or ""), max_chars=500,
                    key=f"edit_keywords_{article_id}",
                )
                edit_example = st.text_area(
                    "Pergunta de exemplo", value=str(article.get("pergunta_exemplo") or ""), max_chars=500,
                    key=f"edit_example_{article_id}",
                )
                edit_answer = st.text_area(
                    "Resposta / procedimento", value=str(article.get("resposta") or ""), max_chars=10000,
                    height=160, key=f"edit_answer_{article_id}",
                )
                edit_source = st.text_input(
                    "Fonte documental", value=str(article.get("fonte") or ""), max_chars=250,
                    key=f"edit_source_{article_id}",
                )
                edit_active = st.checkbox(
                    "Artigo ativo (disponível para consulta no Chat)", value=article_active,
                    key=f"edit_active_{article_id}",
                )
                edit_submitted = st.form_submit_button(
                    "Salvar alterações", use_container_width=True
                )
            st.caption("O identificador é permanente. Artigos inativos permanecem no histórico, mas não são usados pelo Chat.")
            if edit_submitted:
                try:
                    update_knowledge_article(
                        client,
                        role=role,
                        article_id=article_id,
                        article_data={
                            "departamento": edit_department,
                            "assunto": edit_subject,
                            "palavras_chave": edit_keywords,
                            "pergunta_exemplo": edit_example,
                            "resposta": edit_answer,
                            "fonte": edit_source,
                            "ativo": edit_active,
                        },
                    )
                    st.success(f"Artigo {article_id} atualizado.")
                    st.rerun()
                except KnowledgeAdminRepositoryError as error:
                    st.error(str(error))


def show_service_history(client, user_id: str) -> None:
    st.subheader("Histórico")
    st.caption("Consulte suas solicitações, acompanhe as respostas e continue a conversa quando necessário.")

    try:
        requests = list_user_service_requests(client, user_id, limit=50)
    except ServiceRequestRepositoryError:
        st.error(
            "Não foi possível carregar seu histórico. Verifique se a estrutura de "
            "solicitações foi atualizada no Supabase e tente novamente."
        )
        return

    if not requests:
        st.info("Você ainda não tem solicitações no histórico.")
        return

    try:
        feedback_rows = list_user_service_request_feedback(client, user_id, limit=100)
    except ServiceRequestRepositoryError:
        feedback_rows = []
        st.warning("Não foi possível carregar suas avaliações anteriores.")
    feedback_by_request = {
        str(row.get("request_id")): row
        for row in feedback_rows
        if row.get("request_id")
    }

    st.caption(f"Exibindo {len(requests)} solicitação(ões), da mais recente à mais antiga.")
    for item in requests:
        protocol = str(item.get("protocolo") or "Código do atendimento indisponível")
        created_at = _format_request_datetime(item.get("created_at", ""))
        status = str(item.get("status") or "")
        with st.expander(f"Código {protocol} · {_status_label(status)} · {created_at}"):
            st.markdown("**Sua pergunta**")
            st.write(item.get("pergunta") or "Pergunta não registrada.")
            st.markdown("**Resposta inicial**")
            st.markdown(item.get("resposta") or "Nenhuma resposta foi registrada.")
            if item.get("departamento"):
                st.caption(f"Área: {item['departamento']}")
            if item.get("artigo_id"):
                source_label = f"Artigo {item['artigo_id']}"
                if item.get("fonte"):
                    source_label += f" · {item['fonte']}"
                st.caption(f"Orientação baseada em: {source_label}")

            if status == "aguardando_confirmacao":
                st.warning("Sua pergunta ainda não foi enviada à Equipe de Suporte.")
                _render_support_choice(client, str(item.get("id") or ""), key_prefix="history_choice")

            st.divider()
            st.markdown("**Conversa com a Equipe de Suporte**")
            _show_request_messages(client, str(item.get("id") or ""))

            if status in {"encaminhar", "em_atendimento", "aguardando_usuario"}:
                with st.form(f"user_reply_form_{item['id']}"):
                    additional_info = st.text_area(
                        "Adicionar informação à solicitação",
                        placeholder="Acrescente detalhes que possam ajudar a Equipe de Suporte...",
                        max_chars=4000,
                        key=f"user_reply_text_{item['id']}",
                    )
                    submitted = st.form_submit_button("Enviar informação", use_container_width=True)
                if submitted:
                    try:
                        post_service_request_message(client, str(item["id"]), additional_info)
                        st.success("Informação enviada à Equipe de Suporte.")
                        st.rerun()
                    except ServiceRequestRepositoryError as error:
                        st.error(str(error))

            # A avaliação é liberada somente quando a orientação ou o atendimento foi concluído.
            if status in EVALUATABLE_REQUEST_STATUSES:
                existing_feedback = feedback_by_request.get(str(item.get("id") or ""))
                st.divider()
                st.markdown("**Avalie este atendimento**")
                if existing_feedback:
                    rating = int(existing_feedback.get("rating") or 0)
                    stars = "★" * max(0, min(rating, 5)) + "☆" * (5 - max(0, min(rating, 5)))
                    st.success(f"Sua avaliação: {stars} ({rating}/5)")
                    if existing_feedback.get("comment"):
                        st.caption("Seu comentário:")
                        st.write(existing_feedback["comment"])
                    st.caption("Obrigado por ajudar a melhorar o ConectaDesk IA!")
                else:
                    st.caption("Sua opinião é importante. 1 estrela = Não ajudou · 5 estrelas = Ajudou muito. O comentário é opcional.")
                    with st.form(f"feedback_form_{item['id']}"):
                        rating = st.radio(
                            "Nota",
                            options=[1, 2, 3, 4, 5],
                            horizontal=True,
                            format_func=lambda value: f"{value} ★",
                            key=f"feedback_rating_{item['id']}",
                        )
                        feedback_comment = st.text_area(
                            "Comentário (opcional)",
                            max_chars=1000,
                            placeholder="Conte-nos o que podemos melhorar...",
                            key=f"feedback_comment_{item['id']}",
                        )
                        feedback_submitted = st.form_submit_button(
                            "Enviar avaliação", use_container_width=True
                        )
                    if feedback_submitted:
                        try:
                            create_service_request_feedback(
                                client,
                                user_id,
                                str(item["id"]),
                                rating,
                                feedback_comment,
                            )
                            st.success("Obrigado! Sua avaliação foi registrada.")
                            st.rerun()
                        except ServiceRequestRepositoryError as error:
                            st.error(str(error))


def show_support_queue(client, profile: dict, gemini_api_key: str, gemini_model: str) -> None:
    st.subheader("Solicitações Recebidas")
    st.caption(
        "Solicitações que precisam de acompanhamento. Ao atender uma solicitação, "
        "a IA prepara um resumo do contexto para evitar que o funcionário repita a história."
    )
    if st.button("Atualizar solicitações", key="refresh_support_queue"):
        st.rerun()
    try:
        requests = list_support_requests(client, limit=100)
    except ServiceRequestRepositoryError:
        st.error("Não foi possível carregar as solicitações. Verifique seu acesso à Equipe de Suporte e as permissões no Supabase.")
        return

    if not requests:
        st.success("Não há solicitações abertas no momento.")
        return

    st.caption(f"{len(requests)} solicitação(ões) aguardando acompanhamento.")
    current_user_id = str(profile.get("id") or "")
    role = str(profile.get("role") or "user")

    for item in requests:
        request_id = str(item.get("id") or "")
        protocol = str(item.get("protocolo") or "Código do atendimento indisponível")
        status = str(item.get("status") or "")
        created_at = _format_request_datetime(item.get("created_at", ""))
        requester = str(item.get("solicitante_nome") or "Funcionário")
        title = f"Código {protocol} · {_status_label(status)} · {requester}"

        with st.expander(title):
            st.caption(f"Aberto em {created_at}")
            if item.get("departamento"):
                st.caption(f"Área: {item['departamento']}")
            st.markdown("**Dúvida enviada pelo funcionário**")
            st.write(item.get("pergunta") or "Pergunta não registrada.")

            assigned_to = str(item.get("assigned_to") or "")
            is_assigned_to_me = assigned_to == current_user_id
            can_manage = role == "admin" or is_assigned_to_me

            if item.get("resumo_atendimento"):
                st.info("**Resumo da conversa — preparado com IA**\n\n" + str(item["resumo_atendimento"]))

            if status == "encaminhar" and not assigned_to:
                if st.button("Atender solicitação", key=f"claim_{request_id}", use_container_width=True):
                    try:
                        claimed = claim_service_request(client, request_id)
                        summary = summarize_assigned_request(
                            client,
                            claimed,
                            gemini_api_key,
                            model_id=gemini_model or DEFAULT_GEMINI_MODEL,
                        )
                        st.success("Solicitação atribuída a você.")
                        if summary.get("status") == "resumido" and not summary.get("salvo"):
                            st.info("Resumo gerado para esta sessão, mas não foi possível salvá-lo no banco.")
                        elif summary.get("status") != "resumido":
                            st.info("O resumo pela IA não ficou disponível. A pergunta original e as mensagens continuam acessíveis.")
                        st.rerun()
                    except ServiceRequestRepositoryError as error:
                        st.error(str(error))

            elif can_manage:
                st.success("Esta solicitação está sob sua responsabilidade.")
                st.markdown("**Conversa**")
                _show_request_messages(client, request_id)

                with st.form(f"attendant_reply_form_{request_id}"):
                    reply = st.text_area(
                        "Mensagem para o funcionário",
                        placeholder="Escreva a orientação ou solicite informações adicionais...",
                        max_chars=4000,
                        key=f"attendant_reply_text_{request_id}",
                    )
                    submitted = st.form_submit_button("Enviar resposta", use_container_width=True)
                if submitted:
                    try:
                        post_service_request_message(client, request_id, reply)
                        st.success("Mensagem enviada ao funcionário.")
                        st.rerun()
                    except ServiceRequestRepositoryError as error:
                        st.error(str(error))

                if st.button("Concluir solicitação", key=f"close_{request_id}", type="secondary", use_container_width=True):
                    try:
                        close_service_request(client, request_id)
                        st.success("Solicitação concluída.")
                        st.rerun()
                    except ServiceRequestRepositoryError as error:
                        st.error(str(error))
            elif assigned_to:
                st.info("Esta solicitação já está sob responsabilidade de outra pessoa da Equipe de Suporte. Você pode acompanhar a conversa, mas somente a pessoa responsável ou a administração pode responder.")

def show_authenticated_home(client, gemini_api_key: str, gemini_model: str) -> None:
    profile = st.session_state.get("current_profile", {})
    full_name = profile.get("full_name") or "Funcionário"
    role = profile.get("role", "user")
    role_names = {
        "user": "Funcionário",
        "attendant": "Equipe de Suporte",
        "admin": "Administrador",
    }

    profile_id = str(profile.get("id") or "")
    if st.session_state.get("chat_owner_id") != profile_id:
        st.session_state["chat_owner_id"] = profile_id
        st.session_state["chat_messages"] = []
    st.session_state.setdefault("chat_messages", [])

    with st.sidebar:
        show_brand_title(compact=True)
        st.write(f"**{full_name}**")
        st.caption(role_names.get(role, "Funcionário"))
        st.divider()
        if st.button("Nova conversa", use_container_width=True):
            st.session_state["chat_messages"] = []
            st.session_state["home_view"] = CHAT_VIEW
            st.rerun()
        if st.button("Sair da conta", use_container_width=True):
            sign_out(client)
            st.session_state.pop("current_profile", None)
            st.session_state.pop("chat_messages", None)
            st.session_state.pop("chat_owner_id", None)
            st.session_state.pop("home_view", None)
            st.rerun()
        if not gemini_api_key:
            st.warning(
                "A chave GEMINI_API_KEY não está configurada. "
                "O chat usará o texto original da base quando localizar um artigo."
            )

    show_brand_title(compact=True)
    st.caption(f"Perfil de acesso: {role_names.get(role, 'Usuário')}")
    if role == "user":
        available_views = [CHAT_VIEW, HISTORY_VIEW]
    elif role == "admin":
        available_views = [ADMIN_VIEW, CHAT_VIEW, SUPPORT_VIEW]
    else:
        available_views = [CHAT_VIEW, SUPPORT_VIEW]
    if st.session_state.get("home_view") not in available_views:
        st.session_state["home_view"] = available_views[0]
    selected_view = st.radio(
        "Área",
        available_views,
        horizontal=True,
        key="home_view",
        label_visibility="collapsed",
    )

    if selected_view == ADMIN_VIEW:
        show_admin_dashboard(client, profile)
        return
    if selected_view == HISTORY_VIEW:
        show_service_history(client, profile_id)
        return
    if selected_view == SUPPORT_VIEW:
        show_support_queue(client, profile, gemini_api_key, gemini_model)
        return

    st.subheader("Chat")
    st.markdown(
        "Faça uma pergunta sobre os procedimentos internos da ConectaTech. "
        "O ConectaDesk IA consulta primeiro os conteúdos aprovados da Base de conhecimento e só então "
        "utiliza a IA para preparar uma resposta."
    )
    st.caption("Assuntos disponíveis: Recursos Humanos, TI, Financeiro e Administrativo.")

    if not st.session_state["chat_messages"]:
        with st.container(border=True):
            st.markdown("**Comece por uma dúvida como:**")
            st.write("• Como faço para solicitar minhas férias?")
            st.write("• Esqueci minha senha de acesso à empresa. Como recupero?")
            st.write("• Como faço a prestação de contas de uma viagem?")
            st.write("• Como reservo uma sala para uma reunião?")

    question = st.chat_input("Digite sua pergunta para o ConectaDesk IA...")
    if question:
        st.session_state["chat_messages"].append(
            {"role": "user", "content": question}
        )
        with st.spinner("Consultando as orientações e preparando sua resposta..."):
            result = process_question(
                client,
                question,
                gemini_api_key,
                model_id=gemini_model or DEFAULT_GEMINI_MODEL,
            )

        # Perguntas sem orientação segura aguardam a escolha do funcionário.
        # Os demais resultados continuam sendo registrados com seu status normal.
        processing_status = str(result.get("status") or "")
        # Preserva o resultado original da recuperação, mesmo quando o usuário
        # escolhe depois não enviar a solicitação ao suporte.
        result["processing_status"] = processing_status
        needs_support_choice = requires_support_choice(result)
        stored_status = "aguardando_confirmacao" if needs_support_choice else None
        try:
            saved_request = create_service_request(
                client,
                profile_id,
                question,
                result,
                status_override=stored_status,
            )
            result["protocolo"] = saved_request.get("protocolo")
            result["request_id"] = saved_request.get("id")
            result["created_at"] = saved_request.get("created_at")
            result["registro_salvo"] = True
            result["requires_support_choice"] = needs_support_choice
            if needs_support_choice:
                result["status"] = "aguardando_confirmacao"
        except ServiceRequestRepositoryError:
            result["registro_salvo"] = False
            result["requires_support_choice"] = False
            result["registro_aviso"] = (
                "A resposta foi preparada, mas não foi possível salvar sua solicitação. "
                "Tente novamente antes de pedir ajuda à Equipe de Suporte."
            )

        st.session_state["chat_messages"].append(
            {
                "role": "assistant",
                "content": result.get("resposta", "Não foi possível processar sua pergunta."),
                "status": result.get("status", "erro_api"),
                "aviso": result.get("aviso", ""),
                "fonte": result.get("fonte"),
                "sugestoes": result.get("sugestoes", []),
                "protocolo": result.get("protocolo"),
                "request_id": result.get("request_id"),
                "requires_support_choice": result.get("requires_support_choice", False),
                "processing_status": result.get("processing_status", ""),
                "registro_salvo": result.get("registro_salvo", False),
                "registro_aviso": result.get("registro_aviso", ""),
            }
        )

    for message in st.session_state["chat_messages"]:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant":
                status = message.get("status")
                if status == "fallback_base":
                    st.warning(message.get("aviso") or "Orientação apresentada diretamente a partir do artigo cadastrado.")
                elif status == "aguardando_confirmacao":
                    original_status = message.get("processing_status")
                    if original_status == "fallback_base":
                        st.warning(message.get("aviso") or "A orientação foi apresentada diretamente a partir do artigo cadastrado.")
                    elif original_status in {"erro_base", "erro_api", "incompleto"}:
                        st.warning("Não foi possível concluir a resposta automática. Você pode pedir ajuda à Equipe de Suporte.")
                    request_id = str(message.get("request_id") or "")
                    if message.get("requires_support_choice") and request_id:
                        _render_support_choice(client, request_id, key_prefix="chat_choice")
                elif status == "encaminhar":
                    if message.get("registro_salvo"):
                        st.success("Sua solicitação foi enviada para a Equipe de Suporte.")
                    else:
                        st.error("Não foi possível registrar sua solicitação para a Equipe de Suporte.")
                elif status == "nao_encaminhado":
                    st.caption("Sua pergunta não foi enviada à Equipe de Suporte.")
                elif status == "esclarecer":
                    suggestions = message.get("sugestoes") or []
                    if suggestions:
                        st.caption("Procedimentos possivelmente relacionados: " + "; ".join(suggestions))
                elif status in {"erro_base", "erro_api", "incompleto"}:
                    st.error("Não foi possível concluir a resposta automaticamente.")

                protocol = message.get("protocolo")
                if protocol:
                    st.caption(f"Código do atendimento: {protocol}")
                elif message.get("registro_salvo") is False:
                    st.error(message.get("registro_aviso") or "Não foi possível salvar sua solicitação.")

                source = message.get("fonte")
                if source:
                    source_parts = [
                        f"Artigo {source.get('id', '')}",
                        source.get("departamento", ""),
                        source.get("assunto", ""),
                    ]
                    source_label = " · ".join(part for part in source_parts if part)
                    st.caption(f"Orientação baseada em: {source_label}")
                    if source.get("fonte"):
                        st.caption(f"Referência: {source['fonte']}")


def main() -> None:
    missing = get_missing_config()
    if missing:
        show_setup_message(missing)
        st.stop()

    try:
        client = get_supabase_client()
    except Exception:
        show_brand_title()
        st.error(
            "Não foi possível iniciar a conexão com o Supabase. Confira as configurações "
            "e tente novamente."
        )
        st.stop()

    process_auth_callback(client)
    gemini_api_key = _read_secret("GEMINI_API_KEY")
    gemini_model = _read_secret("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)

    # Confere a identidade com o Supabase em vez de confiar apenas nos dados da tela.
    if st.session_state.get("current_profile"):
        profile = st.session_state["current_profile"]
        try:
            user_response = client.auth.get_user()
            verified_user = getattr(user_response, "user", None)
            if not verified_user or str(verified_user.id) != str(profile.get("id")):
                st.session_state.pop("current_profile", None)
        except Exception:
            st.session_state.pop("current_profile", None)

    if st.session_state.get("password_reset_ready"):
        _show_flash_messages()
        show_password_reset_screen(client)
    elif st.session_state.get("current_profile"):
        show_authenticated_home(client, gemini_api_key, gemini_model)
    else:
        show_auth_screen(client)


if __name__ == "__main__":
    main()
