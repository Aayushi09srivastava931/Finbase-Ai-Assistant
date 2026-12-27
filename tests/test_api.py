"""HTTP API behaviour."""

import pytest
from conftest import FakeEmbedder, FakeLLM, answer
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import factory
from app.services.llm_service import LLMError

QUESTION = "What is the widget foreclosure charge?"


@pytest.fixture
def make_client(settings, monkeypatch):
    monkeypatch.setattr(factory, "create_embedder", lambda _: FakeEmbedder())
    clients = []

    def build(*replies):
        services = factory.build_services(settings, llm=FakeLLM(*replies))
        client = TestClient(create_app(settings, services), raise_server_exceptions=False)
        client.__enter__()
        clients.append(client)
        return client

    yield build
    for client in clients:
        client.__exit__(None, None, None)


def test_chat_returns_answer_sources_and_conversation_id(make_client):
    client = make_client(answer("The charge is 3%.", 1))
    body = client.post("/api/chat", json={"question": QUESTION}).json()

    assert body["answer"] == "The charge is 3%."
    assert body["grounded"] is True
    assert body["conversation_id"]
    assert body["sources"][0]["document"] == "sample_5.pdf"
    assert body["sources"][0]["page"] == 1


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"question": "   "}, "Please enter a question."),
        ({"question": "x" * 501}, "under 500 characters"),
        ({"question": "hi", "conversation_id": "../etc"}, "pattern"),
        ({}, "required"),
    ],
)
def test_invalid_requests_are_explained(make_client, payload, message):
    response = make_client().post("/api/chat", json=payload)

    assert response.status_code == 422
    assert message in response.json()["detail"]


@pytest.mark.parametrize(
    ("failure", "status"),
    [(LLMError("Quota used up.", 429), 429), (RuntimeError("secret internals"), 500)],
)
def test_failures_return_safe_messages(make_client, failure, status):
    response = make_client(failure).post("/api/chat", json={"question": QUESTION})

    assert response.status_code == status
    assert "secret internals" not in response.text


def test_health_and_reset(make_client):
    client = make_client()

    assert client.get("/api/health").json()["status"] == "ok"
    assert client.delete("/api/chat/abc123").status_code == 204
    assert client.get("/").json() == {"message": "FinBase API is running"}


def test_only_indexed_documents_are_served(make_client):
    client = make_client()

    assert client.get("/api/documents/sample_5.pdf").headers["content-type"] == "application/pdf"
    assert client.get("/api/documents/.env").status_code == 404
    assert client.get("/api/documents/..%2F.env").status_code == 404


def test_cors_allows_only_the_configured_frontend(make_client):
    client = make_client()
    allowed = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    other = client.get("/api/health", headers={"Origin": "https://example.com"})

    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in other.headers
