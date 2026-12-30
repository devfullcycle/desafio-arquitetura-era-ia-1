"""F2: POST /tickets/reply-suggestion"""

import pytest

ROUTE = "/tickets/reply-suggestion"

CASES = [
    pytest.param(
        "TK-00032",
        "Tenho aqui a nota fiscal 207241. A transportadora informou que o pedido #660957 foi extraviado. É só uma dúvida. "
        "Prefiro contato por e-mail. Podem me ajudar, por favor?",
        "suggestion-TK-00032",
        id="delivery",
    ),
    pytest.param(
        "TK-00058",
        "Apareceu cobrança duplicada na fatura referente a o power bank. Referente ao pedido 625600. Moro em Campinas, caso ajude. "
        "Prefiro contato por e-mail. Aguardo retorno.",
        "suggestion-TK-00058",
        id="payment",
    ),
]


@pytest.mark.parametrize("ticket_id, text, expected_file", CASES)
def test_suggests_full_reply(helpdesk, expected, ticket_id, text, expected_file):
    response = helpdesk.post(ROUTE, json={"ticket_id": ticket_id, "text": text})

    assert response.status_code == 200
    assert response.json() == expected(expected_file)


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
