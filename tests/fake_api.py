"""A local stand-in for the model service, so the real SDK can be tested without any cost."""

from __future__ import annotations

import json
import socketserver
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Tuple

import anthropic

USAGE = {"input_tokens": 1000, "output_tokens": 200}


def message(text: str, stop_reason: str = "end_turn", **usage: Any) -> Dict[str, Any]:
    return {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-haiku-5-5",
        "content": [{"type": "thinking", "thinking": "", "signature": "s"},
                    {"type": "text", "text": text}],
        "stop_reason": stop_reason, "stop_sequence": None, "usage": {**USAGE, **usage},
    }


class _Server(ThreadingHTTPServer):
    def server_bind(self) -> None:
        """Without the standard version's reverse DNS lookup, which can hang for many seconds."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class FakeApi:
    """Answers each request with respond(request body), a pair of HTTP status and JSON body."""

    def __init__(self, test: unittest.TestCase,
                 respond: Callable[[Dict[str, Any]], Tuple[int, Any]]) -> None:
        self.requests: List[Dict[str, Any]] = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["content-length"])))
                fake.requests.append(body)
                status, answer = respond(body)
                if status == 0:  # hang up without an answer
                    self.close_connection = True
                    return
                content = json.dumps(answer).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("retry-after-ms", "1")
                self.send_header("content-length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)

            def log_message(self, *_: Any) -> None:
                pass

        server = _Server(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        test.addCleanup(server.server_close)
        test.addCleanup(server.shutdown)
        self.client = anthropic.Anthropic(
            api_key="test", base_url=f"http://127.0.0.1:{server.server_port}", max_retries=2)
        test.addCleanup(self.client.close)
