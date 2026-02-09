#!/usr/bin/env python3
"""
Unit tests for GTD API backend (api/gtd_api.py).
Mocks _run() so no real bin scripts are required.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

# Run from repo root; api has no package parent in path
REPO_ROOT = Path(__file__).resolve().parent.parent
API_DIR = REPO_ROOT / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from gtd_api import capture, what_now, dashboard


class TestCapture(unittest.TestCase):
    """Test capture() with mocked _run."""

    @patch("gtd_api._run")
    def test_capture_empty_description(self, mock_run):
        self.assertEqual(
            capture(""),
            {"ok": False, "path": None, "error": "Empty description"},
        )
        self.assertEqual(
            capture("   "),
            {"ok": False, "path": None, "error": "Empty description"},
        )
        mock_run.assert_not_called()

    @patch("gtd_api._run")
    def test_capture_success_with_path(self, mock_run):
        mock_run.return_value = (0, "inbox: /path/to/docs/0-inbox/2026-02-08.md", "")
        r = capture("Buy milk")
        self.assertTrue(r["ok"])
        self.assertIn("2026-02-08.md", r["path"])
        self.assertIsNone(r["error"])
        mock_run.assert_called_once_with("gtd-capture", ["Buy milk"])

    @patch("gtd_api._run")
    def test_capture_success_no_path_in_output(self, mock_run):
        mock_run.return_value = (0, "Done.", "")
        r = capture("Something")
        self.assertTrue(r["ok"])
        self.assertIsNone(r["path"])
        self.assertIsNone(r["error"])

    @patch("gtd_api._run")
    def test_capture_failure(self, mock_run):
        mock_run.return_value = (1, "", "Script failed")
        r = capture("x")
        self.assertFalse(r["ok"])
        self.assertIsNone(r["path"])
        self.assertIn("Script failed", r["error"])


class TestWhatNow(unittest.TestCase):
    """Test what_now() with mocked _run."""

    @patch("gtd_api._run")
    def test_what_now_success(self, mock_run):
        mock_run.return_value = (0, "Review inbox.", "")
        r = what_now()
        self.assertTrue(r["ok"])
        self.assertEqual(r["text"], "Review inbox.")
        self.assertIsNone(r["error"])
        mock_run.assert_called_once_with("gtd-now", ["--plain"])

    @patch("gtd_api._run")
    def test_what_now_failure(self, mock_run):
        mock_run.return_value = (1, "error output", "stderr")
        r = what_now()
        self.assertFalse(r["ok"])
        self.assertEqual(r["text"], "error output")
        self.assertIn("stderr", r["error"])


class TestDashboard(unittest.TestCase):
    """Test dashboard() with mocked _run."""

    @patch("gtd_api._run")
    def test_dashboard_success(self, mock_run):
        mock_run.return_value = (0, "Tasks: 3\nInbox: 2", "")
        r = dashboard()
        self.assertTrue(r["ok"])
        self.assertIn("Tasks", r["text"])
        self.assertIsNone(r["error"])
        mock_run.assert_called_once_with("gtd-dashboard", ["--plain"])

    @patch("gtd_api._run")
    def test_dashboard_failure(self, mock_run):
        mock_run.return_value = (1, "", "dashboard failed")
        r = dashboard()
        self.assertFalse(r["ok"])
        self.assertIn("dashboard failed", r["error"])


if __name__ == "__main__":
    unittest.main()
