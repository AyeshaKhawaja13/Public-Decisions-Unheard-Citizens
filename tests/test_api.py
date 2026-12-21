"""API tests for the FastAPI backend used by the React frontend."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import server
from modules.chat_history import ChatHistoryStore
from modules.sample_registry import SAMPLE_DIRECTORY


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "history", ChatHistoryStore(tmp_path / "history"))
    monkeypatch.setattr(server, "_ACTIVE", {})
    return TestClient(server.app)


def _first_sample() -> str:
    return sorted(p.name for p in SAMPLE_DIRECTORY.glob("*.pdf"))[0]


def test_translations_endpoint_serves_all_three_languages(client):
    data = client.get("/api/i18n").json()
    assert set(data) == {"English", "Urdu", "Roman Urdu"}
    assert data["English"]["new_chat"] == "New Chat"
    assert data["English"].keys() == data["Urdu"].keys() == data["Roman Urdu"].keys()


def test_samples_list_includes_official_metadata(client):
    samples = client.get("/api/samples").json()
    assert samples and all(s["filename"].endswith(".pdf") for s in samples)
    assert any(s.get("issuing_authority") for s in samples)


def test_open_sample_creates_a_conversation_and_lists_it(client):
    name = _first_sample()
    response = client.post("/api/documents", data={"language": "English", "sample": name})
    assert response.status_code == 200
    body = response.json()
    assert body["source_id"] == f"sample:{name}"
    assert body["page_count"] and body["text_preview"]
    assert body["messages"] == []
    listed = client.get("/api/conversations").json()
    assert [c["id"] for c in listed] == [body["conversation_id"]]


def test_sample_path_traversal_is_rejected(client):
    response = client.post("/api/documents", data={"sample": "../.env"})
    assert response.status_code == 404
    assert response.json()["error_key"] == "sample_unavailable"


def test_invalid_pdf_upload_returns_translatable_error_key(client):
    response = client.post(
        "/api/documents",
        files={"file": ("broken.pdf", b"not a pdf", "application/pdf")},
        data={"language": "English"},
    )
    assert response.status_code == 422
    assert response.json()["error_key"] in {"invalid_pdf", "damaged_pdf", "extract_scanned"}


def test_ai_actions_require_consent(client):
    name = _first_sample()
    client.post("/api/documents", data={"sample": name})
    source = f"sample:{name}"
    for action in ("summary", "impact"):
        response = client.post(f"/api/documents/{source}/{action}", json={"consent": False})
        assert response.status_code == 400
        assert response.json()["error_key"] == "consent_required"


def test_chat_without_consent_stores_both_messages(client):
    name = _first_sample()
    opened = client.post("/api/documents", data={"sample": name}).json()
    cid = opened["conversation_id"]
    reply = client.post(
        f"/api/conversations/{cid}/messages",
        json={"question": "What is this about?", "language": "English", "consent": False},
    ).json()
    assert reply["passages"] == []
    reopened = client.post(f"/api/conversations/{cid}/open").json()
    assert [m["role"] for m in reopened["messages"]] == ["user", "assistant"]


def test_new_conversation_and_delete(client):
    name = _first_sample()
    opened = client.post("/api/documents", data={"sample": name}).json()
    new = client.post("/api/conversations", json={"source_id": opened["source_id"]}).json()
    assert len(client.get("/api/conversations").json()) == 2
    client.delete(f"/api/conversations/{new['id']}")
    assert len(client.get("/api/conversations").json()) == 1


def test_procedure_passages_use_the_participation_assistant(client):
    name = _first_sample()
    client.post("/api/documents", data={"sample": name})
    response = client.get(f"/api/documents/sample:{name}/procedure")
    assert response.status_code == 200
    assert isinstance(response.json()["passages"], list)
