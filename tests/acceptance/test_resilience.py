"""Requirement 5 and fallback table: behavior under provider failures, always through the edge.

Max attempts per destination (README): 3 on the primary, 3 on the technical fallback, 3 on the weak model.
"""
import time

import pytest

from tests.support.clients import read_sse, wait_report

MAX_ATTEMPTS_PER_DESTINATION = 3
PRIMARY = {
    "classify": ("openai", "gpt-fake-large", "anthropic", "claude-fake-large"),
    "extract": ("openai", "gpt-fake-large", "anthropic", "claude-fake-large"),
    "suggest": ("anthropic", "claude-fake-large", "openai", "gpt-fake-large"),
    "topics": ("anthropic", "claude-fake-large", "openai", "gpt-fake-large"),
}


def call_feature(helpdesk, task: str, ticket: dict):
    if task == "classify":
        return helpdesk.post("/tickets/classification", json=ticket)
    if task == "extract":
        return helpdesk.post("/tickets/extraction", json=ticket)
    if task == "suggest":
        return read_sse(helpdesk, "/tickets/reply-suggestion", ticket)
    accepted = helpdesk.post("/reports/topics", json={"start": "2026-08-01", "end": "2026-08-01"})
    assert accepted.status_code == 202
    final_status = wait_report(helpdesk, accepted.headers["location"], timeout_seconds=90)
    return final_status


def assert_success(task: str, outcome):
    if task == "suggest":
        assert outcome.status == 200 and outcome.final_event[0] == "end"
    elif task == "topics":
        assert outcome.status_code == 303
    else:
        assert outcome.status_code == 200


@pytest.mark.parametrize("task", ["classify", "extract", "suggest", "topics"])
def test_primary_down_falls_back_to_equivalent_model_on_other_provider(helpdesk, provider, ticket, task):
    primary_provider, primary_model, fallback_provider, fallback_model = PRIMARY[task]
    provider.fail(primary_provider, "error_500", model=primary_model)

    assert_success(task, call_feature(helpdesk, task, ticket))

    calls = provider.calls(task=task)
    primary_attempts = [c for c in calls if c["model"] == primary_model]
    assert 1 <= len(primary_attempts) <= MAX_ATTEMPTS_PER_DESTINATION
    assert all(c["status"] == 500 for c in primary_attempts)
    assert calls[len(primary_attempts)]["model"] == fallback_model
    assert calls[len(primary_attempts)]["provider"] == fallback_provider
    assert calls[len(primary_attempts)]["status"] == 200


@pytest.fixture
def no_large_model(provider):
    provider.fail("openai", "error_500", model="gpt-fake-large")
    provider.fail("anthropic", "error_500", model="claude-fake-large")
    return provider


def test_without_large_models_f1_answers_with_mini(helpdesk, no_large_model, ticket):
    response = helpdesk.post("/tickets/classification", json=ticket)

    assert response.status_code == 200
    assert response.json() == {"ticket_id": "TK-00042", "category": "delivery", "priority": "high"}
    assert no_large_model.calls(task="classify")[-1]["model"] == "gpt-fake-mini"


def test_without_large_models_f2_streams_shorter_mini_suggestion(helpdesk, no_large_model, ticket):
    result = read_sse(helpdesk, "/tickets/reply-suggestion", ticket)

    assert result.status == 200
    assert result.final_event == ("end", {"ticket_id": "TK-00042"})
    assert 0 < len(result.text) < 2000
    assert no_large_model.calls(task="suggest")[-1]["model"] == "claude-fake-mini"


def test_without_large_models_f3_report_completes_with_mini(helpdesk, no_large_model):
    accepted = helpdesk.post("/reports/topics", json={"start": "2026-08-01", "end": "2026-08-01"})
    final_status = wait_report(helpdesk, accepted.headers["location"], timeout_seconds=90)

    assert final_status.status_code == 303
    assert helpdesk.get(final_status.headers["location"]).json()["total_tickets"] == 137
    assert no_large_model.calls(task="topics")[-1]["model"] == "claude-fake-mini"


def test_without_large_models_f4_fails_explicitly_and_never_calls_mini(helpdesk, no_large_model, ticket):
    response = helpdesk.post("/tickets/extraction", json=ticket)

    assert response.status_code == 503
    assert response.json()["detail"]
    models = {c["model"] for c in no_large_model.calls(task="extract")}
    assert models == {"gpt-fake-large", "claude-fake-large"}


def test_both_providers_down_report_fails_visibly_within_60s(helpdesk, provider):
    provider.fail("openai", "error_500")
    provider.fail("anthropic", "error_500")
    started = time.monotonic()

    accepted = helpdesk.post("/reports/topics", json={"start": "2026-08-01", "end": "2026-08-31"})
    final_status = wait_report(helpdesk, accepted.headers["location"], timeout_seconds=60)

    assert time.monotonic() - started <= 60
    assert final_status.status_code == 200
    assert final_status.json()["state"] == "failed"
    assert final_status.json()["reason"]


def test_both_providers_down_f2_fails_explicitly_before_streaming(helpdesk, provider, ticket):
    provider.fail("openai", "error_500")
    provider.fail("anthropic", "error_500")

    result = read_sse(helpdesk, "/tickets/reply-suggestion", ticket)

    assert result.status == 503


@pytest.mark.parametrize("failing", [["openai"], ["openai", "anthropic"]])
def test_f1_answers_within_15s_when_providers_hang(helpdesk, provider, ticket, failing):
    for name in failing:
        provider.fail(name, "timeout")
    started = time.monotonic()

    response = helpdesk.post("/tickets/classification", json=ticket)

    assert time.monotonic() - started <= 15
    assert response.status_code in (200, 503)
    if failing == ["openai"]:
        assert response.status_code == 200


def test_f2_midstream_failure_arrives_as_error_event(helpdesk, provider, ticket):
    provider.fail("anthropic", "midstream_error", model="claude-fake-large")

    result = read_sse(helpdesk, "/tickets/reply-suggestion", ticket)

    assert result.status == 200
    assert result.chunks
    assert result.final_event == ("error", {"ticket_id": "TK-00042", "message": "A geração foi interrompida"})
