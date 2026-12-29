"""How many copies the grading company has graded, day by day."""

from collections.abc import Sequence
from dataclasses import asdict
from datetime import date
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.modules.graded_sales.models import PopulationDay
from gradeorsell.modules.grading.worth import Graded


def keep(session: Session, workspace_id: UUID, variant_id: UUID, graded: Graded, day: date) -> None:
    values = {"graded": asdict(graded)}
    session.execute(
        insert(PopulationDay)
        .values(workspace_id=workspace_id, variant_id=variant_id, day=day, **values)
        .on_conflict_do_update(index_elements=["workspace_id", "variant_id", "day"], set_=values)
    )


def forget(session: Session, workspace_id: UUID, variant_id: UUID) -> None:
    """The numbers were of another printing."""
    session.execute(
        delete(PopulationDay).where(
            PopulationDay.workspace_id == workspace_id, PopulationDay.variant_id == variant_id
        )
    )


def history(session: Session, workspace_id: UUID, variant_id: UUID) -> Sequence[PopulationDay]:
    return session.scalars(
        select(PopulationDay)
        .where(PopulationDay.workspace_id == workspace_id, PopulationDay.variant_id == variant_id)
        .order_by(PopulationDay.day)
    ).all()


def by_grade(found: PopulationDay) -> list[tuple[str, int]]:
    """The best grade first. What is no number, such as Auth, comes last.

    The oldest days have only the two top grades.
    """
    top = {"10": found.graded["ten"], "9": found.graded["nine"]}
    counts: dict[str, int] = found.graded.get("grades") or top
    return sorted(
        counts.items(),
        key=lambda item: (-float(item[0]) if item[0].replace(".", "").isdigit() else 1, item[0]),
    )
