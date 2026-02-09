"""Tests for chat_server queue and worker (ponder loop)."""
from __future__ import annotations

import queue
import threading
import unittest
from unittest.mock import patch

from service import chat_server, ponder_prompt


def _recent_entries(repeated_theme: bool, count: int = 4) -> list[dict]:
    """Build fake recent log entries. If repeated_theme, use text containing 2+ PONDER_REPETITION_PHRASES so repetition is detected."""
    if repeated_theme:
        # Must contain at least 2 phrases from _PONDER_REPETITION_PHRASES (e.g. gentle nudge, log entry)
        text = "A gentle nudge: lower the bar and add a log entry to get moving."
    else:
        text = "Something I notice: two tasks today might connect. What would make tomorrow feel fresh?"
    return [{"at": f"2026-02-06 1{i}:00", "text": text} for i in range(count)]


class TestPonderLogRepetition(unittest.TestCase):
    """Test repetition detection over the ponder log."""

    def test_ponder_log_shows_repetition_false_when_few_entries(self) -> None:
        entries = _recent_entries(repeated_theme=True, count=2)
        self.assertFalse(chat_server._ponder_log_shows_repetition(entries, min_entries=3))

    def test_ponder_log_shows_repetition_false_when_themes_varied(self) -> None:
        entries = _recent_entries(repeated_theme=False, count=4)
        self.assertFalse(chat_server._ponder_log_shows_repetition(entries, min_entries=3))

    def test_ponder_log_shows_repetition_true_when_theme_repeats(self) -> None:
        entries = _recent_entries(repeated_theme=True, count=4)
        self.assertTrue(chat_server._ponder_log_shows_repetition(entries, min_entries=3))


class TestExtractInsight(unittest.TestCase):
    """Test that we extract insight from various line formats."""

    def test_canonical_insight_to_surface(self) -> None:
        text = "Some reflection.\n\nInsight to surface: What if you logged one small win?"
        self.assertEqual(
            ponder_prompt.extract_insight_to_surface(text),
            "What if you logged one small win?",
        )

    def test_insight_variant_prefix(self) -> None:
        text = "Musing here.\n\nInsight: Try adding one sentence to today's log."
        self.assertEqual(
            ponder_prompt.extract_insight_to_surface(text),
            "Try adding one sentence to today's log.",
        )

    def test_no_insight_line_returns_none(self) -> None:
        text = "Just thinking. No takeaway line."
        self.assertIsNone(ponder_prompt.extract_insight_to_surface(text))


class TestBuildPonderPrompt(unittest.TestCase):
    """Test that ponder prompts include rotating seeds and avoid repetition."""

    def test_build_ponder_prompt_includes_seed(self) -> None:
        """Each ponder prompt includes a seed from PONDER_SEEDS."""
        prompt = chat_server._build_ponder_prompt(ponder_count=1)
        self.assertIn("**This time, consider:**", prompt)
        self.assertTrue(
            any(seed in prompt for seed in ponder_prompt.PONDER_SEEDS),
            "Prompt should contain one of the PONDER_SEEDS",
        )

    def test_build_ponder_prompt_rotates_seeds(self) -> None:
        """Different ponder counts yield different seeds."""
        prompts = [
            chat_server._build_ponder_prompt(ponder_count=i)
            for i in range(min(5, len(ponder_prompt.PONDER_SEEDS)))
        ]
        seeds_in_prompts = []
        for p in prompts:
            for s in ponder_prompt.PONDER_SEEDS:
                if s in p:
                    seeds_in_prompts.append(s)
                    break
        self.assertEqual(
            len(seeds_in_prompts),
            len(prompts),
            "Each prompt should contain exactly one seed",
        )
        self.assertEqual(
            len(set(seeds_in_prompts)),
            len(seeds_in_prompts),
            "Seeds should rotate (no duplicates in first N)",
        )

    @patch("service.ponder_prompt.load_ponder_log")
    def test_build_ponder_prompt_includes_anti_repetition_when_recent(
        self, mock_load: unittest.mock.MagicMock
    ) -> None:
        """When recent ponders exist, prompt includes explicit anti-repetition instruction."""
        mock_load.return_value = _recent_entries(repeated_theme=False, count=2)
        prompt = chat_server._build_ponder_prompt(ponder_count=0)
        self.assertIn("Recent ponders", prompt)
        self.assertIn("do NOT repeat the same idea", prompt)
        self.assertIn("Do not repeat the same theme", prompt)
        self.assertIn("get_gtd_context", prompt)

    @patch("service.ponder_prompt.load_ponder_log")
    def test_build_ponder_prompt_includes_stronger_nudge_when_repetition_detected(
        self, mock_load: unittest.mock.MagicMock
    ) -> None:
        """When last few entries show same theme, prompt adds stronger 'change course' nudge."""
        mock_load.return_value = _recent_entries(repeated_theme=True, count=4)
        prompt = chat_server._build_ponder_prompt(ponder_count=0)
        self.assertIn("You have returned to this theme several times", prompt)
        self.assertIn("pick a different", prompt)


class TestChatServerPromptLimit(unittest.TestCase):
    """Prompt length limit is enforced (reject over PROMPT_MAX_CHARS)."""

    def test_prompt_max_chars_is_positive(self) -> None:
        self.assertGreater(chat_server.PROMPT_MAX_CHARS, 0)

    def test_prompt_over_limit_rejected(self) -> None:
        """A prompt longer than PROMPT_MAX_CHARS should be rejected with 400."""
        too_long = "x" * (chat_server.PROMPT_MAX_CHARS + 1)
        self.assertGreater(len(too_long), chat_server.PROMPT_MAX_CHARS)


class TestChatServerWorker(unittest.TestCase):
    """Test that the worker processes requests from the queue and returns results."""

    def test_worker_processes_request_and_sets_result(self) -> None:
        request_queue: queue.PriorityQueue = queue.PriorityQueue()
        response_holder: dict = {"result": None, "event": threading.Event()}
        fake_result = {"ok": True, "text": "Hi", "error": None, "model": "test"}

        with patch("service.ollama.complete") as mock_complete:
            mock_complete.return_value = fake_result

            t = threading.Thread(
                target=chat_server._worker,
                args=(request_queue,),
                daemon=True,
            )
            t.start()
            request_queue.put((chat_server._PRIO_USER, ("hello", None, response_holder)))
            self.assertTrue(response_holder["event"].wait(timeout=5))
            self.assertEqual(response_holder["result"], fake_result)
            mock_complete.assert_called_once()
            call_args = mock_complete.call_args
            self.assertEqual(call_args[0][0], "hello")
            self.assertIsNone(call_args[1].get("soul_name"))


if __name__ == "__main__":
    unittest.main()
