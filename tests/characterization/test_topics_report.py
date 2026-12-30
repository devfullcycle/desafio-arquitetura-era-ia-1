"""F3: POST /reports/topics

O mês inteiro fica de fora: na v1 ele não termina antes do limite de 30 s da borda.
"""

import pytest

ROUTE = "/reports/topics"


@pytest.mark.parametrize("day", [
    pytest.param("2026-08-01", id="single-batch"),  # 137 tickets, um lote de até 150
    pytest.param("2026-08-03", id="two-batches"),  # 169 tickets: fixa a soma entre lotes
])
def test_reports_topics_of_period(helpdesk, expected, day):
    response = helpdesk.post(ROUTE, json={"start": day, "end": day})

    assert response.status_code == 200
    assert response.json() == expected(f"topics-{day}")


def test_period_without_tickets(helpdesk):
    response = helpdesk.post(ROUTE, json={"start": "2026-09-01", "end": "2026-09-01"})

    assert response.status_code == 200
    assert response.json() == {
        "start": "2026-09-01", "end": "2026-09-01", "total_tickets": 0, "topics": [],
    }


def test_start_after_end(helpdesk):
    response = helpdesk.post(ROUTE, json={"start": "2026-08-02", "end": "2026-08-01"})

    assert response.status_code == 422
    assert response.json() == {"detail": "A data inicial é posterior à data final"}


def test_invalid_date(helpdesk):
    response = helpdesk.post(ROUTE, json={"start": "2026-08-32", "end": "2026-08-31"})

    assert response.status_code == 422
    assert response.json() == {"detail": [{
        "type": "date_from_datetime_parsing",
        "loc": ["body", "start"],
        "msg": "Input should be a valid date or datetime, day value is outside expected range",
        "input": "2026-08-32",
        "ctx": {"error": "day value is outside expected range"},
    }]}
