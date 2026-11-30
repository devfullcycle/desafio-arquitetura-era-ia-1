"""Requirement 5 (governance): refusals happen in the gateway, before reaching the provider."""
import os

import httpx
import pytest

from tests.support.clients import GATEWAY_URL

MASTER_KEY = os.environ.get("LITELLM_MASTER_KEY", "sk-gateway-master-0001")
BUDGET_KEY = "sk-demo-budget-0001"
RPM_KEY = "sk-demo-rpm-0001"
REQUEST = {"model": "helpdesk-classify", "messages": [{"role": "user", "content": "TASK: classify\nPedido atrasado"}]}


@pytest.fixture
def gateway():
    with httpx.Client(base_url=GATEWAY_URL, timeout=30) as client:
        yield client


def complete(gateway, key: str) -> httpx.Response:
    return gateway.post("/v1/chat/completions", json=REQUEST, headers={"Authorization": f"Bearer {key}"})


def test_budget_exceeded_is_refused_without_reaching_provider(gateway, provider):
    gateway.post("/key/update", json={"key": BUDGET_KEY, "spend": 0},
                 headers={"Authorization": f"Bearer {MASTER_KEY}"}).raise_for_status()

    assert complete(gateway, BUDGET_KEY).status_code == 200
    calls_after_spending = len(provider.calls())
    refused = [complete(gateway, BUDGET_KEY) for _ in range(3)]

    assert [r.status_code for r in refused] == [429, 429, 429]
    assert all(r.json()["error"]["type"] == "budget_exceeded" for r in refused)
    assert len(provider.calls()) == calls_after_spending


def test_rate_limit_is_refused_without_reaching_provider(gateway, provider):
    responses = [complete(gateway, RPM_KEY) for _ in range(5)]
    accepted = [r for r in responses if r.status_code == 200]
    refused = [r for r in responses if r.status_code == 429]

    assert len(accepted) <= 2
    assert len(refused) >= 3
    assert len(provider.calls()) == len(accepted)
