from datetime import date
from typing import Protocol


class ModelUnavailableError(Exception):
    """The gateway could not deliver a response for the requested capability."""


class LanguageModel(Protocol):
    def complete(self, capability: str, task: str, content: str) -> str: ...


class TicketSource(Protocol):
    def in_period(self, start: date, end: date) -> list[dict]: ...
