"""The assistant with a pretend model. No test asks a real one."""

import json
from collections.abc import Callable, Iterator, Sequence
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import anthropic
import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from conftest import Register
from gradeorsell.core.config import Settings, get_settings
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.queue import enqueue, get_queue
from gradeorsell.modules.assistant import service
from gradeorsell.modules.assistant.checking import keep_known_links, unsupported_numbers
from gradeorsell.modules.assistant.claude import Claude
from gradeorsell.modules.assistant.lookups import LOOKUPS
from gradeorsell.modules.assistant.model import (
    Call,
    CallResult,
    Exchange,
    ModelRefusedError,
    ModelRejectedError,
    ModelUnavailableError,
    Reply,
    Tool,
)
from gradeorsell.modules.identity.service import member_of
from gradeorsell.worker.app import app as worker
from test_cards import URL, add, make_collection

API = "/api/v1/assistant"
Step = Callable[[Sequence[CallResult]], Reply]


class Pretend:
    """Follows a script and remembers what it was told."""

    def __init__(self, *steps: Step) -> None:
        self.steps = list(steps)
        self.earlier: Sequence[Exchange] = ()
        self.question = ""
        self.results: list[CallResult] = []

    def start(
        self,
        instructions: str,
        tools: Sequence[Tool],
        earlier: Sequence[Exchange],
        question: str,
    ) -> "Pretend":
        self.earlier, self.question = earlier, question
        return self

    def next(self, results: Sequence[CallResult] = ()) -> Reply:
        self.results += results
        return self.steps.pop(0)(results)


def says(answer: str) -> Step:
    return lambda _: Reply(answer, input_tokens=10, output_tokens=5)


def calls(name: str, **arguments: Any) -> Step:
    return lambda _: Reply("", [Call("1", name, arguments)], 10, 5)


def fails(error: Exception) -> Step:
    def step(_: Sequence[CallResult]) -> Reply:
        raise error

    return step


@pytest.fixture
def queue(ada: TestClient) -> Iterator[list[tuple[str, ...]]]:
    sent: list[tuple[str, ...]] = []
    app: Any = ada.app
    settings = Settings(assistant_api_key="key", assistant_questions_per_day=3)
    app.dependency_overrides[get_queue] = lambda: lambda *task: sent.append(task)
    app.dependency_overrides[get_settings] = lambda: settings
    yield sent
    app.dependency_overrides.clear()


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def ask(
    browser: TestClient,
    queue: list[tuple[str, ...]],
    question: str,
    model: Pretend,
    conversation: str | None = None,
) -> Any:
    response = browser.post(
        f"{API}/questions", json={"question": question, "conversation_id": conversation}
    )
    assert response.status_code == 202, response.text
    task, workspace, asked = queue.pop()
    assert task == service.ANSWER_TASK
    service.answer(UUID(workspace), UUID(asked), model)
    found = browser.get(f"{API}/conversations/{response.json()['conversation_id']}").json()
    return found[-1]


def test_an_answer_comes_from_the_records(ada: TestClient, queue: list[tuple[str, ...]]) -> None:
    [card] = add(ada, make_collection(ada), price="12.5", currency="USD").json()
    model = Pretend(
        calls("find_cards", text="nami"),
        says(f"[Nami](/cards/{card}) cost $12.50, not $99. See [this](https://example.com)."),
    )
    found = ask(ada, queue, "What did Nami cost?", model)
    assert found["status"] == "answered"
    assert found["answer"] == f"[Nami](/cards/{card}) cost $12.50, not $99. See this."
    assert found["unsupported"] == ["$99"]
    assert found["lookups"] == [{"name": "find_cards", "arguments": {"text": "nami"}}]
    [result] = model.results
    [shown] = json.loads(result.text)["cards"]
    assert (shown["id"], shown["paid"]) == (card, "12.5 USD")

    # A second question sees the first one, but not the records behind it.
    later = Pretend(says("Yes."))
    ask(ada, queue, "Are you sure?", later, found["conversation_id"])
    assert later.earlier == [Exchange("What did Nami cost?", found["answer"])]
    [conversation] = ada.get(API).json()["conversations"]
    assert conversation["first_question"] == "What did Nami cost?"

    assert ada.delete(f"{API}/conversations/{conversation['id']}").status_code == 204
    assert ada.get(API).json() == {"is_on": True, "conversations": []}


