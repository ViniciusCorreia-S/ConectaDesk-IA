import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from services.auth_service import (
    complete_password_reset,
    get_authenticated_profile,
    request_password_reset,
    sign_up,
    verify_email_token_hash,
)


class TestAuthFlows(unittest.TestCase):
    def test_cadastro_publico_nao_define_perfil_e_redireciona_por_link(self):
        client = Mock()
        client.auth.sign_up.return_value = SimpleNamespace(
            user=SimpleNamespace(id="user-123"), session=None
        )

        ok, message, needs_confirmation = sign_up(
            client,
            "Pessoa Exemplo",
            "pessoa@exemplo.com",
            "senha1234",
            "senha1234",
            "http://localhost:8501/?cd_action=signup",
        )

        self.assertTrue(ok)
        self.assertTrue(needs_confirmation)
        self.assertIn("link", message.lower())
        payload = client.auth.sign_up.call_args.args[0]
        self.assertEqual(payload["options"]["data"]["full_name"], "Pessoa Exemplo")
        self.assertNotIn("role", payload["options"]["data"])
        self.assertEqual(
            payload["options"]["email_redirect_to"],
            "http://localhost:8501/?cd_action=signup",
        )

    def test_cadastro_rejeita_url_de_retorno_vazia(self):
        client = Mock()
        ok, message, needs_confirmation = sign_up(
            client, "Pessoa Exemplo", "pessoa@exemplo.com", "senha1234", "senha1234", ""
        )
        self.assertFalse(ok)
        self.assertFalse(needs_confirmation)
        self.assertIn("retorno", message.lower())
        client.auth.sign_up.assert_not_called()

    def test_confirmacao_valida_token_hash(self):
        client = Mock()
        client.auth.verify_otp.return_value = SimpleNamespace(
            user=SimpleNamespace(id="user-123")
        )

        ok, message, user_id = verify_email_token_hash(client, "hash-confirmacao", "email")

        self.assertTrue(ok)
        self.assertEqual(user_id, "user-123")
        client.auth.verify_otp.assert_called_once_with(
            {"token_hash": "hash-confirmacao", "type": "email"}
        )

    def test_recuperacao_valida_token_hash(self):
        client = Mock()
        client.auth.verify_otp.return_value = SimpleNamespace(
            user=SimpleNamespace(id="user-123")
        )

        ok, _, user_id = verify_email_token_hash(client, "hash-recuperacao", "recovery")

        self.assertTrue(ok)
        self.assertEqual(user_id, "user-123")
        client.auth.verify_otp.assert_called_once_with(
            {"token_hash": "hash-recuperacao", "type": "recovery"}
        )

    def test_tipo_de_token_nao_permitido_e_rejeitado(self):
        client = Mock()
        ok, _, user_id = verify_email_token_hash(client, "hash", "invite")
        self.assertFalse(ok)
        self.assertIsNone(user_id)
        client.auth.verify_otp.assert_not_called()

    def test_token_vazio_e_rejeitado(self):
        client = Mock()
        ok, _, user_id = verify_email_token_hash(client, " ", "email")
        self.assertFalse(ok)
        self.assertIsNone(user_id)
        client.auth.verify_otp.assert_not_called()

    def test_pedido_de_recuperacao_usa_link_com_retorno(self):
        client = Mock()
        ok, message = request_password_reset(
            client,
            "pessoa@exemplo.com",
            "http://localhost:8501/?cd_action=recovery",
        )
        self.assertTrue(ok)
        self.assertIn("link", message.lower())
        client.auth.reset_password_for_email.assert_called_once_with(
            "pessoa@exemplo.com",
            {"redirect_to": "http://localhost:8501/?cd_action=recovery"},
        )

    def test_redefinicao_atualiza_senha_e_finaliza_sessao(self):
        client = Mock()
        ok, message = complete_password_reset(client, "senhaNova123", "senhaNova123")
        self.assertTrue(ok)
        self.assertIn("alterada", message.lower())
        client.auth.update_user.assert_called_once_with({"password": "senhaNova123"})
        client.auth.sign_out.assert_called_once_with({"scope": "local"})

    def test_redefinicao_nao_permite_senhas_diferentes(self):
        client = Mock()
        ok, message = complete_password_reset(client, "senhaNova123", "outraSenha123")
        self.assertFalse(ok)
        self.assertIn("iguais", message)
        client.auth.update_user.assert_not_called()

    def test_perfil_com_papel_desconhecido_vira_usuario(self):
        client = Mock()
        query = client.table.return_value.select.return_value.eq.return_value.limit.return_value
        query.execute.return_value = SimpleNamespace(
            data=[{"id": "user-123", "full_name": "Pessoa", "role": "superadmin"}]
        )

        profile, error = get_authenticated_profile(client, "user-123")

        self.assertIsNone(error)
        self.assertEqual(profile["role"], "user")


if __name__ == "__main__":
    unittest.main()
