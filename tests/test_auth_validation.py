import unittest

from services.auth_service import (
    validate_email,
    validate_password,
    validate_registration,
)


class TestAuthValidation(unittest.TestCase):
    def test_email_valido(self):
        self.assertTrue(validate_email("alguem@exemplo.com"))

    def test_email_invalido(self):
        self.assertFalse(validate_email("email-invalido"))

    def test_senha_minima(self):
        self.assertTrue(validate_password("senha123"))
        self.assertFalse(validate_password("123"))

    def test_cadastro_valido(self):
        self.assertIsNone(
            validate_registration(
                "Pessoa Exemplo", "pessoa@exemplo.com", "senha1234", "senha1234"
            )
        )

    def test_senhas_diferentes(self):
        self.assertIn(
            "não são iguais",
            validate_registration(
                "Pessoa Exemplo", "pessoa@exemplo.com", "senha1234", "outrasenha"
            ),
        )

    def test_nome_curto(self):
        self.assertIsNotNone(
            validate_registration("Li", "li@exemplo.com", "senha1234", "senha1234")
        )


if __name__ == "__main__":
    unittest.main()
