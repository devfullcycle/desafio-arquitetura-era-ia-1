import pytest

from tests.support.clients import read_sse

ROUTE = "/tickets/reply-suggestion"


def test_streams_the_same_suggestion_text_as_v1(helpdesk, golden):
    expected = golden("suggestion_TK-00042.json")

    result = read_sse(helpdesk, ROUTE, {
        "ticket_id": "TK-00042",
        "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente",
    })

    assert result.status == 200
    assert result.content_type.startswith("text/event-stream")
    assert result.text == expected["suggestion"]
    assert result.final_event == ("end", {"ticket_id": "TK-00042"})


@pytest.mark.parametrize(
    ("payload", "missing_field"),
    [({"ticket_id": "TK-1", "text": ""}, "text"), ({"text": "oi"}, "ticket_id")],
)
def test_rejects_invalid_input(helpdesk, payload, missing_field):
    response = helpdesk.post(ROUTE, json=payload)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", missing_field]]
