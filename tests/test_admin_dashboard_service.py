import unittest

from services.admin_dashboard_service import build_admin_dashboard_metrics


class AdminDashboardServiceTests(unittest.TestCase):
    def setUp(self):
        self.requests = [
            {"protocolo": "CD-001", "status": "respondido", "departamento": "Recursos Humanos", "created_at": "2026-12-20T15:00:00-03:00"},
            {"protocolo": "CD-002", "status": "fallback_base", "departamento": "Tecnologia da Informação", "created_at": "2026-12-19T15:00:00-03:00"},
            {"protocolo": "CD-003", "status": "encaminhar", "departamento": "Financeiro", "created_at": "2026-12-18T15:00:00-03:00"},
            {"protocolo": "CD-004", "status": "em_atendimento", "departamento": "Financeiro", "assigned_to": "att-1", "created_at": "2026-12-17T15:00:00-03:00"},
            {"protocolo": "CD-005", "status": "encerrado", "departamento": "Administrativo", "assigned_to": "att-2", "created_at": "2026-12-16T15:00:00-03:00"},
            {"protocolo": "CD-006", "status": "aguardando_confirmacao", "departamento": "Administrativo", "created_at": "2026-12-15T15:00:00-03:00"},
            {"protocolo": "CD-007", "status": "nao_encaminhado", "departamento": None, "created_at": "2026-12-14T15:00:00-03:00"},
        ]
        self.feedback = [
            {"request_id": "1", "rating": 5},
            {"request_id": "2", "rating": 4},
            {"request_id": "3", "rating": 3},
            {"request_id": "4", "rating": 1},
            {"request_id": "5", "rating": 8},
        ]

    def test_calculates_main_status_metrics(self):
        metrics = build_admin_dashboard_metrics(self.requests, self.feedback)
        self.assertEqual(metrics["total_requests"], 7)
        self.assertEqual(metrics["ai_responses"], 1)
        self.assertEqual(metrics["article_fallbacks"], 1)
        self.assertEqual(metrics["support_requests"], 3)
        self.assertEqual(metrics["waiting_support"], 1)
        self.assertEqual(metrics["in_progress"], 1)
        self.assertEqual(metrics["completed"], 3)
        self.assertEqual(metrics["waiting_choice"], 1)
        self.assertEqual(metrics["not_forwarded"], 1)

    def test_calculates_average_and_rating_distribution(self):
        metrics = build_admin_dashboard_metrics(self.requests, self.feedback)
        self.assertEqual(metrics["average_rating"], 3.25)
        self.assertEqual(metrics["rating_count"], 4)
        self.assertEqual(metrics["rating_distribution"], {1: 1, 2: 0, 3: 1, 4: 1, 5: 1})

    def test_counts_requests_by_department_and_missing_department(self):
        metrics = build_admin_dashboard_metrics(self.requests, self.feedback)
        counts = {row["Departamento"]: row["Solicitações"] for row in metrics["department_data"]}
        self.assertEqual(counts["Financeiro"], 2)
        self.assertEqual(counts["Administrativo"], 2)
        self.assertEqual(counts["Não identificado"], 1)

    def test_orders_recent_requests_newest_first(self):
        metrics = build_admin_dashboard_metrics(self.requests, self.feedback)
        self.assertEqual(metrics["recent_requests"][0]["Código"], "CD-001")
        self.assertEqual(metrics["recent_requests"][-1]["Código"], "CD-007")

    def test_builds_daily_trend(self):
        metrics = build_admin_dashboard_metrics(self.requests, self.feedback, trend_group="day")
        self.assertEqual(len(metrics["trend_data"]), 7)
        self.assertEqual(metrics["trend_data"][0]["Período"], "14/12/2026")

    def test_orders_trend_chronologically_across_month_boundary(self):
        rows = [
            {"status": "respondido", "created_at": "2026-12-01T12:00:00-03:00"},
            {"status": "respondido", "created_at": "2026-11-30T12:00:00-03:00"},
        ]
        metrics = build_admin_dashboard_metrics(rows, [], trend_group="day")
        self.assertEqual(
            [row["Período"] for row in metrics["trend_data"]],
            ["30/11/2026", "01/12/2026"],
        )

    def test_builds_weekly_trend(self):
        metrics = build_admin_dashboard_metrics(self.requests, self.feedback, trend_group="week")
        self.assertTrue(all("Período" in row for row in metrics["trend_data"]))
        self.assertLessEqual(len(metrics["trend_data"]), 2)

    def test_builds_monthly_trend(self):
        metrics = build_admin_dashboard_metrics(self.requests, self.feedback, trend_group="month")
        self.assertEqual(metrics["trend_data"][0]["Período"], "12/2026")
        self.assertEqual(metrics["trend_data"][0]["Solicitações"], 7)

    def test_empty_data_returns_zero_metrics_and_no_average(self):
        metrics = build_admin_dashboard_metrics([], [])
        self.assertEqual(metrics["total_requests"], 0)
        self.assertEqual(metrics["average_rating"], None)
        self.assertEqual(metrics["rating_count"], 0)
        self.assertEqual(metrics["department_data"], [])

    def test_invalid_ratings_are_ignored(self):
        metrics = build_admin_dashboard_metrics([], [{"rating": "abc"}, {"rating": 0}, {"rating": 5}])
        self.assertEqual(metrics["average_rating"], 5.0)
        self.assertEqual(metrics["rating_count"], 1)

    def test_unknown_trend_group_is_rejected(self):
        with self.assertRaises(ValueError):
            build_admin_dashboard_metrics([], [], trend_group="quarter")

    def test_limits_recent_requests_to_ten(self):
        rows = [
            {"protocolo": f"CD-{i:03d}", "status": "respondido", "created_at": f"2026-12-{20-i:02d}T12:00:00+00:00"}
            for i in range(1, 13)
        ]
        metrics = build_admin_dashboard_metrics(rows, [])
        self.assertEqual(len(metrics["recent_requests"]), 10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
