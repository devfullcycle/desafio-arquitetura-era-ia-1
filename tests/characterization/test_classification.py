import pytest

ROUTE = "/tickets/classification"


@pytest.mark.parametrize(
    ("ticket_id", "text", "category", "priority"),
    [
        ("TK-00042", "Meu pedido #481516 não chegou e já passou do prazo, urgente", "delivery", "high"),
        ("TK-00002", "Tenho aqui a nota fiscal 530720. O produto veio quebrado na caixa, pedido #605065. "
                     "Sou cliente da loja há bastante tempo. Fico no aguardo de uma solução.",
         "product_defect", "medium"),
        ("TK-00100", "Fui cobrado duas vezes no cartão pela mesma compra", "payment", "high"),
        ("TK-00101", "Quero trocar a air fryer do pedido 123456 porque me arrependi", "exchange_return", "medium"),
        ("TK-00102", "Vocês abrem no feriado?", "other", "medium"),
    ],
)
def test_classifies_ticket(helpdesk, ticket_id, text, category, priority):
    response = helpdesk.post(ROUTE, json={"ticket_id": ticket_id, "text": text})

    assert response.status_code == 200
    assert response.json() == {"ticket_id": ticket_id, "category": category, "priority": priority}


@pytest.mark.parametrize(
    ("payload", "missing_field"),
    [({"ticket_id": "TK-1", "text": ""}, "text"), ({"ticket_id": "TK-1"}, "text"), ({"text": "oi"}, "ticket_id")],
)
def test_rejects_invalid_input(helpdesk, payload, missing_field):
    response = helpdesk.post(ROUTE, json=payload)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", missing_field]]
