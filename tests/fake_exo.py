"""A local fake EXO server (stdlib only) seeded from tests/fixtures, for end-to-end runs.

Run it by hand: python -m tests.fake_exo  (prints the base URL, serves until stopped).
It checks the Basic auth and x-myobapi headers against the seeded test account below.
"""

from __future__ import annotations

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

FIXTURES = Path(__file__).parent / "fixtures"
# Seeded test account: the only credentials the fake accepts. Not a real account.
ACCOUNT = {
    "EXO_USERNAME": "demo",
    "EXO_PASSWORD": "secret",
    "EXO_API_KEY": "key-123",
    "EXO_TOKEN": "token-456",
}


def _load(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text())


class Handler(BaseHTTPRequestHandler):
    server: FakeExo

    def log_message(self, format: str, *args: Any) -> None:  # keep test output quiet
        pass

    def _send(self, status: int, body: Any) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _authorised(self) -> bool:
        wanted = base64.b64encode(
            f"{ACCOUNT['EXO_USERNAME']}:{ACCOUNT['EXO_PASSWORD']}".encode()
        ).decode()
        return (
            self.headers.get("Authorization") == f"Basic {wanted}"
            and self.headers.get("x-myobapi-key") == ACCOUNT["EXO_API_KEY"]
            and self.headers.get("x-myobapi-exotoken") == ACCOUNT["EXO_TOKEN"]
        )

    def do_GET(self) -> None:
        if not self._authorised():
            return self._send(401, {"message": "unauthorised"})
        url = urlsplit(self.path)
        parts = [p for p in url.path.split("/") if p]
        parts[:1] = [parts[0].lower()] if parts else []
        page = int(parse_qs(url.query).get("page", ["1"])[0])
        if parts == ["debtor"]:
            return self._send(200, self.server.debtors if page == 1 else [])
        if len(parts) == 2 and parts[0] == "stockitem":
            item = self.server.stock.get(parts[1])
            if item:
                return self._send(200, item)
        self._send(404, _load("error_body.json"))


class FakeExo(ThreadingHTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Handler)  # port 0: a free port
        self.debtors = _load("debtor_list.json")
        item = _load("stockitem.json")
        self.stock = {str(item["id"]): item}

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"

    def start(self) -> FakeExo:
        threading.Thread(target=self.serve_forever, daemon=True).start()
        return self


if __name__ == "__main__":
    server = FakeExo()
    print(server.base_url, flush=True)
    server.serve_forever()
