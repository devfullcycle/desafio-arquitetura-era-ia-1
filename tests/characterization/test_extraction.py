import pytest

ROUTE = "/tickets/extraction"


@pytest.mark.parametrize(
    ("ticket_id", "text", "order_number", "product"),
    [
        ("TK-00042", "Meu pedido #481516 não chegou e já passou do prazo, urgente", "#481516", None),
        ("TK-00002", "Tenho aqui a nota fiscal 530720. O produto veio quebrado na caixa, pedido #605065. "
                     "Sou cliente da loja há bastante tempo. Fico no aguardo de uma solução.", "#605065", None),
        ("TK-00101", "Quero trocar a air fryer do pedido 123456 porque me arrependi", "#123456", "air fryer"),
        ("TK-00100", "Fui cobrado duas vezes no cartão pela mesma compra", None, None),
    ],
)
def test_extracts_order_data(helpdesk, ticket_id, text, order_number, product):
    response = helpdesk.post(ROUTE, json={"ticket_id": ticket_id, "text": text})

    assert response.status_code == 200
    assert response.json() == {"ticket_id": ticket_id, "order_number": order_number, "product": product}


@pytest.mark.parametrize(
    ("payload", "missing_field"),
    [({"ticket_id": "TK-1", "text": ""}, "text"), ({"text": "oi"}, "ticket_id")],
)
def test_rejects_invalid_input(helpdesk, payload, missing_field):
    response = helpdesk.post(ROUTE, json=payload)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", missing_field]]
