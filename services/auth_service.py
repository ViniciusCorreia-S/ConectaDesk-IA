"""Operações de autenticação e validação básica do ConectaDesk IA."""

import re
from typing import Any

from services.privacy_notice import PRIVACY_NOTICE_VERSION

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
ALLOWED_ROLES = {"user", "attendant", "admin"}
ALLOWED_EMAIL_TOKEN_TYPES = {"email", "recovery"}


def validate_email(email: str) -> bool:
    return bool(email and EMAIL_PATTERN.match(email.strip()))


def validate_password(password: str) -> bool:
    return bool(password and len(password) >= 8)


def validate_registration(
    full_name: str, email: str, password: str, confirm_password: str
) -> str | None:
    if not full_name or len(full_name.strip()) < 3:
        return "Informe seu nome completo (mínimo de 3 caracteres)."
    if not validate_email(email):
        return "Informe um endereço de e-mail válido."
    if not validate_password(password):
        return "A senha deve possuir pelo menos 8 caracteres."
    if password != confirm_password:
        return "As senhas informadas não são iguais."
    return None


def _error_message(error: Exception, action: str) -> str:
    """Traduz erros comuns sem expor detalhes técnicos ou credenciais."""
    raw = str(error).lower()
    if "invalid login credentials" in raw:
        return "E-mail ou senha incorretos. Confira os dados e tente novamente."
    if "email not confirmed" in raw:
        return "Confirme seu e-mail pelo link enviado antes de entrar."
    if "already registered" in raw or "user already registered" in raw:
        return "Este e-mail já possui cadastro. Tente entrar na sua conta."
    if "password should be" in raw or "weak password" in raw:
        return "A senha não atende aos requisitos definidos no Supabase."
    if "otp_expired" in raw or "expired" in raw or "invalid token" in raw:
        return "O link expirou ou já foi utilizado. Solicite um novo e-mail."
    if "token_hash" in raw or "invalid grant" in raw:
        return "Não foi possível validar o link. Solicite um novo e-mail e tente novamente."
    if "email address not authorized" in raw:
        return (
            "O Supabase bloqueou o destinatário porque o projeto ainda não está com SMTP próprio. "
            "Confira a configuração de envio de e-mails."
        )
    if "privacy" in raw or "aviso de privacidade" in raw:
        return "É necessário registrar a ciência da versão atual do Aviso de Privacidade."
    return f"Não foi possível {action}. Verifique os dados e a configuração do Supabase."


def sign_up(
    client: Any,
    full_name: str,
    email: str,
    password: str,
    confirm_password: str,
    redirect_to: str,
    privacy_notice_version: str | None = None,
) -> tuple[bool, str, bool]:
    """Cria a conta e solicita confirmação por link de e-mail.

    A tela de cadastro deve informar explicitamente a versão apresentada.
    O parâmetro opcional preserva compatibilidade com testes antigos; no banco,
    o gatilho atualizado exige a metadata da versão vigente para novos cadastros.
    """
    validation_error = validate_registration(full_name, email, password, confirm_password)
    if validation_error:
        return False, validation_error, False
    if not redirect_to:
        return False, "A URL de retorno da confirmação não está configurada.", False
    if privacy_notice_version is not None and privacy_notice_version != PRIVACY_NOTICE_VERSION:
        return False, "O Aviso de Privacidade foi atualizado. Recarregue a página e consulte a versão vigente.", False

    user_metadata = {"full_name": full_name.strip()}
    if privacy_notice_version is not None:
        user_metadata["privacy_notice_version"] = privacy_notice_version

    try:
        response = client.auth.sign_up(
            {
                "email": email.strip().lower(),
                "password": password,
                "options": {
                    "data": user_metadata,
                    "email_redirect_to": redirect_to,
                },
            }
        )
        user = getattr(response, "user", None)
        session = getattr(response, "session", None)
        if not user:
            return False, "O Supabase não retornou a confirmação do cadastro. Tente novamente.", False
        if session:
            return True, "Cadastro concluído. Sua conta já pode ser utilizada.", False
        return (
            True,
            "Cadastro iniciado. Abra o link enviado ao seu e-mail para confirmar sua conta.",
            True,
        )
    except Exception as error:
        return False, _error_message(error, "criar sua conta"), False


