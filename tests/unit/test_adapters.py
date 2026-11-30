import json
import time
from datetime import date
from types import SimpleNamespace

import httpx
import openai
import pytest

from helpdesk.adapters.gateway import GatewayLanguageModel
from helpdesk.adapters.jobs import InMemoryJobRunner
from helpdesk.adapters.tickets import JsonlTicketSource
from helpdesk.ports import ModelUnavailableError


class FakeCompletions:
    def __init__(self, result):
        self._result = result
        self.kwargs: dict = {}

    def create(self, **kwargs):
        self.kwargs = kwargs
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def gateway_with(result) -> tuple[GatewayLanguageModel, FakeCompletions]:
    completions = FakeCompletions(result)
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    return GatewayLanguageModel("http://gw", "sk", 2000, client=client), completions


def message(text: str):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


def delta(text: str | None):
    return SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=text))])


def api_error(status: int) -> openai.APIStatusError:
    request = httpx.Request("POST", "http://gw/v1/chat/completions")
    return openai.InternalServerError("boom", response=httpx.Response(status, request=request), body=None)


def test_gateway_sends_logical_capability_and_task_line():
    gateway, completions = gateway_with(message("ok"))

    assert gateway.complete("helpdesk-classify", "classify", "texto", 5) == "ok"
    assert completions.kwargs["model"] == "helpdesk-classify"
    assert completions.kwargs["timeout"] == 5
    assert completions.kwargs["messages"] == [{"role": "user", "content": "TASK: classify\ntexto"}]


def test_gateway_translates_sdk_errors_into_port_error():
    gateway, _ = gateway_with(api_error(500))

    with pytest.raises(ModelUnavailableError, match="helpdesk-extract"):
        gateway.complete("helpdesk-extract", "extract", "texto", 5)


def test_gateway_translates_timeouts():
    gateway, _ = gateway_with(openai.APITimeoutError(request=httpx.Request("POST", "http://gw")))

    with pytest.raises(ModelUnavailableError):
        gateway.complete("helpdesk-classify", "classify", "texto", 5)


def test_gateway_stream_skips_empty_deltas_and_translates_midstream_errors():
    def chunks():
        yield delta("Olá")
        yield SimpleNamespace(choices=[])
        yield delta(None)
        yield delta(" mundo")
        raise api_error(500)

    gateway, completions = gateway_with(chunks())
    received = []

    with pytest.raises(ModelUnavailableError):
        for chunk in gateway.stream("helpdesk-suggest", "suggest", "texto", 5):
            received.append(chunk)

    assert received == ["Olá", " mundo"]
    assert completions.kwargs["stream"] is True


def test_ticket_source_filters_by_local_date(tmp_path):
    path = tmp_path / "tickets.jsonl"
    path.write_text("\n".join(json.dumps(t) for t in [
        {"id": "A", "created_at": "2026-07-31T23:59:00-03:00", "text": "x"},
        {"id": "B", "created_at": "2026-08-01T00:10:00-03:00", "text": "y"},
    ]), encoding="utf-8")

    assert [t["id"] for t in JsonlTicketSource(path).in_period(date(2026, 8, 1), date(2026, 8, 31))] == ["B"]


def wait_until_finished(runner: InMemoryJobRunner, job_id: str):
    deadline = time.monotonic() + 5
    while (job := runner.get(job_id)).state in ("pending", "running"):
        assert time.monotonic() < deadline
        time.sleep(0.01)
    return job


def test_job_runner_reports_progress_and_result():
    runner = InMemoryJobRunner(max_workers=1)

    def work(progress):
        progress(1, 2)
        return "result"

    job = wait_until_finished(runner, runner.submit(work).id)

    assert (job.state, job.progress, job.result) == ("done", "1/2", "result")


@pytest.mark.parametrize(("error", "reason"), [
    (ModelUnavailableError("helpdesk-topics: InternalServerError"), "Nenhum modelo disponível"),
    (KeyError("topics"), "Erro interno"),
])
def test_job_runner_turns_errors_into_failed_state_with_reason(error, reason):
    runner = InMemoryJobRunner(max_workers=1)

    def work(_progress):
        raise error

    job = wait_until_finished(runner, runner.submit(work).id)

    assert job.state == "failed"
    assert job.reason.startswith(reason)


def test_job_runner_unknown_job_is_none():
    assert InMemoryJobRunner(max_workers=1).get("nope") is None
