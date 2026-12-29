"""Keep photos and assessments of a user's physical cards."""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from itertools import groupby
from typing import Any, Literal, cast
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session, selectinload

from gradeorsell.core.db import bind_workspace, one_of, session_scope
from gradeorsell.core.errors import AppError, NotFoundError
from gradeorsell.core.ids import uuid7
from gradeorsell.core.storage import ObjectStorage
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inspection.images import clean_photo, thumbnail
from gradeorsell.modules.inspection.models import AssessedSide, CardImage, ConditionAssessment
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.plans import service as plans

MAX_PHOTOS_PER_CARD = 60
KEPT_FREE_BYTES = 2_000_000_000
"""The database and the backups are on the same disk, and one user must not fill it for all."""
# Longer than any upload takes, so a file is never removed before its row is committed.
UNCLAIMED_AFTER = timedelta(days=1)


class StorageFullError(AppError):
    status = 507
    code = "storage_full"
    message = "The server has no room for more photos."


class NotAssessableError(AppError):
    status = 409
    code = "not_assessable"
    message = "Only ungraded single cards can be assessed."


class TooManyPhotosError(AppError):
    status = 409
    code = "too_many_photos"
    message = "This card has the maximum number of photos."


@dataclass(frozen=True)
class Borders:
    top: Decimal
    right: Decimal
    bottom: Decimal
    left: Decimal


@dataclass(frozen=True)
class SideFindings:
    side: str
    image_id: UUID
    card_format: str
    borders: Borders | None
    evidence: dict[str, Any]


@dataclass(frozen=True)
class Findings:
    method: str
    corners: str | None
    edges: str | None
    surface: str | None
    notes: str
    sides: Sequence[SideFindings]


def add_image(
    session: Session,
    storage: ObjectStorage,
    actor: Actor,
    card_id: UUID,
    side: str,
    content: bytes,
) -> CardImage:
    plans.require_feature(session, actor, "photos")
    plan = plans.plan_of(session, actor.workspace_id)
    inventory.start_change(session, actor)
    inventory.get(session, actor, card_id)
    count = session.scalar(
        select(func.count()).where(
            CardImage.owned_card_id == card_id, CardImage.workspace_id == actor.workspace_id
        )
    )
    if (count or 0) >= MAX_PHOTOS_PER_CARD:
        raise TooManyPhotosError
    free = storage.free_bytes()
    if free is not None and free < KEPT_FREE_BYTES:
        raise StorageFullError
    photo = clean_photo(content)
    if (megabytes := plan.most_photo_megabytes) is not None:
        wanted = photo_bytes(session, actor) + len(photo.content)
        plans.require_room(megabytes * plans.MEGABYTE, wanted)
    image_id = uuid7()
    image = CardImage(
        id=image_id,
        workspace_id=actor.workspace_id,
        owned_card_id=card_id,
        side=side,
        storage_key=f"{actor.workspace_id}/{image_id}.jpg",
        sha256=sha256(photo.content).hexdigest(),
        byte_size=len(photo.content),
        width=photo.width,
        height=photo.height,
    )
    session.add(image)
    session.flush()
    # Last, so that a refused row leaves no file. A failed commit leaves one, and
    # remove_unclaimed_files finds it.
    storage.put(image.storage_key, photo.content)
    return image


def photo_bytes(session: Session, actor: Actor) -> int:
    mine = CardImage.workspace_id == actor.workspace_id
    return int(session.scalar(select(func.sum(CardImage.byte_size)).where(mine)) or 0)


def list_images(session: Session, actor: Actor, card_id: UUID) -> Sequence[CardImage]:
    inventory.get(session, actor, card_id)
    return session.scalars(
        select(CardImage)
        .where(CardImage.owned_card_id == card_id, CardImage.workspace_id == actor.workspace_id)
        .order_by(CardImage.id.desc())
    ).all()


def get_image(session: Session, actor: Actor, image_id: UUID) -> CardImage:
    image = session.scalar(
        select(CardImage).where(
            CardImage.id == image_id, CardImage.workspace_id == actor.workspace_id
        )
    )
    if image is None:
        raise NotFoundError
    return image


def read_image(
    session: Session, storage: ObjectStorage, actor: Actor, image_id: UUID, *, small: bool
) -> bytes:
    content = storage.get(get_image(session, actor, image_id).storage_key)
    if content is None:
        raise NotFoundError
    return thumbnail(content) if small else content


def delete_image(session: Session, actor: Actor, image_id: UUID) -> None:
    """The file goes with the next clean-up, once this change can no longer be undone."""
    actor.require_editor()
    image = get_image(session, actor, image_id)
    session.delete(image)
    _audit(session, actor, "card_image.deleted", image.owned_card_id, {"image_id": str(image_id)})


