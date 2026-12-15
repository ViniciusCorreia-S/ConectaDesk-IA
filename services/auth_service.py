"""Operações de autenticação e validação básica do ConectaDesk IA."""

import re
from typing import Any


EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
ALLOWED_ROLES = {"user", "attendant", "admin"}


def validate_email(email: str) -> bool:
    return bool(email and EMAIL_PATTERN.match(email.strip()))


def validate_password(password: str) -> bool:
    return bool(password and len(password) >= 8)


def validate_registration(full_name: str, email: str, password: str, confirm_password: str) -> str | None:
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
        return "Confirme seu e-mail usando o código enviado antes de entrar."
    if "already registered" in raw or "user already registered" in raw:
        return "Este e-mail já possui cadastro. Tente entrar na sua conta."
    if "password should be" in raw or "weak password" in raw:
        return "A senha não atende aos requisitos definidos no Supabase."
    return f"Não foi possível {action}. Verifique os dados e a configuração do Supabase."


def sign_up(client: Any, full_name: str, email: str, password: str, confirm_password: str) -> tuple[bool, str, bool]:
    validation_error = validate_registration(full_name, email, password, confirm_password)
    if validation_error:
        return False, validation_error, False

    try:
        response = client.auth.sign_up(
            {
                "email": email.strip().lower(),
                "password": password,
                "options": {"data": {"full_name": full_name.strip()}},
            }
        )
        user = getattr(response, "user", None)
        session = getattr(response, "session", None)
        if not user:
            return False, "O Supabase não retornou a confirmação do cadastro. Tente novamente.", False
        if session:
            return True, "Cadastro concluído. Você já pode utilizar sua conta.", False
        return True, "Cadastro iniciado. Informe o código enviado ao seu e-mail para confirmar a conta.", True
    except Exception as error:
        return False, _error_message(error, "criar sua conta"), False


def verify_signup_code(client: Any, email: str, code: str) -> tuple[bool, str, str | None]:
    if not code or not code.strip():
        return False, "Informe o código recebido por e-mail.", None
    try:
        response = client.auth.verify_otp(
            {"email": email, "token": code.strip(), "type": "email"}
        )
        user = getattr(response, "user", None)
        if not user:
            return False, "Não foi possível confirmar o cadastro. Solicite um novo código.", None
        return True, "Cadastro confirmado.", str(user.id)
    except Exception as error:
        return False, _error_message(error, "confirmar seu cadastro"), None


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


def request_password_reset(client: Any, email: str) -> tuple[bool, str]:
    if not validate_email(email):
        return False, "Informe um endereço de e-mail válido."
    try:
        client.auth.reset_password_for_email(email.strip().lower())
        return True, "Se o endereço estiver cadastrado, você receberá um código de recuperação."
    except Exception:
        # Não revela se a conta existe; informa somente a falha operacional.
        return False, "Não foi possível solicitar a recuperação agora. Tente novamente mais tarde."


def complete_password_reset(client: Any, email: str, code: str, new_password: str, confirm_password: str) -> tuple[bool, str]:
    if not code or not code.strip():
        return False, "Informe o código recebido por e-mail."
    if not validate_password(new_password):
        return False, "A nova senha deve possuir pelo menos 8 caracteres."
    if new_password != confirm_password:
        return False, "As senhas informadas não são iguais."

    try:
        client.auth.verify_otp(
            {"email": email, "token": code.strip(), "type": "recovery"}
        )
        client.auth.update_user({"password": new_password})
        client.auth.sign_out()
        return True, "Senha alterada com sucesso. Entre novamente usando sua nova senha."
    except Exception as error:
        return False, _error_message(error, "redefinir sua senha")


def get_authenticated_profile(client: Any, user_id: str) -> tuple[dict[str, Any] | None, str | None]:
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
                "Confirme se o script database/schema.sql foi executado no Supabase."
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
        # A sessão local será removida pela aplicação mesmo se a chamada falhar.
        pass
