ROUTE = "/reports/topics"


def test_reports_topics_merging_batches(helpdesk, golden):
    expected = golden("topics_2026-08-01_2026-08-02.json")

    response = helpdesk.post(ROUTE, json={"start": "2026-08-01", "end": "2026-08-02"})

    assert response.status_code == 200
    assert response.json() == expected


def test_reports_empty_period_without_topics(helpdesk):
    response = helpdesk.post(ROUTE, json={"start": "2026-09-01", "end": "2026-09-30"})

    assert response.status_code == 200
    assert response.json() == {"start": "2026-09-01", "end": "2026-09-30", "total_tickets": 0, "topics": []}


def test_rejects_start_after_end(helpdesk):
    response = helpdesk.post(ROUTE, json={"start": "2026-08-02", "end": "2026-08-01"})

    assert response.status_code == 422
    assert response.json() == {"detail": "A data inicial é posterior à data final"}


def test_rejects_invalid_date(helpdesk):
    response = helpdesk.post(ROUTE, json={"start": "not-a-date", "end": "2026-08-01"})

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", "start"]]
