"""Questions to the assistant. The worker answers them, so nobody has to keep a page open."""

from collections.abc import Sequence
from dataclasses import asdict
from datetime import timedelta
from typing import Literal
from uuid import UUID

import structlog
from kombu.exceptions import OperationalError
from redis.exceptions import RedisError
from sqlalchemy import ColumnElement, delete, func, select, text
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings, get_settings
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.errors import AppError, NotFoundError, ServiceUnavailableError
from gradeorsell.core.ids import uuid7
from gradeorsell.core.queue import Enqueue
from gradeorsell.modules.assistant import answering
from gradeorsell.modules.assistant.claude import Claude
from gradeorsell.modules.assistant.lookups import LOOKUPS, LookupFailedError
from gradeorsell.modules.assistant.model import (
    Call,
    CallResult,
    Exchange,
    LanguageModel,
    ModelRefusedError,
    ModelRejectedError,
    ModelUnavailableError,
)
from gradeorsell.modules.assistant.models import AssistantQuestion
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.audit.models import AuditLog
from gradeorsell.modules.identity.service import Actor, member_of
from gradeorsell.modules.plans import service as plans
from gradeorsell.modules.plans.models import Plan

log = structlog.get_logger("gradeorsell.assistant")

Failure = Literal["unavailable", "not_set_up", "refused", "too_many_steps"]
ANSWER_TASK = "assistant.answer"
_ASKED = "assistant.asked"
GIVEN_UP_AFTER = timedelta(minutes=20)
"""After the worker's hard time limit. A question older than this gets no answer."""
REMEMBERED = 10
MAX_CONVERSATIONS = 30

_READ_ONLY = text("SET TRANSACTION READ ONLY")
_ONE_AT_A_TIME = text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))")


class AssistantOffError(AppError):
    status = 409
    code = "assistant_off"
    message = "The assistant is not set up on this server."


class StillAnsweringError(AppError):
    status = 409
    code = "still_answering"
    message = "Wait for the answer to your last question."


class TooManyQuestionsError(AppError):
    status = 429
    code = "too_many_questions"
    message = "You asked as many questions as this server allows in a day."


def ask(
    session: Session,
    actor: Actor,
    settings: Settings,
    enqueue: Enqueue,
    question: str,
    conversation_id: UUID | None,
) -> AssistantQuestion:
    if not settings.has_assistant:
        raise AssistantOffError
    plans.require_feature(session, actor, "assistant")
    session.execute(_ONE_AT_A_TIME, {"key": f"assistant:{actor.user.id}"})
    if conversation_id is not None:
        conversation(session, actor, conversation_id)
    now, mine = utcnow(), _mine(actor)
    if session.scalar(
        select(func.count()).where(
            *mine,
            AssistantQuestion.status == "waiting",
            AssistantQuestion.created_at > now - GIVEN_UP_AFTER,
        )
    ):
        raise StillAnsweringError
    plan = plans.plan_of(session, actor.workspace_id)
    if asked_today(session, actor) >= questions_per_day(settings, plan):
        raise TooManyQuestionsError
    asked = AssistantQuestion(
        workspace_id=actor.workspace_id,
        user_id=actor.user.id,
        conversation_id=conversation_id or uuid7(),
        question=question,
    )
    session.add(asked)
    # The worker must be able to see it.
    session.commit()
    try:
        enqueue(ANSWER_TASK, str(actor.workspace_id), str(asked.id))
    except (OperationalError, RedisError) as error:
        session.delete(asked)
        session.commit()
        raise ServiceUnavailableError from error
    audit.record(session, _ASKED, actor_user_id=actor.user.id)
    return asked


def asked_today(session: Session, actor: Actor) -> int:
    """In the last 24 hours. From the audit log, because a deleted question cost money too."""
    recent = select(func.count()).where(
        AuditLog.workspace_id == actor.workspace_id,
        AuditLog.actor_user_id == actor.user.id,
        AuditLog.action == _ASKED,
        AuditLog.occurred_at > utcnow() - timedelta(days=1),
    )
    return session.scalar(recent) or 0


def questions_per_day(settings: Settings, plan: Plan) -> int:
    """A plan can allow less than the server does, but not more."""
    limit = settings.assistant_questions_per_day
    return limit if plan.questions_per_day is None else min(limit, plan.questions_per_day)