def assess(session: Session, actor: Actor, card_id: UUID, findings: Findings) -> UUID:
    """Record what was found. The copy's own condition stays the owner's decision."""
    inventory.start_change(session, actor)
    card = inventory.get(session, actor, card_id)
    if card.variant.definition.kind == "sealed" or card.grading_company is not None:
        raise NotAssessableError
    for found in findings.sides:
        image = get_image(session, actor, found.image_id)
        if image.owned_card_id != card_id or image.side != found.side:
            raise NotFoundError
    assessment = ConditionAssessment(
        id=uuid7(),
        workspace_id=actor.workspace_id,
        owned_card_id=card_id,
        method=findings.method,
        corners=findings.corners,
        edges=findings.edges,
        surface=findings.surface,
        notes=findings.notes,
        sides=[
            AssessedSide(
                workspace_id=actor.workspace_id,
                side=found.side,
                image_id=found.image_id,
                card_format=found.card_format,
                border_top=found.borders and found.borders.top,
                border_right=found.borders and found.borders.right,
                border_bottom=found.borders and found.borders.bottom,
                border_left=found.borders and found.borders.left,
                evidence=found.evidence,
            )
            for found in findings.sides
        ],
    )
    session.add(assessment)
    session.flush()
    _audit(session, actor, "card.assessed", card_id, {"assessment_id": str(assessment.id)})
    return assessment.id


def list_assessments(
    session: Session, actor: Actor, card_id: UUID
) -> Sequence[ConditionAssessment]:
    inventory.get(session, actor, card_id)
    return session.scalars(
        select(ConditionAssessment)
        .options(selectinload(ConditionAssessment.sides))
        .where(
            ConditionAssessment.owned_card_id == card_id,
            ConditionAssessment.workspace_id == actor.workspace_id,
        )
        .order_by(ConditionAssessment.id.desc())
    ).all()


@dataclass(frozen=True)
class Examination:
    """How thoroughly a copy was looked at, and the worst that its owner saw."""

    checked: int
    """Of the five things to check: corners, edges, surface, and the centering of each side."""
    has_major_defect: bool
    flaws: Mapping[str, Literal["minor", "major"]] = field(default_factory=dict)
    """By where the owner saw one: corners, edges or surface."""


THINGS_TO_CHECK = 5


def last_examinations(
    session: Session, actor: Actor, card_ids: Collection[UUID]
) -> dict[UUID, Examination]:
    """From the last assessment of each copy that has one."""
    assessments = session.scalars(
        select(ConditionAssessment)
        .options(selectinload(ConditionAssessment.sides))
        .where(
            ConditionAssessment.workspace_id == actor.workspace_id,
            one_of(ConditionAssessment.owned_card_id, card_ids),
        )
        .ext(distinct_on(ConditionAssessment.owned_card_id))
        .order_by(ConditionAssessment.owned_card_id, ConditionAssessment.id.desc())
    )
    found = {}
    for item in assessments:
        seen = [value for value in (item.corners, item.edges, item.surface) if value is not None]
        measured = sum(side.border_top is not None for side in item.sides)
        flaws = {
            where: cast(Literal["minor", "major"], value)
            for where in ("corners", "edges", "surface")
            if (value := getattr(item, where)) in ("minor", "major")
        }
        found[item.owned_card_id] = Examination(len(seen) + measured, "major" in seen, flaws)
    return found


def list_outcomes(
    session: Session, actor: Actor
) -> Sequence[tuple[OwnedCard, ConditionAssessment]]:
    """Copies that were graded after they were assessed, with their last assessment.

    Only ungraded copies can be assessed, so every assessment of a copy that now has a
    grade was made before the grade was known here.
    """
    assessments = session.scalars(
        select(ConditionAssessment)
        .join(OwnedCard, OwnedCard.id == ConditionAssessment.owned_card_id)
        .options(selectinload(ConditionAssessment.sides))
        .where(
            ConditionAssessment.workspace_id == actor.workspace_id,
            OwnedCard.grading_company.is_not(None),
        )
        .ext(distinct_on(ConditionAssessment.owned_card_id))
        .order_by(ConditionAssessment.owned_card_id, ConditionAssessment.id.desc())
    ).all()
    newest_first = sorted(assessments, key=lambda found: found.id, reverse=True)
    cards = inventory.get_many(session, actor, [found.owned_card_id for found in newest_first])
    return list(zip(cards, newest_first, strict=True))


def delete_assessment(session: Session, actor: Actor, assessment_id: UUID) -> None:
    actor.require_editor()
    assessment = session.scalar(
        select(ConditionAssessment).where(
            ConditionAssessment.id == assessment_id,
            ConditionAssessment.workspace_id == actor.workspace_id,
        )
    )
    if assessment is None:
        raise NotFoundError
    session.delete(assessment)
    _audit(
        session,
        actor,
        "card_assessment.deleted",
        assessment.owned_card_id,
        {"assessment_id": str(assessment_id)},
    )


def remove_unclaimed_files(storage: ObjectStorage, now: datetime) -> int:
    """Delete files whose row is gone, or was never committed."""
    old = [found.key for found in storage.list() if found.modified_at < now - UNCLAIMED_AFTER]
    removed = 0
    for workspace, group in groupby(sorted(old), key=lambda key: key.partition("/")[0]):
        keys = set(group)
        # One workspace at a time, because row-level security shows only one.
        with session_scope() as session:
            bind_workspace(session, UUID(workspace))
            claimed = set(
                session.scalars(
                    select(CardImage.storage_key).where(CardImage.storage_key.in_(keys))
                )
            )
        for key in keys - claimed:
            storage.delete(key)
            removed += 1
    return removed


def _audit(
    session: Session, actor: Actor, action: str, card_id: UUID, details: dict[str, Any]
) -> None:
    audit.record(
        session,
        action,
        actor_user_id=actor.user.id,
        subject_type="card",
        subject_id=card_id,
        details=details,
    )
