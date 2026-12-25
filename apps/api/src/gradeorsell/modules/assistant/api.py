from datetime import datetime
from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, StringConstraints

from gradeorsell.api_deps import Config, CurrentActor, Db
from gradeorsell.core.queue import Enqueue, get_queue
from gradeorsell.modules.assistant import service
from gradeorsell.modules.assistant.lookups import LookupName
from gradeorsell.modules.assistant.models import AssistantQuestion
from gradeorsell.modules.plans import service as plans

router = APIRouter(prefix="/assistant", tags=["assistant"])


class LookupOut(BaseModel):
    name: LookupName
    arguments: dict[str, Any]


class QuestionOut(BaseModel):
    id: UUID
    conversation_id: UUID
    question: str
    status: Literal["waiting", "answered", "failed"]
    answer: str
    """Plain text. The only links are `[name](/cards/{id})`, to the user's own cards."""
    failure: service.Failure | None
    lookups: list[LookupOut]
    """Which records the answer was written from."""
    unsupported: list[str]
    """Numbers in the answer that are in none of these records."""
    created_at: datetime

    @classmethod
    def of(cls, question: AssistantQuestion) -> "QuestionOut":
        state, failure = service.state_of(question)
        return cls(
            id=question.id,
            conversation_id=question.conversation_id,
            question=question.question,
            status=cast(Literal["waiting", "answered", "failed"], state),
            answer=question.answer,
            failure=cast(service.Failure | None, failure),
            lookups=[LookupOut.model_validate(item) for item in question.lookups if item["found"]],
            unsupported=question.unsupported,
            created_at=question.created_at,
        )


class ConversationOut(BaseModel):
    id: UUID
    first_question: str
    created_at: datetime


class Assistant(BaseModel):
    is_on: bool
    conversations: list[ConversationOut]


class NewQuestion(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    conversation_id: UUID | None = None
    """Null starts a new conversation."""


@router.get("")
def get_assistant(actor: CurrentActor, db: Db, settings: Config) -> Assistant:
    return Assistant(
        is_on=settings.has_assistant and plans.includes(db, actor.workspace_id, "assistant"),
        conversations=[
            ConversationOut(
                id=item.conversation_id, first_question=item.question, created_at=item.created_at
            )
            for item in service.conversations(db, actor)
        ],
    )


@router.post("/questions", status_code=status.HTTP_202_ACCEPTED)
def ask(
    body: NewQuestion,
    actor: CurrentActor,
    db: Db,
    settings: Config,
    enqueue: Annotated[Enqueue, Depends(get_queue)],
) -> QuestionOut:
    """The answer comes later: read the conversation again until it is there."""
    return QuestionOut.of(
        service.ask(db, actor, settings, enqueue, body.question, body.conversation_id)
    )


@router.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: UUID, actor: CurrentActor, db: Db) -> list[QuestionOut]:
    return [QuestionOut.of(item) for item in service.conversation(db, actor, conversation_id)]


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def forget_conversation(conversation_id: UUID, actor: CurrentActor, db: Db) -> None:
    service.forget(db, actor, conversation_id)
