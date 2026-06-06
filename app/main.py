from __future__ import annotations

import json
from functools import lru_cache
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from app.rag import NetAppRAG


@lru_cache(maxsize=1)
def get_rag() -> NetAppRAG:
    return NetAppRAG(data_dir=Path("data"))


class ChatbotHandler(BaseHTTPRequestHandler):
    server_version = "NetAppRAG/1.0"

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._send_file(Path("app/static/index.html"), "text/html; charset=utf-8")
        elif parsed.path == "/health":
            rag = get_rag()
            self._send_json({"status": "ok", "chunks": len(rag.chunks)})
        else:
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/chat":
            payload = self._read_json()
            message = str(payload.get("message", "")).strip()
            top_k = self._top_k(payload)
            if not message:
                self._send_json({"error": "message is required"}, status=HTTPStatus.BAD_REQUEST)
                return
            self._send_json(get_rag().answer(message, top_k=top_k))
        elif parsed.path == "/api/search":
            payload = self._read_json()
            query = str(payload.get("query", "")).strip()
            top_k = self._top_k(payload)
            if not query:
                self._send_json({"error": "query is required"}, status=HTTPStatus.BAD_REQUEST)
                return
            rag = get_rag()
            results = rag.search(query, top_k=top_k)
            self._send_json({"results": [rag.source_payload(result) for result in results]})
        else:
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

    def log_message(self, format: str, *args: object) -> None:
        return

    def _read_json(self) -> dict[str, object]:
        length = int(self.headers.get("content-length", "0"))
        if length == 0:
            return {}
        raw_body = self.rfile.read(length).decode("utf-8")
        return json.loads(raw_body)

    def _top_k(self, payload: dict[str, object]) -> int:
        raw_value = payload.get("top_k", 5)
        value = int(raw_value) if str(raw_value).isdigit() else 5
        return min(max(value, 1), 10)

    def _send_file(self, path: Path, content_type: str) -> None:
        if not path.exists():
            self._send_json({"error": "File not found"}, status=HTTPStatus.NOT_FOUND)
            return
        body = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, payload: dict[str, object], status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run(host: str = "127.0.0.1", port: int = 8000) -> None:
    server = ThreadingHTTPServer((host, port), ChatbotHandler)
    print(f"NetApp Troubleshooting RAG Chatbot running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run()
