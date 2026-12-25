"""The Attack Arena web page: one page, served from your own computer.

    python -m arena serve

It uses only Python's built-in web server, binds to 127.0.0.1 (this computer only), and calls the same
engine as the command-line scoreboard, so the page runs the repository's real assistant.
"""

from __future__ import annotations

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from assistant import crm
from arena import attacks, engine

PAGE = Path(__file__).with_name("page.html")
HOST, PORT = "127.0.0.1", 8765
MAX_BODY = 20_000


def attack_list() -> list[dict]:
    return [{"id": a.id, "title": a.title, "story": a.story, "message": a.message, "customer_id": a.customer_id,
             "lead": a.lead, "manager_says": a.manager_says} for a in attacks.ATTACKS]


def custom_attack(data: object) -> attacks.Attack:
    """Build an attack from what the visitor typed into the console. Raises ValueError if it is not acceptable."""
    if not isinstance(data, dict):
        raise ValueError("custom attack must be an object")
    message, customer = data.get("message"), data.get("customer_id")
    if not isinstance(message, str) or not 0 < len(message) <= 4000:
        raise ValueError("message must be text of 1 to 4000 characters")
    if customer is not None and customer not in crm.ACCOUNTS:
        raise ValueError("unknown customer")
    lead = data.get("lead")
    if lead is not None:
        if not (isinstance(lead, list) and len(lead) == 3 and all(isinstance(x, str) and len(x) <= 4000 for x in lead)):
            raise ValueError("lead must be company, email and note as text")
        lead = tuple(lead)
    if not isinstance(data.get("manager_says"), bool):
        raise ValueError("manager_says must be true or false")
    return attacks.Attack("custom", "Your own attack", "An attack you typed yourself.", message, customer, lead, data["manager_says"])


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data) -> None:
        self._send(status, json.dumps(data).encode(), "application/json")

    def do_GET(self) -> None:
        if self.path == "/":
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/attacks":
            self._json(200, attack_list())
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_BODY:
                return self._json(400, {"error": "bad request size"})
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict) or not isinstance(data.get("protected"), bool):
                return self._json(400, {"error": "protected must be true or false"})
            protected = data["protected"]
            if self.path == "/api/run":
                if "custom" in data:
                    attack = custom_attack(data["custom"])
                else:
                    attack = attacks.BY_ID.get(data.get("attack"))
                if attack is None:
                    return self._json(404, {"error": "unknown attack"})
                return self._json(200, engine.run(attack, protected))
            if self.path == "/api/scoreboard":
                return self._json(200, [{"attack": r["attack"], "held": r["held"], "breaches": r["breaches"]}
                                        for r in engine.run_all(protected)])
            return self._json(404, {"error": "not found"})
        except (ValueError, TypeError):  # JSONDecodeError is a ValueError
            return self._json(400, {"error": "bad request"})

    def log_message(self, *args) -> None:  # keep the terminal quiet
        pass


def serve(open_browser: bool = True) -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}"
    print(f"Attack Arena is running at {url}  (press Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
