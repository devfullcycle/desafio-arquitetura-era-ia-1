import json
import os
from pathlib import Path

import httpx
import pytest

HELPDESK_URL = os.environ.get("HELPDESK_URL", "http://localhost:8000")
PROVIDER_URL = os.environ.get("PROVIDER_URL", "http://localhost:8090")
GOLDEN_DIR = Path(__file__).parent / "golden"


@pytest.fixture(scope="session")
def helpdesk():
    with httpx.Client(base_url=HELPDESK_URL, timeout=60) as client:
        yield client


@pytest.fixture(scope="session", autouse=True)
def provider_in_normal_mode():
    httpx.post(f"{PROVIDER_URL}/admin/reset", timeout=10).raise_for_status()


@pytest.fixture
def golden():
    def load(name: str) -> dict:
        return json.loads((GOLDEN_DIR / name).read_text(encoding="utf-8"))
    return load
