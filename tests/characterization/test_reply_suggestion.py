import pytest

ROUTE = "/tickets/reply-suggestion"


def test_suggests_reply_in_response_body(helpdesk, golden):
    expected = golden("suggestion_TK-00042.json")

    response = helpdesk.post(ROUTE, json={
        "ticket_id": "TK-00042",
        "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente",
    })

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == expected


@pytest.mark.parametrize(
    ("payload", "missing_field"),
    [({"ticket_id": "TK-1", "text": ""}, "text"), ({"text": "oi"}, "ticket_id")],
)
def test_rejects_invalid_input(helpdesk, payload, missing_field):
    response = helpdesk.post(ROUTE, json=payload)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", missing_field]]
