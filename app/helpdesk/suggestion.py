from .ports import LanguageModel
from .schemas import ReplySuggestion, TicketInput

CAPABILITY = "helpdesk-suggest"


def suggest(ticket: TicketInput, model: LanguageModel) -> ReplySuggestion:
    text = model.complete(CAPABILITY, "suggest", ticket.text)
    return ReplySuggestion(ticket_id=ticket.ticket_id, suggestion=text)