def test_mistakes_are_told_to_the_model(ada: TestClient, queue: list[tuple[str, ...]]) -> None:
    model = Pretend(
        calls("price_changes", days=12),
        calls("card_details", card_id=str(uuid4())),
        calls("sell_everything"),
        calls("submission_if_graded", submission_id=str(uuid4()), shares=[]),
        says("I could not find it."),
    )
    found = ask(ada, queue, "Well?", model)
    assert all(result.is_error for result in model.results)
    assert found["lookups"] == []


@pytest.mark.parametrize(
    ("error", "failure"),
    [
        (ModelUnavailableError(), "unavailable"),
        (ModelRejectedError(), "not_set_up"),
        (ModelRefusedError(), "refused"),
    ],
)
def test_a_failure_is_shown(
    ada: TestClient, queue: list[tuple[str, ...]], error: Exception, failure: str
) -> None:
    found = ask(ada, queue, "Hello?", Pretend(fails(error)))
    assert (found["status"], found["failure"], found["answer"]) == ("failed", failure, "")


def test_the_model_cannot_go_on_forever(ada: TestClient, queue: list[tuple[str, ...]]) -> None:
    found = ask(ada, queue, "Hello?", Pretend(*[calls("alerts")] * 50))
    assert found["failure"] == "too_many_steps"


def test_limits(ada: TestClient, queue: list[tuple[str, ...]], owner_engine: Engine) -> None:
    body = {"question": "Hello?"}
    assert ada.post(f"{API}/questions", json=body).status_code == 202
    waiting = ada.post(f"{API}/questions", json=body)
    assert (waiting.status_code, waiting.json()["error"]["code"]) == (409, "still_answering")
    # The worker died. The question does not block the next one forever.
    with owner_engine.begin() as connection:
        connection.execute(
            text("UPDATE assistant_questions SET created_at = created_at - :age"),
            {"age": service.GIVEN_UP_AFTER + timedelta(minutes=1)},
        )
    [conversation] = ada.get(API).json()["conversations"]
    [old] = ada.get(f"{API}/conversations/{conversation['id']}").json()
    assert (old["status"], old["failure"]) == ("failed", "unavailable")
    ask(ada, queue, "Two", Pretend(says("Yes.")))
    ask(ada, queue, "Three", Pretend(says("Yes.")))
    assert ada.post(f"{API}/questions", json=body).json()["error"]["code"] == "too_many_questions"


def test_deleting_a_conversation_does_not_give_the_questions_back(
    ada: TestClient, queue: list[tuple[str, ...]]
) -> None:
    for _ in range(3):
        answered = ask(ada, queue, "Hello?", Pretend(says("Yes.")))
        conversation = f"{API}/conversations/{answered['conversation_id']}"
        assert ada.delete(conversation).status_code == 204
    again = ada.post(f"{API}/questions", json={"question": "Hello?"})
    assert again.json()["error"]["code"] == "too_many_questions"


def test_the_worker_gets_the_question() -> None:
    assert service.ANSWER_TASK in worker.tasks
    enqueue(service.ANSWER_TASK, "a", "b")
    with worker.connection_for_read() as connection:  # type: ignore[no-untyped-call]
        queue = connection.SimpleQueue(worker.conf.task_default_queue)
        message = queue.get(block=False)
        message.ack()
        queue.close()
    assert message.headers["task"] == service.ANSWER_TASK
    assert message.payload[0] == ["a", "b"]


def test_it_is_off_without_a_key(ada: TestClient) -> None:
    assert ada.get(API).json()["is_on"] is False
    response = ada.post(f"{API}/questions", json={"question": "Hello?"})
    assert response.json()["error"]["code"] == "assistant_off"