def _mine(actor: Actor) -> tuple[ColumnElement[bool], ...]:
    return (
        AssistantQuestion.workspace_id == actor.workspace_id,
        AssistantQuestion.user_id == actor.user.id,
    )


def conversations(session: Session, actor: Actor) -> list[AssistantQuestion]:
    """The first question of each conversation, from the newest conversation."""
    first = (
        select(func.min(AssistantQuestion.created_at))
        .where(*_mine(actor))
        .group_by(AssistantQuestion.conversation_id)
    )
    return list(
        session.scalars(
            select(AssistantQuestion)
            .where(*_mine(actor), AssistantQuestion.created_at.in_(first))
            .order_by(AssistantQuestion.created_at.desc())
            .limit(MAX_CONVERSATIONS)
        )
    )


def conversation(
    session: Session, actor: Actor, conversation_id: UUID
) -> Sequence[AssistantQuestion]:
    found = session.scalars(
        select(AssistantQuestion)
        .where(*_mine(actor), AssistantQuestion.conversation_id == conversation_id)
        .order_by(AssistantQuestion.created_at)
    ).all()
    if not found:
        raise NotFoundError
    return found


def forget(session: Session, actor: Actor, conversation_id: UUID) -> None:
    conversation(session, actor, conversation_id)
    session.execute(
        delete(AssistantQuestion).where(
            *_mine(actor), AssistantQuestion.conversation_id == conversation_id
        )
    )


def state_of(question: AssistantQuestion) -> tuple[str, str | None]:
    """A question whose worker died does not wait forever."""
    if question.status == "waiting" and question.created_at < utcnow() - GIVEN_UP_AFTER:
        return "failed", "unavailable"
    return question.status, question.failure


def answer(workspace_id: UUID, question_id: UUID, model: LanguageModel | None = None) -> None:
    """Runs in the worker. No transaction is open while the model thinks."""
    settings = get_settings()
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        asked = session.get(AssistantQuestion, question_id)
        if asked is None or state_of(asked)[0] != "waiting":
            return
        actor = member_of(session, workspace_id, asked.user_id)
        currency = actor.user.preferences.currency
        earlier = [
            Exchange(item.question, item.answer)
            for item in conversation(session, actor, asked.conversation_id)
            if item.status == "answered"
        ][-REMEMBERED:]

    def look_up(call: Call) -> CallResult:
        lookup = next((item for item in LOOKUPS if item.name == call.name), None)
        if lookup is None:
            return CallResult(call.id, "There is no such lookup.", is_error=True)
        try:
            with session_scope() as session:
                # Whatever the model asks for, the database refuses to change anything.
                session.execute(_READ_ONLY)
                bind_workspace(session, workspace_id)
                actor = member_of(session, workspace_id, asked.user_id)
                return CallResult(call.id, lookup(session, actor, call.arguments))
        except LookupFailedError as error:
            return CallResult(call.id, str(error), is_error=True)

    failure: Failure | None = None
    result = answering.Answer()
    try:
        result = answering.answer(
            model or _model(settings),
            [item.tool() for item in LOOKUPS],
            look_up,
            earlier,
            asked.question,
            today=utcnow().date(),
            currency=currency,
        )
    except ModelUnavailableError:
        failure = "unavailable"
    except ModelRejectedError:
        failure = "not_set_up"
    except ModelRefusedError:
        failure = "refused"
    except answering.TooManyStepsError:
        failure = "too_many_steps"
    with session_scope() as session:
        bind_workspace(session, workspace_id)
        saved = session.get(AssistantQuestion, question_id, with_for_update=True)
        # Deleted or answered by another run in the meantime.
        if saved is None or saved.status != "waiting":
            return
        saved.status = "failed" if failure else "answered"
        saved.failure = failure
        saved.answer = result.text
        saved.lookups = [asdict(item) for item in result.lookups]
        saved.unsupported = result.unsupported
        saved.model = settings.assistant_model
        saved.input_tokens = result.input_tokens
        saved.output_tokens = result.output_tokens
        saved.finished_at = utcnow()
    log.info(
        "question_finished",
        failure=failure,
        lookups=[item.name for item in result.lookups],
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
    )


def _model(settings: Settings) -> LanguageModel:
    if not settings.has_assistant:
        raise ModelRejectedError
    return Claude.with_key(settings.assistant_api_key.get_secret_value(), settings.assistant_model)
