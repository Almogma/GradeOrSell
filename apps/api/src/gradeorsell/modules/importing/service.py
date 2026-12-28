"""Uploads, their preview, and saving or undoing them."""

import hashlib
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import PurePath
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import one_of
from gradeorsell.core.errors import AppError, NotFoundError
from gradeorsell.core.ids import uuid7
from gradeorsell.core.money import Currency
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.catalog.models import CardDefinition, CardSet, CardVariant
from gradeorsell.modules.catalog.service import find_names, resolve_variants
from gradeorsell.modules.collections import service as collections
from gradeorsell.modules.collections.models import Collection
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.importing.interpreting import (
    ImportPlan,
    copy_key,
    find_header,
    guess_plan,
    read_row,
)
from gradeorsell.modules.importing.models import ImportJob, ImportRow
from gradeorsell.modules.importing.planning import Change, Existing, PlannedRow, plan_rows
from gradeorsell.modules.importing.reading import read_lines
from gradeorsell.modules.importing.updating import (
    CopyValues,
    changed_names,
    fingerprint,
    give_back,
)
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.models import CardAcquisition, OwnedCard, ever_held_by, held_by
from gradeorsell.modules.pricing import service as pricing

_VALUES = (
    OwnedCard.condition,
    CardAcquisition.acquired_on,
    CardAcquisition.price,
    CardAcquisition.expenses,
    CardAcquisition.currency,
    CardAcquisition.source,
    OwnedCard.notes,
)


class ImportFinishedError(AppError):
    status = 409
    code = "import_finished"
    message = "This import was already saved or undone."


class ImportChangedError(AppError):
    status = 409
    code = "import_changed"
    message = "The result of this import changed since the preview. Check it again."


@dataclass(frozen=True)
class Preview:
    rows: list[PlannedRow]
    cells: dict[int, list[str]]
    collections: list[str]

    @property
    def copies(self) -> int:
        return sum(row.add for row in self.rows)

    @property
    def changes(self) -> list[Change]:
        return [row.change for row in self.rows if row.change]

    @property
    def fingerprint(self) -> str:
        return fingerprint((item.copy_id, item.before, item.after) for item in self.changes)

    @property
    def counts(self) -> dict[str, Any]:
        return {
            "added": self.copies,
            "changed": len(self.changes),
            "differ": sum(row.differs for row in self.rows),
            "other_card": sum(row.is_other_card for row in self.rows),
            "present": sum(row.present for row in self.rows),
            "in_other_list": sum(row.in_other_list for row in self.rows),
            "rows": dict(Counter(row.status for row in self.rows)),
        }


def upload(
    session: Session, actor: Actor, *, filename: str, content: bytes, currency: Currency
) -> ImportJob:
    """Keep the file's rows as they are and guess how to read them. Adds no cards yet."""
    actor.require_editor()
    lines = read_lines(content)
    header = find_header(lines)
    columns = lines[header]
    rows = {number: cells for number, cells in lines.items() if number > header}
    filename = PurePath(filename.replace("\\", "/")).name[-255:] or "import"
    title = PurePath(filename).stem[:120].strip() or "import"
    # Only one upload waits at a time, so that abandoned ones do not pile up.
    session.execute(
        delete(ImportJob).where(
            ImportJob.workspace_id == actor.workspace_id, ImportJob.status == "draft"
        )
    )
    job = ImportJob(
        id=uuid7(),
        workspace_id=actor.workspace_id,
        filename=filename,
        checksum=hashlib.sha256(content).hexdigest(),
        columns=columns,
        plan=guess_plan(columns, list(rows.values()), currency, title).model_dump(mode="json"),
    )
    session.add(job)
    session.flush()
    if rows:
        session.execute(
            insert(ImportRow),
            [
                {
                    "id": uuid7(),
                    "workspace_id": actor.workspace_id,
                    "job_id": job.id,
                    "position": number,
                    "cells": cells,
                }
                for number, cells in rows.items()
            ],
        )
    return job


def list_all(session: Session, actor: Actor) -> Sequence[ImportJob]:
    return session.scalars(
        select(ImportJob)
        .where(ImportJob.workspace_id == actor.workspace_id)
        .order_by(ImportJob.created_at.desc())
        .limit(50)
    ).all()


def get(session: Session, actor: Actor, job_id: UUID) -> ImportJob:
    job = session.scalar(
        select(ImportJob).where(
            ImportJob.id == job_id, ImportJob.workspace_id == actor.workspace_id
        )
    )
    if job is None:
        raise NotFoundError
    return job


def get_draft(session: Session, actor: Actor, job_id: UUID) -> ImportJob:
    actor.require_editor()
    job = get(session, actor, job_id)
    if job.status != "draft":
        raise ImportFinishedError
    return job


