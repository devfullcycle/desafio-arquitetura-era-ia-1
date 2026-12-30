"""F1: POST /tickets/classification"""

import pytest

ROUTE = "/tickets/classification"

# Cobre as cinco categorias e as três prioridades.
CASES = [
    pytest.param(
        "TK-00037",
        "Não consigo acompanhar o rastreio da entrega de o produto. Referente ao pedido nº 835395. "
        "É urgente. Podem me ajudar, por favor? Fico no aguardo de uma solução.",
        "delivery", "high",
        id="delivery-high",
    ),
    pytest.param(
        "TK-00058",
        "Apareceu cobrança duplicada na fatura referente a o power bank. Referente ao pedido 625600. Moro em Campinas, caso ajude. "
        "Prefiro contato por e-mail. Aguardo retorno.",
        "payment", "high",
        id="payment-high",
    ),
    pytest.param(
        "TK-00015",
        "Tenho aqui a nota fiscal 197527. Preciso fazer a troca do pedido 972600 porque o tamanho não serviu. "
        "Podem me ajudar, por favor? Aguardo retorno. Fico no aguardo de uma solução.",
        "exchange_return", "medium",
        id="exchange_return-medium",
    ),
    pytest.param(
        "TK-00030",
        "Recebi a cortina blackout e o aparelho não liga, pedido 687783. Gostaria de saber como funciona o processo. "
        "Moro em Campinas, caso ajude. Obrigado desde já.",
        "product_defect", "low",
        id="product_defect-low",
    ),
    pytest.param(
        "TK-00003",
        "Vocês têm loja física na minha cidade? Referente ao pedido #117367. Moro em Campinas, caso ajude. Prefiro contato por e-mail. "
        "Obrigado desde já. Fico no aguardo de uma solução.",
        "other", "medium",
        id="other-medium",
    ),
]


@pytest.mark.parametrize("ticket_id, text, category, priority", CASES)
def test_classifies_ticket(helpdesk, ticket_id, text, category, priority):
    response = helpdesk.post(ROUTE, json={"ticket_id": ticket_id, "text": text})

    assert response.status_code == 200
    assert response.json() == {"ticket_id": ticket_id, "category": category, "priority": priority}


def test_missing_text(helpdesk):
    response = helpdesk.post(ROUTE, json={"ticket_id": "TK-00001"})

    assert response.status_code == 422
    assert response.json() == {"detail": [{
        "type": "missing",
        "loc": ["body", "text"],
        "msg": "Field required",
        "input": {"ticket_id": "TK-00001"},
    }]}


def test_empty_text(helpdesk):
    response = helpdesk.post(ROUTE, json={"ticket_id": "TK-00001", "text": ""})

    assert response.status_code == 422
    assert response.json() == {"detail": [{
        "type": "string_too_short",
        "loc": ["body", "text"],
        "msg": "String should have at least 1 character",
        "input": "",
        "ctx": {"min_length": 1},
    }]}
