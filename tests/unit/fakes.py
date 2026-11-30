import json
from collections.abc import Callable, Iterator
from datetime import date

from helpdesk.ports import LanguageModel, ModelUnavailableError, TicketSource


class FakeLanguageModel(LanguageModel):
    def __init__(self, answer: Callable[[str, str, str], str] | str = "", chunks: list[str] | None = None,
                 fail_after: int | None = None):
        self._answer = answer
        self._chunks = chunks or []
        self._fail_after = fail_after
        self.calls: list[dict] = []

    def complete(self, capability: str, task: str, content: str, timeout_seconds: float) -> str:
        self.calls.append({"capability": capability, "task": task, "content": content, "timeout": timeout_seconds})
        if isinstance(self._answer, Exception):
            raise self._answer
        return self._answer(capability, task, content) if callable(self._answer) else self._answer

    def stream(self, capability: str, task: str, content: str, timeout_seconds: float) -> Iterator[str]:
        self.calls.append({"capability": capability, "task": task, "content": content, "timeout": timeout_seconds})
        for index, chunk in enumerate(self._chunks):
            if self._fail_after is not None and index == self._fail_after:
                raise ModelUnavailableError("midstream")
            yield chunk


class FakeTicketSource(TicketSource):
    def __init__(self, tickets: list[dict]):
        self.tickets = tickets

    def in_period(self, start: date, end: date) -> list[dict]:
        return self.tickets


def topics_answer(_capability: str, _task: str, content: str) -> str:
    ids = [line.split("]")[0].lstrip("[") for line in content.splitlines()]
    return json.dumps({"topics": [{"topic": "Atraso", "count": len(ids), "examples": ids[:3]}]})
