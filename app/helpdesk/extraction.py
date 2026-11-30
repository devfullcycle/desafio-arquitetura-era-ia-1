import json
import re

from fastapi import HTTPException

from .ports import LanguageModel
from .schemas import OrderData, TicketInput

CAPABILITY = "helpdesk-extract"
TIMEOUT_SECONDS = 13.0
ORDER_FORMAT = re.compile(r"^#\d{6}$")


def extract(ticket: TicketInput, model: LanguageModel) -> OrderData:
    text = model.complete(CAPABILITY, "extract", ticket.text, TIMEOUT_SECONDS)
    data = json.loads(text)
    order_number = data.get("order_number")
    if order_number is not None and not ORDER_FORMAT.match(order_number):
        raise HTTPException(status_code=502, detail="Número de pedido em formato inválido")
    return OrderData(ticket_id=ticket.ticket_id, order_number=order_number, product=data.get("product"))