def test_conversations_are_private(
    ada: TestClient, queue: list[tuple[str, ...]], register: Register
) -> None:
    [card] = add(ada, make_collection(ada)).json()
    conversation = ask(ada, queue, "Hello?", Pretend(says("Yes.")))["conversation_id"]
    bob = register("bob@example.com")
    app: Any = bob.app
    app.dependency_overrides[get_queue] = lambda: lambda *task: queue.append(task)
    app.dependency_overrides[get_settings] = lambda: Settings(assistant_api_key="key")
    try:
        assert bob.get(API).json()["conversations"] == []
        assert bob.get(f"{API}/conversations/{conversation}").status_code == 404
        assert bob.delete(f"{API}/conversations/{conversation}").status_code == 404
        body = {"question": "And?", "conversation_id": conversation}
        assert bob.post(f"{API}/questions", json=body).status_code == 404
        model = Pretend(
            calls("card_details", card_id=card), calls("find_cards"), says("Nothing here.")
        )
        ask(bob, queue, "Which cards?", model)
        assert model.results[0].is_error
        assert json.loads(model.results[1].text)["total"] == 0
    finally:
        app.dependency_overrides.clear()


def test_every_lookup_works_and_leaves_private_notes_out(
    ada: TestClient, queue: list[tuple[str, ...]], owner_engine: Engine
) -> None:
    secret: dict[str, Any] = {
        "notes": "SECRET",
        "source": "SECRET",
        "price": "4",
        "currency": "USD",
    }
    [card] = add(ada, make_collection(ada), **secret).json()
    add(
        ada,
        make_collection(ada, "Slabs"),
        grading_company="PSA",
        grade="9",
        certification_number="SECRET",
    )
    odds = [
        {"grade": "10", "value": "300", "probability": "0.5"},
        {"grade": "9", "value": "60", "probability": "0.5"},
    ]
    grading = {"currency": "USD", "grading_fee": "20", "raw_value": "50", "outcomes": odds}
    saved = ada.put(f"{URL}/{card}/grading", json=grading)
    assert saved.status_code == 200, saved.text
    new = {"name": "First", "currency": "USD", "notes": "SECRET", "tracking_out": "SECRET"}
    created = ada.post("/api/v1/submissions", json=new).json()["submission"]["id"]

    arguments: dict[str, dict[str, Any]] = {
        "card_details": {"card_id": card},
        "plan_grading_budget": {"budget": "5"},
        "submission_details": {"submission_id": created},
        "submission_if_graded": {
            "submission_id": created,
            "shares": [{"grade": 9, "share": 1}],
        },
    }
    with owner_engine.connect() as connection:
        workspace, user = connection.execute(
            text("SELECT workspace_id, user_id FROM workspace_members")
        ).one()

    def look_up(name: str, **wanted: Any) -> Any:
        lookup = next(item for item in LOOKUPS if item.name == name)
        with session_scope() as session:
            session.execute(text("SET TRANSACTION READ ONLY"))
            bind_workspace(session, workspace)
            found = lookup(session, member_of(session, workspace, user), wanted)
        assert "SECRET" not in found
        return json.loads(found)

    plan = look_up("plan_grading_budget", budget="100", currency="USD")
    assert [item["card"]["id"] for item in plan["cards"]] == [card]
    assert (plan["grading_cost"], plan["left"]) == ("20", "80")
    assert ada.post(f"/api/v1/submissions/{created}/cards", json={"ids": [card]}).is_success
    # Cards that are already on their way are not planned again.
    assert look_up("plan_grading_budget", budget="100", currency="USD")["cards"] == []

    for lookup in LOOKUPS:
        assert look_up(lookup.name, **arguments.get(lookup.name, {})) is not None

    shares = [{"grade": 9, "share": 0.7}, {"grade": 10, "share": 0.3}]
    mixed = look_up("submission_if_graded", submission_id=created, shares=shares)
    # 0.7 * (60 - 50 - 20) + 0.3 * (300 - 50 - 20)
    assert mixed["gain_against_selling_raw"] == "62"
    unknown = look_up(
        "submission_if_graded", submission_id=created, shares=[{"grade": 7, "share": 1}]
    )
    assert (unknown["gain_against_selling_raw"], unknown["cards_with_known_values"]) == (None, 0)


