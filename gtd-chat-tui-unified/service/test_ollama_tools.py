"""Tests for ollama_tools (GTD tools and save_memory limits)."""
from __future__ import annotations

import unittest
from unittest.mock import patch, MagicMock

from service import ollama_tools


class TestSaveMemoryLimit(unittest.TestCase):
    """save_memory truncates content over SAVE_MEMORY_MAX_CHARS."""

    def test_save_memory_rejects_empty(self) -> None:
        self.assertEqual(
            ollama_tools.save_memory(""),
            "No content to save; memory not stored.",
        )
        self.assertEqual(
            ollama_tools.save_memory("   "),
            "No content to save; memory not stored.",
        )

    @patch("service.ollama_tools._load_memories_data")
    @patch("service.ollama_tools._save_memories_data")
    def test_save_memory_truncates_long_content(self, mock_save: MagicMock, mock_load: MagicMock) -> None:
        mock_load.return_value = []
        long_content = "x" * (ollama_tools.SAVE_MEMORY_MAX_CHARS + 500)
        result = ollama_tools.save_memory(long_content)
        self.assertIn("truncated", result.lower())
        mock_save.assert_called_once()
        saved_entries = mock_save.call_args[0][0]
        self.assertEqual(len(saved_entries), 1)
        self.assertLessEqual(len(saved_entries[0]["content"]), ollama_tools.SAVE_MEMORY_MAX_CHARS)
        self.assertTrue(saved_entries[0]["content"].endswith("…"))
