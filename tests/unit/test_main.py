import time

import pytest
from fastapi.testclient import TestClient

from helpdesk import main
from helpdesk.ports import ModelUnavailableError
from tests.unit.fakes import FakeLanguageModel, FakeTicketSource, topics_answer

TICKET = {"ticket_id": "TK-1", "text": "Pedido atrasado"}


@pytest.fixture
def client(monkeypatch):
    def install(model: FakeLanguageModel, tickets: list[dict] | None = None):
        monkeypatch.setattr(main, "language_model", model)
        monkeypatch.setattr(main, "ticket_source", FakeTicketSource(tickets or []))
        return TestClient(main.app)
    return install


def test_health(client):
    assert client(FakeLanguageModel()).get("/health").json() == {"status": "ok"}


def test_unavailable_model_becomes_explicit_503(client):
    response = client(FakeLanguageModel(ModelUnavailableError("down"))).post("/tickets/classification", json=TICKET)

    assert response.status_code == 503
    assert response.json()["detail"]


def test_suggestion_is_server_sent_events_without_proxy_buffering(client):
    response = client(FakeLanguageModel(chunks=["Olá", " cliente"])).post("/tickets/reply-suggestion", json=TICKET)

    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-accel-buffering"] == "no"
    assert response.text == ('data: {"chunk": "Olá"}\n\n'
                             'data: {"chunk": " cliente"}\n\n'
                             'event: end\ndata: {"ticket_id": "TK-1"}\n\n')


def test_suggestion_failure_midstream_is_an_error_event(client):
    response = client(FakeLanguageModel(chunks=["Olá", "x"], fail_after=1)).post("/tickets/reply-suggestion",
                                                                                   json=TICKET)

    assert response.status_code == 200
    assert response.text.endswith('event: error\ndata: {"ticket_id": "TK-1", "message": "A geração foi interrompida"}\n\n')


def test_suggestion_failure_before_first_chunk_is_503(client):
    response = client(FakeLanguageModel(chunks=["Olá"], fail_after=0)).post("/tickets/reply-suggestion", json=TICKET)

    assert response.status_code == 503


def test_report_async_request_reply_contract(client):
    http = client(FakeLanguageModel(topics_answer), tickets=[{"id": "TK-00001", "text": "atraso"}])

    accepted = http.post("/reports/topics", json={"start": "2026-08-01", "end": "2026-08-31"})
    assert accepted.status_code == 202
    assert accepted.headers["retry-after"] == "5"
    status_url = accepted.headers["location"]

    deadline = time.monotonic() + 5
    while (status := http.get(status_url, follow_redirects=False)).status_code == 200:
        assert status.json()["state"] in ("pending", "running")
        assert time.monotonic() < deadline
        time.sleep(0.01)

    assert status.status_code == 303
    result = http.get(status.headers["location"]).json()
    assert result["total_tickets"] == 1


def test_report_failure_is_visible_with_reason(client):
    http = client(FakeLanguageModel(ModelUnavailableError("down")), tickets=[{"id": "TK-00001", "text": "x"}])
    status_url = http.post("/reports/topics", json={"start": "2026-08-01", "end": "2026-08-31"}).headers["location"]

    deadline = time.monotonic() + 5
    while (status := http.get(status_url).json())["state"] in ("pending", "running"):
        assert time.monotonic() < deadline
        time.sleep(0.01)

    assert status["state"] == "failed"
    assert "Nenhum modelo disponível" in status["reason"]


def test_report_rejects_inverted_period_synchronously(client):
    response = client(FakeLanguageModel()).post("/reports/topics", json={"start": "2026-08-02", "end": "2026-08-01"})
    assert response.status_code == 422


def test_settings_read_environment(monkeypatch):
    monkeypatch.setenv("REPORT_WORKERS", "3")
    assert main.Settings.from_env().report_workers == 3