def finished_rows(
    session: Session, actor: Actor, job_id: UUID, status: str, *, limit: int, offset: int
) -> Sequence[ImportRow]:
    job = get(session, actor, job_id)
    return session.scalars(
        select(ImportRow)
        .where(ImportRow.job_id == job.id, ImportRow.outcome["status"].astext == status)
        .order_by(ImportRow.position)
        .limit(limit)
        .offset(offset)
    ).all()


def discard(session: Session, actor: Actor, job_id: UUID) -> None:
    session.delete(get_draft(session, actor, job_id))


def set_plan(session: Session, actor: Actor, job_id: UUID, plan: ImportPlan) -> ImportJob:
    job = get_draft(session, actor, job_id)
    job.plan = plan.model_dump(mode="json")
    return job


def earlier_import(session: Session, job: ImportJob) -> ImportJob | None:
    """The last time that exactly this file was imported."""
    return session.scalar(
        select(ImportJob)
        .where(
            ImportJob.workspace_id == job.workspace_id,
            ImportJob.checksum == job.checksum,
            ImportJob.status == "committed",
            ImportJob.id != job.id,
        )
        .order_by(ImportJob.committed_at.desc())
        .limit(1)
    )


def preview(session: Session, actor: Actor, job: ImportJob) -> Preview:
    """What saving would do now. Always worked out again, because the collection changes."""
    plan = ImportPlan.model_validate(job.plan)
    cells = {
        row[0]: row[1]
        for row in session.execute(
            select(ImportRow.position, ImportRow.cells)
            .where(ImportRow.job_id == job.id)
            .order_by(ImportRow.position)
        )
    }
    items = [read_row(row, plan, line).item for line, row in cells.items()]
    names = find_names(session, [item.card for item in items if item])
    rows = plan_rows(cells, plan, _existing(session, actor), names)
    lists = dict.fromkeys(item.collection for item in items if item)
    return Preview(rows, cells, list(lists))


def _existing(session: Session, actor: Actor) -> Iterable[Existing]:
    copies = session.execute(
        select(
            CardSet.game_slug,
            CardSet.identity_key,
            CardDefinition.identity_key,
            CardVariant.identity_key,
            OwnedCard.grading_company,
            OwnedCard.grade,
            OwnedCard.grade_label,
            OwnedCard.certification_number,
            OwnedCard.import_key,
            OwnedCard.id,
            OwnedCard.sold_on,
            *_VALUES,
        )
        .join(OwnedCard.variant)
        .join(CardVariant.definition)
        .join(CardDefinition.card_set)
        .join(OwnedCard.acquisition)
        # A sold copy is still in the old file, and must not come back with it.
        .where(ever_held_by(actor.workspace_id))
    )
    for copy in copies:
        company, certification = copy.grading_company, copy.certification_number
        yield Existing(
            key=copy_key(*copy[:8]),
            import_key=copy.import_key,
            certification=(company, certification) if company and certification else None,
            id=copy.id,
            values=CopyValues.model_construct(
                **{column.key: getattr(copy, column.key) for column in _VALUES}
            ),
            is_sold=copy.sold_on is not None,
        )


def commit(
    session: Session, actor: Actor, job_id: UUID, *, expected_copies: int, expected_changes: str
) -> ImportJob:
    """Add and change copies, all or none. Refused if it would differ from what was shown."""
    inventory.start_change(session, actor)
    job = get_draft(session, actor, job_id)
    result = preview(session, actor, job)
    if (result.copies, result.fingerprint) != (expected_copies, expected_changes):
        raise ImportChangedError
    inventory.require_room(session, actor, result.copies)
    now = utcnow()
    adding = [(row, row.reading.item) for row in result.rows if row.add and row.reading.item]
    variants = resolve_variants(session, actor, [item.card for _, item in adding])
    lists, created = _find_collections(session, actor, [item.collection for _, item in adding])
    row_ids = {
        row[0]: row[1]
        for row in session.execute(
            select(ImportRow.position, ImportRow.id).where(ImportRow.job_id == job.id)
        )
    }
    copies, acquisitions = [], []
    for row, item in adding:
        for _ in range(row.add):
            copy_id = uuid7()
            copies.append(
                {
                    "id": copy_id,
                    "workspace_id": actor.workspace_id,
                    "collection_id": lists[item.collection.casefold()],
                    "variant_id": variants[item.card],
                    "condition": item.condition,
                    "grading_company": item.grading_company,
                    "grade": item.grade,
                    "grade_label": item.grade_label,
                    "certification_number": item.certification_number,
                    "notes": item.notes,
                    "import_row_id": row_ids[row.line],
                    "import_key": item.key,
                    # Equal until someone edits the copy. Undoing relies on it.
                    "created_at": now,
                    "updated_at": now,
                }
            )
            acquisitions.append(
                {
                    "owned_card_id": copy_id,
                    "workspace_id": actor.workspace_id,
                    "acquired_on": item.acquired_on,
                    "price": item.price,
                    "expenses": item.expenses,
                    "currency": item.currency,
                    "source": item.source,
                }
            )
    if copies:
        session.execute(insert(OwnedCard), copies)
        session.execute(insert(CardAcquisition), acquisitions)
        session.execute(select(func.refresh_card_statistics()))
        pricing.match_cards(session, actor.workspace_id, only_new=True)
    if result.changes:
        inventory.change_each(
            session,
            actor,
            {item.copy_id: changed_names(item.before, item.after) for item in result.changes},
        )
    session.execute(
        update(ImportRow),
        [
            {
                "id": row_ids[row.line],
                "outcome": {
                    "status": row.status,
                    "added": row.add,
                    "present": row.present,
                    "in_other_list": row.in_other_list,
                    "issues": row.issues,
                }
                | _change_outcome(row.change),
            }
            for row in result.rows
        ],
    )
    job.status, job.committed_at = "committed", now
    job.report = {
        **result.counts,
        "collections_created": [str(collection_id) for collection_id in created],
    }
    _audit(session, actor, "import.committed", job)
    return job


