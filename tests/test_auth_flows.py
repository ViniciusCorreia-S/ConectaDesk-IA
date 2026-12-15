import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from services.auth_service import get_authenticated_profile, sign_up, verify_signup_code


class TestAuthFlows(unittest.TestCase):
    def test_cadastro_publico_nao_define_perfil(self):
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
        )

        self.assertTrue(ok)
        self.assertTrue(needs_confirmation)
        payload = client.auth.sign_up.call_args.args[0]
        self.assertEqual(payload["options"]["data"]["full_name"], "Pessoa Exemplo")
        self.assertNotIn("role", payload["options"]["data"])

    def test_confirmacao_usa_tipo_email(self):
        client = Mock()
        client.auth.verify_otp.return_value = SimpleNamespace(
            user=SimpleNamespace(id="user-123")
        )

        ok, _, user_id = verify_signup_code(client, "pessoa@exemplo.com", "123456")

        self.assertTrue(ok)
        self.assertEqual(user_id, "user-123")
        self.assertEqual(client.auth.verify_otp.call_args.args[0]["type"], "email")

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
