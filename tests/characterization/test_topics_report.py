from tests.support.clients import wait_report

ROUTE = "/reports/topics"


def request_report(helpdesk, start: str, end: str) -> dict:
    accepted = helpdesk.post(ROUTE, json={"start": start, "end": end})
    assert accepted.status_code == 202
    final_status = wait_report(helpdesk, accepted.headers["location"], timeout_seconds=120)
    assert final_status.status_code == 303
    result = helpdesk.get(final_status.headers["location"])
    assert result.status_code == 200
    return result.json()


def test_reports_topics_merging_batches(helpdesk, golden):
    assert request_report(helpdesk, "2026-08-01", "2026-08-02") == golden("topics_2026-08-01_2026-08-02.json")


def test_reports_empty_period_without_topics(helpdesk):
    assert request_report(helpdesk, "2026-09-01", "2026-09-30") == {
        "start": "2026-09-01", "end": "2026-09-30", "total_tickets": 0, "topics": []}


def test_rejects_start_after_end(helpdesk):
    response = helpdesk.post(ROUTE, json={"start": "2026-08-02", "end": "2026-08-01"})

    assert response.status_code == 422
    assert response.json() == {"detail": "A data inicial é posterior à data final"}


def test_rejects_invalid_date(helpdesk):
    response = helpdesk.post(ROUTE, json={"start": "not-a-date", "end": "2026-08-01"})

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", "start"]]
