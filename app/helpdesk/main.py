import json
import logging
import os
from collections.abc import Iterator
from itertools import chain
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from pydantic import BaseModel, HttpUrl

from . import classification, extraction, report, suggestion
from .adapters.gateway import GatewayLanguageModel
from .adapters.jobs import InMemoryJobRunner
from .adapters.tickets import JsonlTicketSource
from .ports import ModelUnavailableError
from .schemas import Classification, OrderData, PeriodInput, TicketInput, TopicsReport

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("helpdesk")

REPORT_RETRY_AFTER_SECONDS = 5
STREAM_INTERRUPTED_MESSAGE = "A geração foi interrompida"


class Settings(BaseModel):
    gateway_url: HttpUrl
    gateway_api_key: str
    max_output_tokens: int = 2000
    tickets_file: Path = Path("/data/tickets.jsonl")
    report_workers: int = 2

    @classmethod
    def from_env(cls) -> "Settings":
        names = ("GATEWAY_URL", "GATEWAY_API_KEY", "MAX_OUTPUT_TOKENS", "TICKETS_FILE", "REPORT_WORKERS")
        return cls(**{name.lower(): os.environ[name] for name in names if name in os.environ})


settings = Settings.from_env()
language_model = GatewayLanguageModel(str(settings.gateway_url).rstrip("/"), settings.gateway_api_key,
                                      settings.max_output_tokens)
ticket_source = JsonlTicketSource(settings.tickets_file)
report_jobs = InMemoryJobRunner(max_workers=settings.report_workers)

app = FastAPI(title="Helpdesk")


@app.exception_handler(ModelUnavailableError)
def model_unavailable(request: Request, error: ModelUnavailableError) -> JSONResponse:
    logger.warning(json.dumps({"event": "model_unavailable", "path": request.url.path, "error": str(error)}))
    return JSONResponse(status_code=503, content={"detail": "Nenhum modelo disponível no momento para esta operação"})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tickets/classification")
def classify_ticket(ticket: TicketInput) -> Classification:
    return classification.classify(ticket, language_model)


@app.post("/tickets/reply-suggestion")
def suggest_reply(ticket: TicketInput) -> StreamingResponse:
    chunks = suggestion.suggest(ticket, language_model)
    # The first chunk is awaited before answering: a failure of the whole fallback chain still
    # becomes an explicit 503, and only failures after the 200 travel as an SSE error event.
    first = next(chunks, "")
    return StreamingResponse(
        sse_suggestion(ticket.ticket_id, chain([first], chunks)),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def sse_suggestion(ticket_id: str, chunks: Iterator[str]) -> Iterator[str]:
    try:
        for chunk in chunks:
            yield sse({"chunk": chunk})
    except ModelUnavailableError as error:
        logger.warning(json.dumps({"event": "stream_interrupted", "ticket_id": ticket_id, "error": str(error)}))
        yield sse({"ticket_id": ticket_id, "message": STREAM_INTERRUPTED_MESSAGE}, event="error")
        return
    yield sse({"ticket_id": ticket_id}, event="end")


def sse(data: dict, event: str | None = None) -> str:
    prefix = f"event: {event}\n" if event else ""
    return f"{prefix}data: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.post("/tickets/extraction")
def extract_order_data(ticket: TicketInput) -> OrderData:
    return extraction.extract(ticket, language_model)


@app.post("/reports/topics", status_code=202)
def request_topics_report(period: PeriodInput) -> JSONResponse:
    report.validate(period)
    job = report_jobs.submit(lambda progress: report.topics(period, language_model, ticket_source, progress))
    return JSONResponse(
        status_code=202,
        content={"job_id": job.id, "state": job.state},
        headers={"Location": f"/reports/topics/status/{job.id}", "Retry-After": str(REPORT_RETRY_AFTER_SECONDS)},
    )


@app.get("/reports/topics/status/{job_id}", response_model=None)
def topics_report_status(job_id: str) -> JSONResponse | RedirectResponse:
    job = report_jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Relatório não encontrado")
    if job.state == "done":
        return RedirectResponse(url=f"/reports/topics/{job_id}", status_code=303)
    headers = {} if job.state == "failed" else {"Retry-After": str(REPORT_RETRY_AFTER_SECONDS)}
    return JSONResponse(content=job.model_dump(exclude={"id"}, exclude_none=True), headers=headers)


@app.get("/reports/topics/{job_id}")
def topics_report_result(job_id: str) -> TopicsReport:
    job = report_jobs.get(job_id)
    if job is None or job.state != "done":
        raise HTTPException(status_code=404, detail="Relatório não encontrado ou ainda não concluído")
    return job.result
