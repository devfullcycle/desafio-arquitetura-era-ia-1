import json
from datetime import date, datetime
from pathlib import Path

from ..ports import TicketSource


class JsonlTicketSource(TicketSource):
    def __init__(self, path: Path):
        self._path = path

    def in_period(self, start: date, end: date) -> list[dict]:
        selected = []
        with self._path.open(encoding="utf-8") as file:
            for line in file:
                ticket = json.loads(line)
                day = datetime.fromisoformat(ticket["created_at"]).date()
                if start <= day <= end:
                    selected.append(ticket)
        return selected
