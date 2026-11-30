from collections.abc import Iterator

from .ports import LanguageModel
from .schemas import TicketInput

CAPABILITY = "helpdesk-suggest"
# Maximum silence between two chunks; the gateway resolves its fallback chain before the first one.
TIMEOUT_SECONDS = 20.0


def suggest(ticket: TicketInput, model: LanguageModel) -> Iterator[str]:
    return model.stream(CAPABILITY, "suggest", ticket.text, TIMEOUT_SECONDS)
