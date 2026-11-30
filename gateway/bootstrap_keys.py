"""Creates (or reconciles) the gateway virtual keys declared in keys.yaml.

Runs inside the gateway container right after LiteLLM starts, so no manual step is needed.
Idempotent: an existing key is updated to match the declared limits.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

GATEWAY_URL = os.environ.get("GATEWAY_INTERNAL_URL", "http://127.0.0.1:4000")
MASTER_KEY = os.environ["LITELLM_MASTER_KEY"]
KEYS_FILE = Path(os.environ.get("GATEWAY_KEYS_FILE", "/gateway/keys.yaml"))
READY_MARKER = Path("/tmp/keys-ready")
STARTUP_TIMEOUT_SECONDS = 180
LIMIT_FIELDS = ("models", "max_budget", "budget_duration", "rpm_limit", "tpm_limit")


def log(event: str, **fields) -> None:
    print(json.dumps({"component": "bootstrap_keys", "event": event, **fields}), flush=True)


def request(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(f"{GATEWAY_URL}{path}", data=data, method=method, headers={
        "Authorization": f"Bearer {MASTER_KEY}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, {"error": error.read().decode(errors="replace")[:300]}


def wait_until_ready() -> None:
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        try:
            status, _ = request("GET", "/health/readiness")
            if status == 200:
                return
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(2)
    raise TimeoutError("gateway did not become ready")


def key_value(spec: dict) -> str:
    if "value_env" in spec:
        return os.environ[spec["value_env"]]
    return spec["value"]


def reconcile(spec: dict) -> None:
    value = key_value(spec)
    limits = {field: spec[field] for field in LIMIT_FIELDS if field in spec}
    status, _ = request("GET", f"/key/info?key={value}")
    if status == 200:
        status, body = request("POST", "/key/update", {"key": value, **limits})
        action = "updated"
    else:
        status, body = request("POST", "/key/generate", {"key": value, "key_alias": spec["alias"], **limits})
        action = "created"
    if status != 200:
        raise RuntimeError(f"failed to reconcile key {spec['alias']}: {status} {body}")
    log("key_reconciled", alias=spec["alias"], action=action, **{k: v for k, v in limits.items() if k != "models"})


def main() -> int:
    READY_MARKER.unlink(missing_ok=True)
    wait_until_ready()
    for spec in yaml.safe_load(KEYS_FILE.read_text(encoding="utf-8"))["keys"]:
        reconcile(spec)
    READY_MARKER.touch()
    log("keys_ready")
    return 0


if __name__ == "__main__":
    sys.exit(main())
