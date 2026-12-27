"""The real Gemini SDK, pointed at a local stand-in for Google's server."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.services.llm_service import GeminiClient, GroundedAnswer, LLMError

REPLY = {"supported": True, "answer": "The charge is 3%.", "source_ids": [1]}


class FakeGemini(BaseHTTPRequestHandler):
    status = 200
    delay = 0.0
    requests: list = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeGemini.requests.append((self.path, body))
        time.sleep(FakeGemini.delay)
        payload = (
            {"candidates": [{"content": {"parts": [{"text": json.dumps(REPLY)}], "role": "model"}}]}
            if FakeGemini.status == 200
            else {"error": {"code": FakeGemini.status, "message": "nope", "status": "ERROR"}}
        )
        try:
            self.send_response(FakeGemini.status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(payload).encode())
        except (BrokenPipeError, ConnectionResetError):
            pass  # the client gave up, as in the timeout test

    def log_message(self, *args):
        pass


@pytest.fixture
def base_url(monkeypatch):
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        monkeypatch.delenv(name, raising=False)
    FakeGemini.status, FakeGemini.delay, FakeGemini.requests = 200, 0.0, []
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeGemini)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def client(base_url, timeout=15.0):
    return GeminiClient("test-key", "gemini-test", timeout, base_url=base_url)


def test_request_is_structured_and_reply_is_parsed(base_url):
    result = client(base_url).generate("Be grounded.", "Question?", GroundedAnswer)

    assert result == GroundedAnswer(**REPLY)
    path, body = FakeGemini.requests[0]
    assert path.endswith("models/gemini-test:generateContent")
    assert body["systemInstruction"]["parts"][0]["text"] == "Be grounded."
    assert body["generationConfig"]["responseMimeType"] == "application/json"
    assert "temperature" not in body["generationConfig"]


@pytest.mark.parametrize(
    ("status", "code", "message"),
    [
        (429, 429, "quota"),
        (403, 503, "API key"),
        (404, 503, "gemini-test"),
        (500, 503, "unavailable"),
    ],
)
def test_service_errors_become_helpful_messages(base_url, status, code, message):
    FakeGemini.status = status

    with pytest.raises(LLMError) as failure:
        client(base_url).generate("s", "p", GroundedAnswer)

    assert failure.value.status_code == code
    assert message in failure.value.message
    # Only server errors are retried, twice.
    assert len(FakeGemini.requests) == (3 if status >= 500 else 1)


def test_slow_reply_times_out(base_url):
    FakeGemini.delay = 13.0

    with pytest.raises(LLMError) as failure:
        client(base_url, timeout=11.0).generate("s", "p", GroundedAnswer)

    assert failure.value.status_code == 504


def test_missing_key_is_reported():
    with pytest.raises(LLMError, match="LLM_API_KEY"):
        GeminiClient("", "gemini-test").generate("s", "p", GroundedAnswer)
