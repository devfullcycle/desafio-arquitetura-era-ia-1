import json
from datetime import date

import pytest
from fastapi import HTTPException

from helpdesk import classification, extraction, report, suggestion
from helpdesk.ports import ModelUnavailableError
from helpdesk.schemas import PeriodInput, TicketInput
from tests.unit.fakes import FakeLanguageModel, FakeTicketSource, topics_answer

TICKET = TicketInput(ticket_id="TK-1", text="Pedido #123456 atrasado")


def test_classification_asks_its_logical_capability_with_a_timeout():
    model = FakeLanguageModel('{"category": "delivery", "priority": "high"}')

    result = classification.classify(TICKET, model)

    assert result.model_dump() == {"ticket_id": "TK-1", "category": "delivery", "priority": "high"}
    assert model.calls == [{"capability": "helpdesk-classify", "task": "classify",
                            "content": TICKET.text, "timeout": classification.TIMEOUT_SECONDS}]


def test_classification_rejects_values_outside_the_contract():
    with pytest.raises(HTTPException) as error:
        classification.classify(TICKET, FakeLanguageModel('{"category": "x", "priority": "high"}'))
    assert error.value.status_code == 502


def test_extraction_rejects_malformed_order_number():
    with pytest.raises(HTTPException) as error:
        extraction.extract(TICKET, FakeLanguageModel('{"order_number": "123", "product": null}'))
    assert error.value.status_code == 502


def test_extraction_accepts_missing_order():
    result = extraction.extract(TICKET, FakeLanguageModel('{"order_number": null, "product": "air fryer"}'))
    assert (result.order_number, result.product) == (None, "air fryer")


def test_model_unavailability_propagates_from_features():
    with pytest.raises(ModelUnavailableError):
        extraction.extract(TICKET, FakeLanguageModel(ModelUnavailableError("down")))


def test_suggestion_streams_from_its_capability():
    model = FakeLanguageModel(chunks=["Olá", "!"])

    assert list(suggestion.suggest(TICKET, model)) == ["Olá", "!"]
    assert model.calls[0]["capability"] == "helpdesk-suggest"


def make_tickets(count: int) -> list[dict]:
    return [{"id": f"TK-{n:05d}", "text": "atraso"} for n in range(1, count + 1)]


def test_report_splits_in_batches_and_merges_in_batch_order():
    model = FakeLanguageModel(topics_answer)
    progress: list[tuple[int, int]] = []

    result = report.topics(PeriodInput(start=date(2026, 8, 1), end=date(2026, 8, 2)), model,
                           FakeTicketSource(make_tickets(320)), lambda done, total: progress.append((done, total)))

    assert len(model.calls) == 3
    assert result.total_tickets == 320
    assert [(t.topic, t.count, t.examples) for t in result.topics] == [
        ("Atraso", 320, ["TK-00001", "TK-00002", "TK-00003"])]
    assert progress[0] == (0, 320) and progress[-1] == (320, 320)


def test_report_merge_sorts_by_count_then_topic():
    answers = [{"topics": [{"topic": "B", "count": 2, "examples": ["1"]}, {"topic": "A", "count": 2, "examples": []}]},
               {"topics": [{"topic": "C", "count": 5, "examples": ["2", "3", "4", "5"]}]}]

    assert [(t.topic, t.count, t.examples) for t in report.merge(answers)] == [
        ("C", 5, ["2", "3", "4"]), ("A", 2, []), ("B", 2, ["1"])]


def test_report_fails_when_a_batch_fails():
    def flaky(_capability, _task, content):
        if "TK-00151" in content:
            raise ModelUnavailableError("down")
        return topics_answer(_capability, _task, content)

    with pytest.raises(ModelUnavailableError):
        report.topics(PeriodInput(start=date(2026, 8, 1), end=date(2026, 8, 1)), FakeLanguageModel(flaky),
                      FakeTicketSource(make_tickets(300)))


def test_report_validates_period():
    with pytest.raises(HTTPException) as error:
        report.validate(PeriodInput(start=date(2026, 8, 2), end=date(2026, 8, 1)))
    assert error.value.status_code == 422


def test_report_of_empty_period_makes_no_call():
    model = FakeLanguageModel(topics_answer)
    result = report.topics(PeriodInput(start=date(2026, 9, 1), end=date(2026, 9, 1)), model, FakeTicketSource([]))
    assert (result.total_tickets, result.topics, model.calls) == (0, [], [])
    assert json.loads(result.model_dump_json())["topics"] == []
