"""Tests for gtd_commands registry (command names, lookup, and handler wiring)."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from service import gtd_commands


class TestListCommandNames(unittest.TestCase):
    """Test list_command_names returns all primary names."""

    def test_returns_non_empty_list(self):
        names = gtd_commands.list_command_names()
        self.assertIsInstance(names, list)
        self.assertGreater(len(names), 0)

    def test_contains_core_commands(self):
        names = gtd_commands.list_command_names()
        self.assertIn("capture", names)
        self.assertIn("what_now", names)
        self.assertIn("dashboard", names)
        self.assertIn("inbox", names)
        self.assertIn("daily_log", names)
        self.assertIn("runbooks", names)
        self.assertIn("skills", names)
        self.assertIn("context", names)


class TestGetCommand(unittest.TestCase):
    """Test get_command by primary name and alias."""

    def test_get_command_by_primary_name(self):
        handler, help_text = gtd_commands.get_command("capture")
        self.assertIsNotNone(handler)
        self.assertIsNotNone(help_text)
        self.assertIn("inbox", help_text.lower())

    def test_get_command_by_alias(self):
        handler, help_text = gtd_commands.get_command("now")
        self.assertIsNotNone(handler)
        self.assertIsNotNone(help_text)

    def test_get_command_case_insensitive(self):
        h1, _ = gtd_commands.get_command("Capture")
        h2, _ = gtd_commands.get_command("capture")
        self.assertIsNotNone(h1)
        self.assertIs(h1, h2)

    def test_get_command_unknown_returns_none(self):
        self.assertIsNone(gtd_commands.get_command("nonexistent"))
        self.assertIsNone(gtd_commands.get_command(""))


class TestCaptureCommandHandler(unittest.TestCase):
    """Test that capture command is wired and returns expected shape when API unset."""

    @patch("service.gtd_service._use_api", return_value=False)
    @patch("service.gtd_service._run_script")
    def test_capture_handler_calls_service_and_returns_dict(self, mock_run, _use_api):
        mock_run.return_value = (0, "inbox: /path/to/foo.md", "")
        handler, _ = gtd_commands.get_command("capture")
        self.assertIsNotNone(handler)
        r = handler("Buy milk")
        self.assertIsInstance(r, dict)
        self.assertIn("ok", r)
        mock_run.assert_called_once()
        self.assertEqual(mock_run.call_args[0][1], ["Buy milk"])


class TestContextCommandHandler(unittest.TestCase):
    """Test context command returns string (GTD context for prompts)."""

    @patch("service.ollama_tools.get_gtd_context")
    def test_context_handler_returns_string_from_get_gtd_context(self, mock_ctx):
        mock_ctx.return_value = "What now: Review inbox."
        handler, _ = gtd_commands.get_command("context")
        self.assertIsNotNone(handler)
        out = handler(max_chars=500)
        self.assertIsInstance(out, str)
        self.assertEqual(out, "What now: Review inbox.")
        mock_ctx.assert_called_once_with(500)


if __name__ == "__main__":
    unittest.main()
