"""HTTP helpers shared by the suites that exercise the helpdesk through the edge."""
import json
import os
import time
from dataclasses import dataclass, field

import httpx

HELPDESK_URL = os.environ.get("HELPDESK_URL", "http://localhost:8000")
PROVIDER_URL = os.environ.get("PROVIDER_URL", "http://localhost:8090")
GATEWAY_URL = os.environ.get("GATEWAY_URL", "http://localhost:4000")


@dataclass
class StreamResult:
    status: int
    content_type: str
    first_chunk_at: float | None = None
    total_seconds: float = 0.0
    chunks: list[str] = field(default_factory=list)
    events: list[tuple[str, dict]] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "".join(self.chunks)

    @property
    def final_event(self) -> tuple[str, dict] | None:
        return self.events[-1] if self.events else None


def read_sse(client: httpx.Client, path: str, payload: dict) -> StreamResult:
    started = time.monotonic()
    with client.stream("POST", path, json=payload) as response:
        result = StreamResult(status=response.status_code, content_type=response.headers.get("content-type", ""))
        if response.status_code != 200:
            response.read()
            result.events.append(("http_error", response.json()))
            return result
        event = "message"
        for line in response.iter_lines():
            if line.startswith("event:"):
                event = line.removeprefix("event:").strip()
            elif line.startswith("data:"):
                data = json.loads(line.removeprefix("data:"))
                if event == "message":
                    result.first_chunk_at = result.first_chunk_at or time.monotonic() - started
                    result.chunks.append(data["chunk"])
                else:
                    result.events.append((event, data))
                event = "message"
    result.total_seconds = time.monotonic() - started
    return result


def wait_report(client: httpx.Client, status_url: str, timeout_seconds: float) -> httpx.Response:
    """Polls the status URL until it leaves pending/running; returns the last status response."""
    deadline = time.monotonic() + timeout_seconds
    while True:
        response = client.get(status_url, follow_redirects=False)
        if response.status_code != 200 or response.json()["state"] not in ("pending", "running"):
            return response
        if time.monotonic() > deadline:
            raise TimeoutError(f"report still {response.json()} after {timeout_seconds}s")
        time.sleep(1)


class Provider:
    def __init__(self):
        self._client = httpx.Client(base_url=PROVIDER_URL, timeout=10)

    def reset(self) -> None:
        self._client.post("/admin/reset").raise_for_status()

    def fail(self, provider: str, mode: str, model: str | None = None) -> None:
        body = {"provider": provider, "mode": mode} | ({"model": model} if model else {})
        self._client.post("/admin/failures", json=body).raise_for_status()

    def calls(self, task: str | None = None) -> list[dict]:
        calls = list(reversed(self._client.get("/admin/calls", params={"last": 5000}).json()))
        return [c for c in calls if task is None or c["task"] == task]
