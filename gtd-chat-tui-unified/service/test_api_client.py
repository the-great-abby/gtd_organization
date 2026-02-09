"""Tests for api_client (GTD API HTTP client)."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch, MagicMock

from service import api_client


class TestApiClientBaseUrl(unittest.TestCase):
    """Test use_api and _base behavior."""

    @patch("config.GTD_API_URL", None)
    def test_use_api_false_when_unset(self):
        self.assertFalse(api_client.use_api())

    @patch("config.GTD_API_URL", "http://127.0.0.1:8765")
    def test_use_api_true_when_set(self):
        self.assertTrue(api_client.use_api())


class TestApiClientGetPost(unittest.TestCase):
    """Test _get and _post raise when GTD_API_URL not set."""

    @patch("config.GTD_API_URL", None)
    def test_get_raises_when_url_unset(self):
        with self.assertRaises(ValueError) as ctx:
            api_client._get("/what_now")
        self.assertIn("GTD_API_URL", str(ctx.exception))

    @patch("config.GTD_API_URL", None)
    def test_post_raises_when_url_unset(self):
        with self.assertRaises(ValueError) as ctx:
            api_client._post("/capture", {"description": "x"})
        self.assertIn("GTD_API_URL", str(ctx.exception))


class TestApiCapture(unittest.TestCase):
    """Test api_capture with mocked urlopen."""

    @patch("config.GTD_API_URL", "http://test:8765")
    @patch("urllib.request.urlopen")
    def test_api_capture_success(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"ok": True, "path": "/inbox/foo.md"}).encode()
        mock_resp.__enter__ = MagicMock(return_value=mock_resp)
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_resp

        r = api_client.api_capture("Buy milk")
        self.assertTrue(r.get("ok"))
        self.assertEqual(r.get("path"), "/inbox/foo.md")
        mock_urlopen.assert_called_once()
        call_url = mock_urlopen.call_args[0][0].full_url
        self.assertIn("/capture", call_url)

    @patch("config.GTD_API_URL", "http://test:8765")
    @patch("urllib.request.urlopen")
    def test_api_what_now_success(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"ok": True, "text": "Review inbox."}).encode()
        mock_resp.__enter__ = MagicMock(return_value=mock_resp)
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_resp

        r = api_client.api_what_now()
        self.assertTrue(r.get("ok"))
        self.assertEqual(r.get("text"), "Review inbox.")


class TestApiAddDailyLogEntry(unittest.TestCase):
    """Test api_add_daily_log_entry validation."""

    @patch("config.GTD_API_URL", "http://test:8765")
    def test_api_add_daily_log_entry_empty_returns_error(self):
        r = api_client.api_add_daily_log_entry("")
        self.assertFalse(r.get("ok"))
        self.assertIn("No entry", r.get("error", ""))

    @patch("config.GTD_API_URL", "http://test:8765")
    def test_api_add_daily_log_entry_whitespace_only_returns_error(self):
        r = api_client.api_add_daily_log_entry("   ")
        self.assertFalse(r.get("ok"))


if __name__ == "__main__":
    unittest.main()
