"""Tests for gtd_service (capture, dashboard, list_tasks, list_projects, API vs script)."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from service.gtd_service import (
    capture,
    dashboard,
    list_tasks,
    list_projects,
    process_daily_log_for_tasks,
)


class TestGtdServiceCapture(unittest.TestCase):
    """Test capture with and without API."""

    def test_capture_empty_description_returns_error(self) -> None:
        r = capture("")
        self.assertFalse(r.get("ok"))
        self.assertIn("Empty", r.get("error", ""))

    def test_capture_whitespace_only_returns_error(self) -> None:
        r = capture("   ")
        self.assertFalse(r.get("ok"))

    @patch("service.gtd_service._use_api", return_value=True)
    @patch("service.api_client.api_capture")
    def test_capture_with_api_calls_api_client(self, mock_api_capture, _use_api: object) -> None:
        mock_api_capture.return_value = {"ok": True, "path": "/inbox/foo.md", "error": None}
        r = capture("Buy milk")
        self.assertTrue(r.get("ok"))
        self.assertEqual(r.get("path"), "/inbox/foo.md")
        mock_api_capture.assert_called_once_with("Buy milk")

    @patch("service.gtd_service._use_api", return_value=False)
    @patch("service.gtd_service._run_script")
    def test_capture_without_api_calls_run_script(self, mock_run, _use_api: object) -> None:
        mock_run.return_value = (0, "inbox: /path/to/2026-02-08.md", "")
        r = capture("Something")
        self.assertTrue(r.get("ok"))
        self.assertIn("2026-02-08.md", r.get("path", ""))
        mock_run.assert_called_once()
        self.assertEqual(mock_run.call_args[0][0], "gtd-capture")


class TestGtdServiceDashboard(unittest.TestCase):
    """Test dashboard with API."""

    @patch("service.gtd_service._use_api", return_value=True)
    @patch("service.api_client.api_dashboard")
    def test_dashboard_with_api_calls_api_client(self, mock_api_dashboard, _use_api: object) -> None:
        mock_api_dashboard.return_value = {"ok": True, "text": "Tasks: 3", "error": None}
        r = dashboard()
        self.assertTrue(r.get("ok"))
        self.assertIn("Tasks", r.get("text", ""))
        mock_api_dashboard.assert_called_once()


class TestGtdServiceTasksProjects(unittest.TestCase):
    """list_tasks and list_projects require GTD API when not set."""

    @patch("service.gtd_service._use_api", return_value=False)
    def test_list_tasks_without_api_returns_error(self, _use_api: object) -> None:
        r = list_tasks()
        self.assertFalse(r.get("ok"))
        self.assertIn("GTD API", r.get("error", ""))

    @patch("service.gtd_service._use_api", return_value=False)
    def test_list_projects_without_api_returns_error(self, _use_api: object) -> None:
        r = list_projects()
        self.assertFalse(r.get("ok"))
        self.assertIn("GTD API", r.get("error", ""))


class TestGtdServiceProcessDailyLog(unittest.TestCase):
    """process_daily_log_for_tasks requires GTD API."""

    @patch("service.gtd_service._use_api", return_value=False)
    def test_process_daily_log_without_api_returns_error(self, _use_api: object) -> None:
        r = process_daily_log_for_tasks()
        self.assertFalse(r.get("ok"))
        self.assertIn("GTD API", r.get("error", ""))


if __name__ == "__main__":
    unittest.main()
