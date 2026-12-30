from datetime import date, timedelta
from typing import Annotated, Literal, Self
from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy.orm import Session

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.core.clock import utcnow
from gradeorsell.core.money import Amount, Calculated, Currency
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.values import Condition, Grade, GradingCompany
from gradeorsell.modules.pricing import sales
from gradeorsell.modules.pricing.analysis import Doubt, Level
from gradeorsell.modules.pricing.models import Sale
from gradeorsell.modules.pricing.sale_values import Bucket, SaleDetails, Summary

router = APIRouter(prefix="/cards/{card_id}/sales", tags=["sales"])

SaleKind = Literal["completed_sale", "auction_result", "best_offer_confirmed"]


class NewSale(BaseModel):
    """A sale that really happened, at a price that is known."""

    kind: SaleKind = "completed_sale"
    sold_on: date
    amount: Annotated[Amount, Field(gt=0)]
    currency: Currency
    condition: Condition | None = None
    grading_company: GradingCompany | None = None
    grade: Grade | None = None
    marketplace: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] = ""
    url: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=1000, pattern=r"^(https?://\S+)?$")
    ] = ""

    @model_validator(mode="after")
    def check(self) -> Self:
        if self.grading_company is None:
            if self.grade is not None or self.condition is None:
                raise ValueError("a raw card has a condition and no grade")
        elif self.grade is None or self.condition is not None:
            raise ValueError("a graded card has a grade and no condition")
        # One day of slack, because the user can be ahead of UTC.
        if self.sold_on > utcnow().date() + timedelta(days=1):
            raise ValueError("the sale is in the future")
        return self

    def details(self) -> SaleDetails:
        return SaleDetails(
            kind=self.kind,
            sold_on=self.sold_on,
            amount=self.amount,
            bucket=Bucket(self.grading_company, self.grade, self.condition, self.currency),
            marketplace=self.marketplace,
            url=self.url,
        )


class SeveralSales(BaseModel):
    sales: Annotated[list[NewSale], Field(min_length=1, max_length=20)]


class ConfidenceOut(BaseModel):
    """How far a value can be trusted. See docs/MARKET_ANALYSIS.md."""

    model_config = ConfigDict(from_attributes=True)

    level: Level
    doubts: list[Doubt]


class SaleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: SaleKind
    sold_on: date
    amount: Amount
    currency: Currency
    condition: Condition | None
    grading_company: GradingCompany | None
    grade: Grade | None
    marketplace: str
    url: str
    provider: str
    """The source that it was collected from, or empty when a person recorded it."""
    is_unusual: bool
    """Far away from the others of the same grade. It still counts."""

    @classmethod
    def of(cls, sale: Sale, unusual: set[UUID]) -> "SaleOut":
        shown = {name: getattr(sale, name) for name in cls.model_fields if name != "is_unusual"}
        return cls(is_unusual=sale.id in unusual, **shown)


class SaleSummary(BaseModel):
    grading_company: GradingCompany | None
    grade: Grade | None
    condition: Condition | None
    currency: Currency
    value: Calculated | None
    """The median, or null with fewer than three sales in the last year."""
    average: Calculated | None
    """Of the same sales as the value, which the calculations use."""
    recent: int
    days: int
    """The value rests on this many sales of this many last days: 90 where they are enough."""
    low: Calculated
    high: Calculated
    newest: date
    last_quarter: int
    """Recorded sales of the last 90 days. The market can have had more."""
    confidence: ConfidenceOut | None

    @classmethod
    def of(cls, summary: Summary) -> "SaleSummary":
        return cls.model_validate(vars(summary) | vars(summary.bucket))


class SalesOut(BaseModel):
    """Sales of exactly this printing."""

    items: list[SaleOut]
    summaries: list[SaleSummary]


def _sales(db: Session, actor: Actor, variant_id: UUID) -> SalesOut:
    today = utcnow().date()
    found = sales.of_printing(db, actor, variant_id)
    unusual = sales.unusual(found)
    return SalesOut(
        items=[SaleOut.of(sale, unusual) for sale in found],
        summaries=[SaleSummary.of(item) for item in sales.summaries(db, actor, variant_id, today)],
    )


@router.get("")
def list_sales(card_id: UUID, actor: CurrentActor, db: Db) -> SalesOut:
    return _sales(db, actor, inventory.get(db, actor, card_id).variant_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def record_sale(card_id: UUID, body: NewSale, actor: CurrentActor, db: Db) -> SalesOut:
    variant = inventory.get(db, actor, card_id).variant
    sales.record(db, actor, variant, body.details())
    return _sales(db, actor, variant.id)


@router.post("/several", status_code=status.HTTP_201_CREATED)
def record_several(card_id: UUID, body: SeveralSales, actor: CurrentActor, db: Db) -> SalesOut:
    """All of them, or none if one was recorded before."""
    variant = inventory.get(db, actor, card_id).variant
    for sale in body.sales:
        sales.record(db, actor, variant, sale.details())
    return _sales(db, actor, variant.id)


@router.delete("/{sale_id}")
def remove_sale(card_id: UUID, sale_id: UUID, actor: CurrentActor, db: Db) -> SalesOut:
    variant_id = inventory.get(db, actor, card_id).variant_id
    sales.remove(db, actor, variant_id, sale_id)
    return _sales(db, actor, variant_id)
