import os
from pathlib import Path

from fastapi import FastAPI
from pydantic import BaseModel, HttpUrl

from . import classification, extraction, report, suggestion
from .adapters.gateway import GatewayLanguageModel
from .adapters.tickets import JsonlTicketSource
from .schemas import (Classification, OrderData, PeriodInput, ReplySuggestion, TicketInput,
                      TopicsReport)


class Settings(BaseModel):
    gateway_url: HttpUrl
    gateway_api_key: str
    gateway_timeout_seconds: float = 25.0
    max_output_tokens: int = 2000
    tickets_file: Path = Path("/data/tickets.jsonl")

    @classmethod
    def from_env(cls) -> "Settings":
        names = ("GATEWAY_URL", "GATEWAY_API_KEY", "GATEWAY_TIMEOUT_SECONDS", "MAX_OUTPUT_TOKENS", "TICKETS_FILE")
        return cls(**{name.lower(): os.environ[name] for name in names if name in os.environ})


settings = Settings.from_env()
language_model = GatewayLanguageModel(str(settings.gateway_url).rstrip("/"), settings.gateway_api_key,
                                      settings.gateway_timeout_seconds, settings.max_output_tokens)
ticket_source = JsonlTicketSource(settings.tickets_file)

app = FastAPI(title="Helpdesk")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tickets/classification")
def classify_ticket(ticket: TicketInput) -> Classification:
    return classification.classify(ticket, language_model)


@app.post("/tickets/reply-suggestion")
def suggest_reply(ticket: TicketInput) -> ReplySuggestion:
    return suggestion.suggest(ticket, language_model)


@app.post("/tickets/extraction")
def extract_order_data(ticket: TicketInput) -> OrderData:
    return extraction.extract(ticket, language_model)


@app.post("/reports/topics")
def topics_report(period: PeriodInput) -> TopicsReport:
    return report.topics(period, language_model, ticket_source)
