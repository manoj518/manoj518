import json
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer

from app.main import ChatbotHandler
from app.rag import NetAppRAG


def test_search_finds_snapmirror_guidance() -> None:
    rag = NetAppRAG()
    results = rag.search("SnapMirror transfer failing peer unhealthy", top_k=3)
    assert results
    assert any("SnapMirror" in result.chunk.heading for result in results)


def test_extractive_answer_includes_sources() -> None:
    rag = NetAppRAG()
    response = rag.answer("LUN is not visible to my host", top_k=3)
    assert response["mode"] == "extractive"
    assert response["sources"]
    assert "LUN" in response["answer"]


def test_chat_endpoint() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), ChatbotHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        connection = HTTPConnection("127.0.0.1", server.server_port)
        body = json.dumps({"message": "NFS mount permission denied", "top_k": 3})
        connection.request("POST", "/api/chat", body=body, headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        payload = json.loads(response.read().decode("utf-8"))
        assert response.status == 200
        assert payload["sources"]
        assert "answer" in payload
    finally:
        server.shutdown()
        server.server_close()
