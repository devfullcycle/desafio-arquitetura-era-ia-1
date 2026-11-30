from collections.abc import Callable, Iterator
from datetime import date
from typing import Any, Protocol

from .schemas import Job

ProgressCallback = Callable[[int, int], None]
JobWork = Callable[[ProgressCallback], Any]


class ModelUnavailableError(Exception):
    """The gateway could not deliver a response for the requested capability."""


class LanguageModel(Protocol):
    def complete(self, capability: str, task: str, content: str, timeout_seconds: float) -> str: ...

    def stream(self, capability: str, task: str, content: str, timeout_seconds: float) -> Iterator[str]: ...


class TicketSource(Protocol):
    def in_period(self, start: date, end: date) -> list[dict]: ...


class JobRunner(Protocol):
    def submit(self, work: JobWork) -> Job: ...

    def get(self, job_id: str) -> Job | None: ...
