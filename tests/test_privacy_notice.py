"""Testes da funcionalidade de Aviso de Privacidade."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from services.auth_service import sign_up
from services.privacy_notice import (
    PRIVACY_NOTICE_VERSION,
    load_privacy_notice,
)


class PrivacyNoticeTests(unittest.TestCase):
    def test_version_is_1_0(self):
        self.assertEqual(PRIVACY_NOTICE_VERSION, "1.0")

    def test_notice_document_is_available(self):
        notice = load_privacy_notice()
        self.assertIn("Aviso de Privacidade", notice)
        self.assertIn("Lei Geral de Proteção de Dados", notice)

    def test_notice_explains_ai_and_user_rights(self):
        notice = load_privacy_notice()
        self.assertIn("Google Gemini", notice)
        self.assertIn("Direitos do titular", notice)
        self.assertIn("prazo de retenção", notice.lower())

    def test_signup_sends_notice_version_in_user_metadata(self):
        auth = Mock()
        auth.sign_up.return_value = SimpleNamespace(
            user=SimpleNamespace(id="user-123"), session=None
        )
        client = SimpleNamespace(auth=auth)

        ok, _, needs_confirmation = sign_up(
            client,
            "Pessoa de Teste",
            "teste@example.com",
            "Senha1234",
            "Senha1234",
            "https://example.com/",
            privacy_notice_version=PRIVACY_NOTICE_VERSION,
        )

        self.assertTrue(ok)
        self.assertTrue(needs_confirmation)
        payload = auth.sign_up.call_args.args[0]
        self.assertEqual(
            payload["options"]["data"]["privacy_notice_version"],
            PRIVACY_NOTICE_VERSION,
        )

    def test_signup_rejects_outdated_notice_version(self):
        auth = Mock()
        client = SimpleNamespace(auth=auth)

        ok, message, needs_confirmation = sign_up(
            client,
            "Pessoa de Teste",
            "teste@example.com",
            "Senha1234",
            "Senha1234",
            "https://example.com/",
            privacy_notice_version="0.9",
        )

        self.assertFalse(ok)
        self.assertFalse(needs_confirmation)
        self.assertIn("Aviso de Privacidade", message)
        auth.sign_up.assert_not_called()


if __name__ == "__main__":
    unittest.main()
