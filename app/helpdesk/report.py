import json
import threading
from concurrent.futures import FIRST_EXCEPTION, ThreadPoolExecutor, wait

from fastapi import HTTPException

from .ports import LanguageModel, ProgressCallback, TicketSource
from .schemas import PeriodInput, Topic, TopicsReport

CAPABILITY = "helpdesk-topics"
# The whole period does not fit in the 8k-token context window: ~150 tickets per call (~6.7k tokens).
TICKETS_PER_CALL = 150
PARALLEL_BATCHES = 4
# Above the gateway chain (3 destinations x 15 s), so a stuck batch always ends as a failure.
TIMEOUT_SECONDS = 50.0


def validate(period: PeriodInput) -> None:
    if period.start > period.end:
        raise HTTPException(status_code=422, detail="A data inicial é posterior à data final")


def topics(period: PeriodInput, model: LanguageModel, source: TicketSource,
           on_progress: ProgressCallback = lambda done, total: None) -> TopicsReport:
    validate(period)
    selected = source.in_period(period.start, period.end)
    batches = [selected[first:first + TICKETS_PER_CALL] for first in range(0, len(selected), TICKETS_PER_CALL)]
    on_progress(0, len(selected))

    processed = 0
    lock = threading.Lock()

    def analyze(batch: list[dict]) -> dict:
        nonlocal processed
        content = "\n".join(f"[{t['id']}] {t['text']}" for t in batch)
        answer = json.loads(model.complete(CAPABILITY, "topics", content, TIMEOUT_SECONDS))
        with lock:
            processed += len(batch)
            on_progress(processed, len(selected))
        return answer

    pool = ThreadPoolExecutor(max_workers=PARALLEL_BATCHES, thread_name_prefix="topics")
    futures = [pool.submit(analyze, batch) for batch in batches]
    try:
        wait(futures, return_when=FIRST_EXCEPTION)
        failed = next((future for future in futures if future.done() and future.exception()), None)
        if failed is not None:
            raise failed.exception()
        answers = [future.result() for future in futures]
    finally:
        # Fail fast: pending batches are dropped instead of being paid for after the job already failed.
        pool.shutdown(wait=False, cancel_futures=True)

    return TopicsReport(start=period.start, end=period.end, total_tickets=len(selected), topics=merge(answers))


def merge(answers: list[dict]) -> list[Topic]:
    """Merges batch answers in batch order, so examples are the same as a sequential run."""
    totals: dict[str, dict] = {}
    for answer in answers:
        for item in answer["topics"]:
            current = totals.setdefault(item["topic"], {"count": 0, "examples": []})
            current["count"] += item["count"]
            current["examples"] = (current["examples"] + item["examples"])[:3]
    items = [Topic(topic=name, **data) for name, data in totals.items()]
    items.sort(key=lambda t: (-t.count, t.topic))
    return items
