"""
Local GTD API server. Exposes gtd_service over HTTP so the system can use
an API instead of external bash commands. Run with:

  python -m service.gtd_api_server

Serves on port 8766 by default (GTD_LOCAL_API_PORT). Point GTD_API_URL at
http://127.0.0.1:8766 to use this server; the TUI and Cursor skills then
call this API with no subprocess calls from the client.
"""
from __future__ import annotations

import json
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler

from . import gtd_service

DEFAULT_PORT = 8766


class GTDAPIHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, body: dict) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def _parse_path(self) -> tuple[str, str]:
        # path is like /capture or /runbooks/weekly-review
        path = urllib.parse.unquote(self.path)
        if "?" in path:
            path = path.split("?")[0]
        path = path.strip("/")
        parts = path.split("/", 1)
        segment = parts[0] or ""
        rest = parts[1] if len(parts) > 1 else ""
        return segment, rest

    def do_GET(self) -> None:
        segment, rest = self._parse_path()
        params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)

        try:
            if segment == "what_now":
                r = gtd_service.what_now()
                if isinstance(r, dict):
                    self._send_json(200, r)
                else:
                    self._send_json(200, {"ok": True, "text": str(r), "error": None})
                return
            if segment == "dashboard":
                r = gtd_service.dashboard()
                self._send_json(200, r)
                return
            if segment == "inbox":
                r = gtd_service.list_inbox()
                self._send_json(200, r)
                return
            if segment == "daily_log":
                date = (params.get("date") or ["today"])[0]
                r = gtd_service.daily_log(date=date)
                self._send_json(200, r)
                return
            if segment == "runbooks":
                if not rest:
                    names = gtd_service.list_runbooks()
                    self._send_json(200, {"runbooks": names})
                    return
                r = gtd_service.get_runbook_content(rest)
                self._send_json(200, r)
                return
            if segment == "skills":
                if not rest:
                    names = gtd_service.list_skills()
                    self._send_json(200, {"skills": names})
                    return
                r = gtd_service.get_skill_content(rest)
                self._send_json(200, r)
                return
            if segment == "commands":
                from .gtd_commands import GTD_COMMANDS
                commands = [{"name": c[0], "help": c[2], "aliases": c[3]} for c in GTD_COMMANDS]
                self._send_json(200, {"commands": commands})
                return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return

        self._send_json(404, {"ok": False, "error": f"Unknown path: {segment}"})

    def do_POST(self) -> None:
        segment, _ = self._parse_path()
        if segment != "capture":
            self._send_json(404, {"ok": False, "error": f"Unknown path: {segment}"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length).decode() if length else "{}"
            body = json.loads(raw)
            description = (body.get("description") or "").strip()
            if not description:
                self._send_json(400, {"ok": False, "error": "Missing description", "path": None, "output": ""})
                return
            r = gtd_service.capture(description)
            self._send_json(200, r)
        except json.JSONDecodeError as e:
            self._send_json(400, {"ok": False, "error": str(e), "path": None, "output": ""})
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e), "path": None, "output": ""})

    def log_message(self, format: str, *args) -> None:
        # Quiet by default; override to log if needed
        pass


def main() -> None:
    import os
    port = int(os.environ.get("GTD_LOCAL_API_PORT", str(DEFAULT_PORT)))
    server = HTTPServer(("127.0.0.1", port), GTDAPIHandler)
    print(f"GTD local API at http://127.0.0.1:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
