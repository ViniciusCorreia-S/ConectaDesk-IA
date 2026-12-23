"""Testes de fumaça das telas, com Supabase simulado."""
import unittest
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

REQ = "repositories.service_request_repository."
ITEM = {"id": "r1", "protocolo": "CD-1", "pergunta": "<b>Férias?</b>", "status": "encaminhar",
        "created_at": "2026-01-05T12:00:00+00:00"}


class UiSmokeTests(unittest.TestCase):
    def run_app(self, role=None, view=None):
        client = MagicMock()
        client.auth.get_user.return_value.user.id = "u1"
        data = {"requests": [ITEM], "feedback": []}
        patches = {
            "repositories.supabase_client.get_missing_config": [],
            "repositories.supabase_client.get_supabase_client": client,
            REQ + "list_user_service_requests": [ITEM],
            REQ + "list_user_service_request_feedback": [],
            REQ + "list_support_requests": [ITEM],
            REQ + "list_service_request_messages": [],
        }
        mocks = [patch(k, return_value=v) for k, v in patches.items()]
        mocks.append(patch("repositories.admin_dashboard_repository.load_admin_dashboard_data", return_value=data))
        started = [m.start() for m in mocks]
        self.addCleanup(patch.stopall)
        app = AppTest.from_file("../app.py", default_timeout=30)
        if role:
            app.session_state["current_profile"] = {"id": "u1", "role": role, "full_name": "Ana"}
        if view:
            app.session_state["home_view"] = view
        app.run()
        self.assertEqual(list(app.exception), [])
        return app, started[-1]

    def test_auth_screen(self):
        app, _ = self.run_app()
        self.assertEqual(len(app.tabs), 3)

    def test_views_by_role(self):
        for role, views in {"user": ["Chat", "Histórico"], "attendant": ["Chat", "Central de Suporte"],
                            "admin": ["Dashboard", "Chat", "Central de Suporte"]}.items():
            for view in views:
                with self.subTest(role=role, view=view):
                    self.run_app(role, view)

    def test_dashboard_blocked_for_others(self):
        for role in ("user", "attendant"):
            _, dashboard = self.run_app(role, "Dashboard")
            dashboard.assert_not_called()
