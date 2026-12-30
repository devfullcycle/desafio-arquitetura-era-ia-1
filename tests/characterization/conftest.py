"""Testes de caracterização: fixam o que o helpdesk faz hoje, visto de fora.

A suíte só conhece a API HTTP, acessada pela borda. Ela não verifica modelo, provider nem
retries, porque esses detalhes podem mudar sem que o comportamento externo mude.
"""

import json
import os
from pathlib import Path

import httpx
import pytest

HELPDESK_URL = os.environ.get("HELPDESK_URL", "http://localhost:8000")
FAKE_URL = os.environ.get("FAKE_URL", "http://localhost:8090")
EXPECTED = Path(__file__).parent / "expected"


@pytest.fixture(scope="session", autouse=True)
def provider_in_normal_mode():
    httpx.post(f"{FAKE_URL}/admin/reset", timeout=10).raise_for_status()


@pytest.fixture(scope="session")
def helpdesk():
    # Acima dos 30 s da borda: se ela desistir, o teste mostra o 504, e não um timeout do cliente.
    with httpx.Client(base_url=HELPDESK_URL, timeout=40) as client:
        yield client


@pytest.fixture(scope="session")
def expected():
    def load(name: str) -> dict:
        return json.loads((EXPECTED / f"{name}.json").read_text(encoding="utf-8"))

    return load