def _change_outcome(change: Change | None) -> dict[str, Any]:
    """Kept with the row, so that the import can be undone."""
    if change is None:
        return {}
    return {
        "copy_id": str(change.copy_id),
        "before": change.before.model_dump(mode="json"),
        "after": change.after.model_dump(mode="json"),
    }


def _find_collections(
    session: Session, actor: Actor, names: Iterable[str]
) -> tuple[dict[str, UUID], list[UUID]]:
    found = {item.name.casefold(): item.id for item in collections.list_all(session, actor)}
    created = []
    for name in dict.fromkeys(names):
        if name.casefold() not in found:
            collection = collections.create(session, actor, name=name, description="")
            found[name.casefold()] = collection.id
            created.append(collection.id)
    return found, created


def undo(session: Session, actor: Actor, job_id: UUID) -> ImportJob:
    """Remove what the import added and take back what it changed.

    What someone has changed since stays.
    """
    inventory.start_change(session, actor)
    job = get(session, actor, job_id)
    if job.status != "committed" or job.report is None:
        raise ImportFinishedError
    restored, left = _take_back_changes(session, actor, job)
    added = OwnedCard.import_row_id.in_(select(ImportRow.id).where(ImportRow.job_id == job.id))
    removed = session.execute(
        delete(OwnedCard)
        .where(added, OwnedCard.updated_at == OwnedCard.created_at)
        .returning(OwnedCard.id)
        .execution_options(synchronize_session=False)
    ).all()
    kept = session.scalars(select(func.count()).select_from(OwnedCard).where(added)).one()
    inventory.forget_unused_catalog(session, actor)
    in_use = select(OwnedCard.id).where(OwnedCard.collection_id == Collection.id).exists()
    session.execute(
        delete(Collection)
        .where(
            Collection.id.in_([UUID(value) for value in job.report["collections_created"]]),
            Collection.workspace_id == actor.workspace_id,
            ~in_use,
        )
        .execution_options(synchronize_session=False)
    )
    job.status = "undone"
    job.report = {**job.report, "removed": len(removed), "kept": kept + left}
    if restored or left:
        job.report["restored"] = restored
    _audit(session, actor, "import.undone", job)
    return job


def _take_back_changes(session: Session, actor: Actor, job: ImportJob) -> tuple[int, int]:
    """How many copies are again as they were, and how many are not entirely."""
    outcomes = session.scalars(
        select(ImportRow.outcome).where(
            ImportRow.job_id == job.id, ImportRow.outcome["status"].astext == "changed"
        )
    ).all()
    changes = {
        UUID(outcome["copy_id"]): (
            CopyValues.model_validate(outcome["before"]),
            CopyValues.model_validate(outcome["after"]),
        )
        for outcome in outcomes
        if outcome
    }
    if not changes:
        return 0, 0
    # A copy that was sold or removed since has nothing to take back.
    present = session.execute(
        select(OwnedCard.id, *_VALUES)
        .join(OwnedCard.acquisition)
        .where(held_by(actor.workspace_id), one_of(OwnedCard.id, set(changes)))
    ).all()
    values, restored = {}, 0
    for copy in present:
        before, after = changes[copy.id]
        now = CopyValues.model_validate(copy)
        result = give_back(now, before, after)
        restored += result == before
        if result != now:
            values[copy.id] = changed_names(now, result)
    if values:
        inventory.change_each(session, actor, values)
    return restored, len(present) - restored


def _audit(session: Session, actor: Actor, action: str, job: ImportJob) -> None:
    audit.record(
        session,
        action,
        actor_user_id=actor.user.id,
        subject_type="import",
        subject_id=job.id,
        details=job.report,
    )
