"""F4: POST /tickets/extraction"""

import pytest

ROUTE = "/tickets/extraction"

# O primeiro caso é o mais sensível: o número da nota fiscal vem antes do número do pedido,
# e um modelo mais fraco devolve a nota fiscal como se fosse o pedido.
CASES = [
    pytest.param(
        "TK-00002",
        "Tenho aqui a nota fiscal 530720. O produto veio quebrado na caixa, pedido #605065. "
        "Sou cliente da loja há bastante tempo. Fico no aguardo de uma solução.",
        "#605065", None,
        id="invoice-and-order",
    ),
    pytest.param(
        "TK-00030",
        "Recebi a cortina blackout e o aparelho não liga, pedido 687783. Gostaria de saber como funciona o processo. "
        "Moro em Campinas, caso ajude. Obrigado desde já.",
        "#687783", "cortina blackout",
        id="order-and-product",
    ),
    pytest.param(
        "TK-00007",
        "Não consigo acompanhar o rastreio da entrega de o notebook 14 polegadas. Fico no aguardo de uma solução. "
        "Podem me ajudar, por favor? Já tentei resolver pelo chat, sem sucesso.",
        None, "notebook 14 polegadas",
        id="product-only",
    ),
    pytest.param(
        "TK-00001",
        "O código de rastreio do pedido não mostra nenhuma atualização. Aguardo retorno. Obrigado desde já. "
        "Sou cliente da loja há bastante tempo. Moro em Campinas, caso ajude.",
        None, None,
        id="nothing-to-extract",
    ),
]


@pytest.mark.parametrize("ticket_id, text, order_number, product", CASES)
def test_extracts_order_data(helpdesk, ticket_id, text, order_number, product):
    response = helpdesk.post(ROUTE, json={"ticket_id": ticket_id, "text": text})

    assert response.status_code == 200
    assert response.json() == {
        "ticket_id": ticket_id, "order_number": order_number, "product": product,
    }


def test_missing_text(helpdesk):
    response = helpdesk.post(ROUTE, json={"ticket_id": "TK-00001"})

    assert response.status_code == 422
    assert response.json() == {"detail": [{
        "type": "missing",
        "loc": ["body", "text"],
        "msg": "Field required",
        "input": {"ticket_id": "TK-00001"},
    }]}


def test_empty_ticket_id(helpdesk):
    response = helpdesk.post(ROUTE, json={"ticket_id": "", "text": "Meu pedido não chegou"})

    assert response.status_code == 422
    assert response.json() == {"detail": [{
        "type": "string_too_short",
        "loc": ["body", "ticket_id"],
        "msg": "String should have at least 1 character",
        "input": "",
        "ctx": {"min_length": 1},
    }]}