def verify_email_token_hash(
    client: Any, token_hash: str, token_type: str
) -> tuple[bool, str, str | None]:
    """Valida um token_hash enviado em link de confirmação ou recuperação.

    O link precisa ter sido montado nos modelos de e-mail do Supabase com
    {{ .TokenHash }} e o tipo correspondente (email ou recovery).
    """
    if not token_hash or not token_hash.strip():
        return False, "O link não contém um token de validação válido.", None
    if token_type not in ALLOWED_EMAIL_TOKEN_TYPES:
        return False, "O tipo de validação do link não é permitido.", None
    try:
        response = client.auth.verify_otp(
            {"token_hash": token_hash.strip(), "type": token_type}
        )
        user = getattr(response, "user", None)
        if not user:
            return False, "Não foi possível validar o link de e-mail.", None
        return True, "Link validado com sucesso.", str(user.id)
    except Exception as error:
        return False, _error_message(error, "validar o link de e-mail"), None


def sign_in(client: Any, email: str, password: str) -> tuple[bool, str, str | None]:
    if not validate_email(email):
        return False, "Informe um e-mail válido.", None
    if not password:
        return False, "Informe sua senha.", None
    try:
        response = client.auth.sign_in_with_password(
            {"email": email.strip().lower(), "password": password}
        )
        user = getattr(response, "user", None)
        if not user:
            return False, "Não foi possível validar sua conta.", None
        return True, "Login realizado.", str(user.id)
    except Exception as error:
        return False, _error_message(error, "entrar na sua conta"), None


def request_password_reset(
    client: Any, email: str, redirect_to: str
) -> tuple[bool, str]:
    if not validate_email(email):
        return False, "Informe um endereço de e-mail válido."
    if not redirect_to:
        return False, "A URL de retorno da recuperação não está configurada."
    try:
        client.auth.reset_password_for_email(
            email.strip().lower(), {"redirect_to": redirect_to}
        )
        return True, "Se o endereço estiver cadastrado, você receberá um link de recuperação."
    except Exception as error:
        return False, _error_message(error, "solicitar a recuperação")


def complete_password_reset(
    client: Any, new_password: str, confirm_password: str
) -> tuple[bool, str]:
    if not validate_password(new_password):
        return False, "A nova senha deve possuir pelo menos 8 caracteres."
    if new_password != confirm_password:
        return False, "As senhas informadas não são iguais."
    try:
        client.auth.update_user({"password": new_password})
        client.auth.sign_out({"scope": "local"})
        return True, "Senha alterada com sucesso. Entre novamente usando sua nova senha."
    except Exception as error:
        return False, _error_message(error, "redefinir sua senha")


def get_authenticated_profile(
    client: Any, user_id: str
) -> tuple[dict[str, Any] | None, str | None]:
    """Obtém o perfil pela sessão autenticada e aplica um papel seguro por padrão."""
    try:
        response = (
            client.table("profiles")
            .select("id, full_name, role")
            .eq("id", user_id)
            .limit(1)
            .execute()
        )
        rows = response.data or []
        if not rows:
            return None, (
                "Seu cadastro de autenticação existe, mas o perfil não foi localizado. "
                "Confirme se o gatilho de criação de perfil está ativo no Supabase."
            )
        profile = dict(rows[0])
        if profile.get("role") not in ALLOWED_ROLES:
            profile["role"] = "user"
        return profile, None
    except Exception:
        return None, (
            "Não foi possível consultar seu perfil. Verifique se o banco foi configurado "
            "e se as políticas de segurança estão ativas."
        )


def sign_out(client: Any) -> None:
    try:
        client.auth.sign_out({"scope": "local"})
    except Exception:
        # A sessão da aplicação também será removida pelo Streamlit.
        pass
