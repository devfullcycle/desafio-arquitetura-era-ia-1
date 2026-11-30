"""Requirement 6: delivery mode of each feature, measured through the edge with the provider in normal mode."""
import time

from tests.support.clients import read_sse, wait_report


def test_f1_classification_is_synchronous_within_3s(helpdesk, provider, ticket):
    started = time.monotonic()
    response = helpdesk.post("/tickets/classification", json=ticket)
    elapsed = time.monotonic() - started

    assert response.status_code == 200
    assert response.json() == {"ticket_id": "TK-00042", "category": "delivery", "priority": "high"}
    assert elapsed <= 3


def test_f4_extraction_is_synchronous(helpdesk, provider, ticket):
    response = helpdesk.post("/tickets/extraction", json=ticket)

    assert response.status_code == 200
    assert response.json() == {"ticket_id": "TK-00042", "order_number": "#481516", "product": None}


def test_f2_streams_first_chunk_within_1_5s_and_keeps_going(helpdesk, provider, ticket):
    result = read_sse(helpdesk, "/tickets/reply-suggestion", ticket)

    assert result.status == 200
    assert result.content_type.startswith("text/event-stream")
    assert result.first_chunk_at <= 1.5
    assert result.first_chunk_at < result.total_seconds / 2
    assert len(result.chunks) > 100
    assert result.final_event == ("end", {"ticket_id": "TK-00042"})


def test_f3_accepts_whole_month_within_1s_and_delivers_5000_tickets(helpdesk, provider):
    started = time.monotonic()
    accepted = helpdesk.post("/reports/topics", json={"start": "2026-08-01", "end": "2026-08-31"})
    elapsed = time.monotonic() - started

    assert accepted.status_code == 202
    assert elapsed <= 1
    assert accepted.headers["location"].startswith("/reports/topics/status/")
    assert int(accepted.headers["retry-after"]) > 0

    final_status = wait_report(helpdesk, accepted.headers["location"], timeout_seconds=240)
    assert final_status.status_code == 303
    report = helpdesk.get(final_status.headers["location"]).json()

    assert report["total_tickets"] == 5000
    assert sum(topic["count"] for topic in report["topics"]) == 5000
    topics_calls = provider.calls(task="topics")
    assert len([c for c in topics_calls if c["status"] == 200]) == 34


def test_f3_status_reports_progress_while_running(helpdesk, provider):
    accepted = helpdesk.post("/reports/topics", json={"start": "2026-08-01", "end": "2026-08-10"})
    time.sleep(1)

    status = helpdesk.get(accepted.headers["location"], follow_redirects=False)

    assert status.status_code == 200
    assert status.json()["state"] in ("pending", "running")
    assert status.json()["progress"].endswith("/1572") or status.json()["state"] == "pending"
    wait_report(helpdesk, accepted.headers["location"], timeout_seconds=120)


def test_unknown_report_is_404(helpdesk):
    assert helpdesk.get("/reports/topics/status/does-not-exist").status_code == 404
    assert helpdesk.get("/reports/topics/does-not-exist").status_code == 404