@pytest.mark.parametrize(
    ("answer", "missing"),
    [
        ("It is worth $1,234.50, up 12%.", []),
        ("About $1,235, up 12.3% since 2024-01-31.", []),
        ("Down 12%, which is -0.123 or -$1,234.5.", []),
        ("You own 3 of OP01-016 (127/131) in PSA 10, since 2023.", []),
        ("It is worth $1,240.", ["$1,240"]),
        ("$9 for 47 cards, up 13%", ["$9", "47", "13%"]),
        ("[Nami 88](/cards/77) rose ₪5", ["88", "₪5"]),
    ],
)
def test_numbers_are_compared_with_the_records(answer: str, missing: list[str]) -> None:
    assert unsupported_numbers(answer, ['{"amount":"1234.5","fraction":"0.123"}']) == missing


def test_digits_inside_an_id_prove_nothing() -> None:
    record = '{"id":"01a2bc58-ff69-7162-99b9-e48e44afec29"}'
    assert unsupported_numbers("It cost $99 or $7162.", [record]) == ["$99", "$7162"]


def test_links_lead_only_to_cards_that_were_looked_up() -> None:
    known, other = str(uuid4()), str(uuid4())
    answer = f"[a](/cards/{known}) [b](/cards/{other}) [c](javascript:x) [d](//evil/cards/{known})"
    assert keep_known_links(answer, [f'"id":"{known}"']) == f"[a](/cards/{known}) b c d"


def claude(*responses: tuple[int, dict[str, Any]]) -> tuple[Claude, list[Any]]:
    sent: list[Any] = []
    left = list(responses)

    def handle(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        status, body = left.pop(0)
        return httpx2.Response(status, json=body)

    client = anthropic.Anthropic(
        api_key="key",
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(handle)),
    )
    return Claude(client, "claude-opus-5-6"), sent


def message(stop: str, *content: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    return 200, {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-6",
        "content": list(content),
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": {"input_tokens": 7, "output_tokens": 3, "cache_read_input_tokens": 100},
    }


def test_claude_gets_its_own_words_back_unchanged() -> None:
    thought = {"type": "thinking", "thinking": "", "signature": "abc"}
    use = {"type": "tool_use", "id": "t1", "name": "alerts", "input": {}}
    model, sent = claude(
        message("tool_use", thought, use), message("end_turn", {"type": "text", "text": "Done."})
    )
    talk = model.start("Rules", [LOOKUPS[0].tool()], [Exchange("a", "b")], "c")
    reply = talk.next()
    assert reply.calls == [Call("t1", "alerts", {})]
    assert reply.input_tokens == 107
    assert talk.next([CallResult("t1", "{}")]).text == "Done."
    first, second = sent
    assert [item["role"] for item in first["messages"]] == ["user", "assistant", "user"]
    assert second["messages"][: len(first["messages"])] == first["messages"]
    assert second["messages"][3]["content"] == [thought, use]
    assert second["messages"][4]["content"][0]["tool_use_id"] == "t1"
    assert (second["system"], second["tools"]) == (first["system"], first["tools"])


@pytest.mark.parametrize(
    ("response", "error"),
    [
        (message("refusal"), ModelRefusedError),
        (
            message("max_tokens", {"type": "tool_use", "id": "t", "name": "alerts", "input": {}}),
            ModelUnavailableError,
        ),
        ((401, {"error": {"type": "authentication_error"}}), ModelRejectedError),
        ((400, {"error": {"type": "invalid_request_error"}}), ModelRejectedError),
        ((429, {"error": {"type": "rate_limit_error"}}), ModelUnavailableError),
        ((529, {}), ModelUnavailableError),
    ],
)
def test_claude_errors(response: tuple[int, dict[str, Any]], error: type[Exception]) -> None:
    model, _ = claude(response)
    with pytest.raises(error):
        model.start("Rules", [], [], "c").next()
