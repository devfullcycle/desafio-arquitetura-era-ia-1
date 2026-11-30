import httpx
import pytest

from tests.support.clients import HELPDESK_URL, Provider

TICKET = {"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}


@pytest.fixture
def helpdesk():
    with httpx.Client(base_url=HELPDESK_URL, timeout=60) as client:
        yield client


@pytest.fixture
def provider():
    provider = Provider()
    provider.reset()
    yield provider
    provider.reset()


@pytest.fixture
def ticket() -> dict:
    return dict(TICKET)
