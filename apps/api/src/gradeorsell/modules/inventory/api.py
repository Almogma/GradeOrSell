from collections.abc import Sequence
from datetime import date, datetime
from typing import Annotated, Literal, Self, cast
from uuid import UUID

from fastapi import APIRouter, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy.orm import Session

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.core.clock import utcnow
from gradeorsell.core.money import Amount, Currency, Ratio
from gradeorsell.modules.catalog.identity import STANDARD_ARTWORK, CardIdentity, Kind
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.currencies.service import Rates
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.importing.exporting import write_xlsx
from gradeorsell.modules.inspection import photos
from gradeorsell.modules.inventory import service
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.inventory.values import Condition, Grade, GradingCompany
from gradeorsell.modules.pricing import history
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.matching import Likeness
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.pricing.pictures import pictures

router = APIRouter(prefix="/cards", tags=["cards"])

Language = Literal["en", "ja", "zh-Hans", "zh-Hant", "ko", "fr", "de", "it", "es", "pt", "th", "id"]


def _line(max_length: int, min_length: int = 0) -> StringConstraints:
    return StringConstraints(
        strip_whitespace=True, min_length=min_length, max_length=max_length, pattern=r"^[^\n\r\t]*$"
    )


class CardInfo(BaseModel):
    """The exact printing. An empty text means "not specified"."""

    game: str
    kind: Kind = "card"
    set_code: Annotated[str, _line(40)] = ""
    set_name: Annotated[str, _line(160)] = ""
    number: Annotated[str, _line(40)] = ""
    name: Annotated[str, _line(200, min_length=1)]
    language: Language
    rarity: Annotated[str, _line(60)] = ""
    edition: Annotated[str, _line(60)] = ""
    finish: Annotated[str, _line(60)] = ""
    artwork: Annotated[str, _line(60)] = STANDARD_ARTWORK
    detail: Annotated[str, _line(120)] = ""
    is_promo: bool = False
    is_reprint: bool = False

    @model_validator(mode="after")
    def check(self) -> Self:
        if not (self.set_code or self.set_name):
            raise ValueError("a set code or set name is required")
        self.artwork = self.artwork or STANDARD_ARTWORK
        return self

    def identity(self) -> CardIdentity:
        return CardIdentity(**self.model_dump())


class CopyInfo(BaseModel):
    """This physical copy. Null amounts are unknown, not zero."""

    collection_id: UUID
    condition: Condition | None = None
    grading_company: GradingCompany | None = None
    grade: Grade | None = None
    grade_label: Annotated[str, _line(40)] = ""
    certification_number: Annotated[str, _line(40)] = ""
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] = ""
    acquired_on: date | None = None
    price: Amount | None = None
    expenses: Amount | None = None
    currency: Currency | None = None
    source: Annotated[str, _line(160)] = ""

    @model_validator(mode="after")
    def check(self) -> Self:
        if self.grading_company is None:
            if self.grade is not None or self.grade_label or self.certification_number:
                raise ValueError("a grade needs a grading company")
        elif self.condition is not None:
            raise ValueError("a graded card has a grade instead of a condition")
        elif self.grade is None and not self.grade_label:
            raise ValueError("a graded card needs a grade or a label")
        for amount in (self.price, self.expenses):
            if amount is None:
                continue
            if self.currency is None:
                raise ValueError("an amount needs a currency")
        _check_past(self.acquired_on)
        return self

    def details(self) -> service.CopyDetails:
        return service.CopyDetails(**{name: getattr(self, name) for name in CopyInfo.model_fields})


def _check_past(acquired_on: date | None) -> None:
    # One day of slack, because the user can be ahead of UTC.
    if acquired_on and (acquired_on - utcnow().date()).days > 1:
        raise ValueError("the purchase date is in the future")


def _check_sealed(card: CardInfo, copy: CopyInfo) -> None:
    if card.kind == "sealed" and (copy.condition or copy.grading_company):
        raise ValueError("a sealed product has no condition or grade")


class NewCard(BaseModel):
    card: CardInfo
    copy_info: CopyInfo
    quantity: Annotated[int, Field(ge=1, le=100)] = 1

    @model_validator(mode="after")
    def check(self) -> Self:
        _check_sealed(self.card, self.copy_info)
        if self.quantity > 1 and self.copy_info.certification_number:
            raise ValueError("a certification number belongs to one card")
        return self


class CardChange(BaseModel):
    card: CardInfo
    copy_info: CopyInfo

    @model_validator(mode="after")
    def check(self) -> Self:
        _check_sealed(self.card, self.copy_info)
        return self


class Estimate(BaseModel):
    """What the price source thinks an ungraded Near Mint copy is worth. Not a sale."""

    amount: Amount
    currency: str
    """The user's, or the source's when there is no exchange rate."""
    seen_at: datetime


class Movement(BaseModel):
    """How the estimate changed, by the same rule as the changes on the page of the card."""

    days: int
    before: Amount
    """In the currency of the estimate, at today's exchange rate."""
    fraction: Ratio
    """0.1 is 10% more than before."""


class Picture(BaseModel):
    """A product picture at the price source. The browser loads it from there."""

    small_url: str
    large_url: str
    likeness: Likeness
    """Of this printing, of the same one in another language, or of a similar one."""
    similar_url: str
    """Of a similar one, for when the first is missing at the source. Can be empty."""


class CardOut(BaseModel):
    id: UUID
    game_name: str
    collection_name: str
    card: CardInfo
    copy_info: CopyInfo
    estimate: Estimate | None = None
    """Only for ungraded cards and sealed products that match a product with a price."""
    sold_on: date | None = None
    """None while it is here."""
    picture: Picture | None = None
    movement: Movement | None = None
    """Null when no price is known from so long ago. Only in the list of cards."""
    photo_id: UUID | None = None
    """The last photo of its front. Only in the list of cards."""
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(
        cls, copy: OwnedCard, estimate: Estimate | None = None, picture: Picture | None = None
    ) -> "CardOut":
        # Stored rows were checked on the way in, so they are not validated again.
        variant, paid = copy.variant, copy.acquisition
        definition = variant.definition
        card_set = definition.card_set
        return cls.model_construct(
            id=copy.id,
            game_name=card_set.game.name,
            collection_name=copy.collection.name,
            card=CardInfo.model_construct(
                game=card_set.game_slug,
                kind=cast(Kind, definition.kind),
                set_code=card_set.code,
                set_name=card_set.name,
                number=definition.number,
                name=definition.name,
                language=cast(Language, variant.language),
                rarity=variant.rarity,
                edition=variant.edition,
                finish=variant.finish,
                artwork=variant.artwork,
                detail=variant.detail,
                is_promo=variant.is_promo,
                is_reprint=variant.is_reprint,
            ),
            copy_info=CopyInfo.model_construct(
                collection_id=copy.collection_id,
                condition=cast(Condition | None, copy.condition),
                grading_company=cast(GradingCompany | None, copy.grading_company),
                grade=copy.grade,
                grade_label=copy.grade_label,
                certification_number=copy.certification_number,
                notes=copy.notes,
                acquired_on=paid.acquired_on,
                price=paid.price,
                expenses=paid.expenses,
                currency=cast(Currency | None, paid.currency),
                source=paid.source,
            ),
            estimate=estimate if copy.grading_company is None else None,
            sold_on=copy.sold_on,
            picture=picture,
            created_at=copy.created_at,
            updated_at=copy.updated_at,
        )


class CardPage(BaseModel):
    items: list[CardOut]
    total: int


class WhichCards(BaseModel):
    q: Annotated[str, _line(100)] = ""
    collection: UUID | None = None
    game: str | None = None
    language: Language | None = None
    set: Annotated[str | None, Field(max_length=160)] = None
    """The name of a set, or its code where it has no name."""
    rarity: Annotated[str | None, Field(max_length=60)] = None
    artwork: Annotated[str | None, Field(max_length=60)] = None
    state: service.State | None = None
    price: service.PriceState | None = None
    cost: service.CostState | None = None

    def filter(self) -> service.CardFilter:
        return service.CardFilter(
            search=self.q,
            collection_id=self.collection,
            game=self.game,
            language=self.language,
            set_name=self.set,
            rarity=self.rarity,
            artwork=self.artwork,
            state=self.state,
            price=self.price,
            cost=self.cost,
        )


class CardQuery(WhichCards):
    sort: service.SortKey = "added"
    descending: bool = True
    limit: Annotated[int, Field(ge=1, le=100)] = 50
    offset: Annotated[int, Field(ge=0)] = 0


MOST_AT_ONCE = 500
CardIds = Annotated[set[UUID], Field(min_length=1, max_length=MOST_AT_ONCE)]


class MoveCards(BaseModel):
    ids: CardIds
    collection_id: UUID


class SharedValues(BaseModel):
    """What several copies can have in common. A field that is left out stays as it is.

    Null and an empty text take the value away.
    """

    condition: Condition | None = None
    acquired_on: date | None = None
    price: Amount | None = None
    expenses: Amount | None = None
    currency: Currency | None = None
    source: Annotated[str, _line(160)] = ""

    @model_validator(mode="after")
    def check(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("nothing to change")
        _check_past(self.acquired_on)
        return self


class ChangeCards(BaseModel):
    ids: CardIds
    change: SharedValues


class RemoveCards(BaseModel):
    ids: CardIds


@router.get("")
def list_cards(query: Annotated[CardQuery, Query()], actor: CurrentActor, db: Db) -> CardPage:
    cards, total = service.search(
        db,
        actor,
        query.filter(),
        sort=query.sort,
        descending=query.descending,
        limit=query.limit,
        offset=query.offset,
    )
    items = describe(db, actor, cards)
    fronts = photos.newest_fronts(db, actor, [card.id for card in cards])
    for item in items:
        item.photo_id = fronts.get(item.id)
    _add_movements(db, actor, cards, items)
    return CardPage.model_construct(items=items, total=total)


def _add_movements(
    db: Session, actor: Actor, cards: Sequence[OwnedCard], items: Sequence[CardOut]
) -> None:
    matches = pricing.matches(db, actor, [card.variant_id for card in cards])
    products = {key: product for key, (_, product) in matches.items() if product}
    days = service.MOVEMENT_DAYS
    earlier = history.earlier_prices(db, list(products.values()), [days], utcnow())
    rates, wanted = currencies.latest(db), actor.user.preferences.currency
    for card, item in zip(cards, items, strict=True):
        product = products.get(card.variant_id)
        before = earlier.get(product.id, {}).get(days) if product else None
        if not product or not product.amount or before is None or item.estimate is None:
            continue
        converted = rates.convert(before, product.currency or "", wanted)
        item.movement = Movement.model_construct(
            days=days,
            before=before if converted is None else converted,
            fraction=product.amount / before - 1,
        )


class ValueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    value: str
    copies: int


class ValuesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sets: list[ValueOut]
    rarities: list[ValueOut]
    artworks: list[ValueOut]


@router.get("/values")
def list_values(game: str, actor: CurrentActor, db: Db) -> ValuesOut:
    """The sets, rarities and artworks of your cards of one game, to filter by."""
    return ValuesOut.model_validate(service.values_of(db, actor, game))


@router.get("/ids")
def list_ids(query: Annotated[WhichCards, Query()], actor: CurrentActor, db: Db) -> list[UUID]:
    """Of the cards that fit, as many as can be changed at once."""
    return list(service.ids_of(db, actor, query.filter(), MOST_AT_ONCE))


@router.get("/export", response_class=Response)
def export_cards(actor: CurrentActor, db: Db) -> Response:
    """All cards as an XLSX file, one row per copy, that can be imported again."""
    cards = service.list_all(db, actor)
    return Response(
        write_xlsx(cards),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="gradeorsell-cards.xlsx"'},
    )


def describe(db: Session, actor: Actor, cards: Sequence[OwnedCard]) -> list[CardOut]:
    """The cards with everything that the price sources know about them."""
    matches = pricing.matches(db, actor, [card.variant_id for card in cards])
    rates, wanted = currencies.latest(db), actor.user.preferences.currency
    estimates = {
        variant_id: _estimate(product, rates, wanted)
        for variant_id, (_, product) in matches.items()
    }
    found = pictures(db, list({card.variant_id: card.variant for card in cards}.values()), matches)
    shown = {
        variant_id: Picture.model_construct(
            small_url=item.small_url,
            large_url=item.large_url,
            likeness=item.likeness,
            similar_url=item.similar_url,
        )
        for variant_id, item in found.items()
    }
    return [
        CardOut.of(card, estimates.get(card.variant_id), shown.get(card.variant_id))
        for card in cards
    ]


def _estimate(product: PriceProduct | None, rates: Rates, wanted: str) -> Estimate | None:
    if product is None or not product.amount or not product.currency:
        return None
    converted = rates.convert(product.amount, product.currency, wanted)
    return Estimate.model_construct(
        amount=product.amount if converted is None else converted,
        currency=product.currency if converted is None else wanted,
        seen_at=product.seen_at,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def add_cards(body: NewCard, actor: CurrentActor, db: Db) -> list[UUID]:
    """Add one or more identical copies and return their IDs."""
    return service.add(
        db, actor, body.card.identity(), body.copy_info.details(), quantity=body.quantity
    )


@router.post("/move", status_code=status.HTTP_204_NO_CONTENT)
def move_cards(body: MoveCards, actor: CurrentActor, db: Db) -> None:
    service.move(db, actor, body.ids, body.collection_id)


@router.post("/change", status_code=status.HTTP_204_NO_CONTENT)
def change_cards(body: ChangeCards, actor: CurrentActor, db: Db) -> None:
    """All of them, or none."""
    service.change_many(db, actor, body.ids, body.change.model_dump(exclude_unset=True))


@router.post("/remove", status_code=status.HTTP_204_NO_CONTENT)
def remove_cards(body: RemoveCards, actor: CurrentActor, db: Db) -> None:
    service.remove(db, actor, body.ids)


@router.get("/{card_id}")
def get_card(card_id: UUID, actor: CurrentActor, db: Db) -> CardOut:
    return describe(db, actor, [service.get(db, actor, card_id)])[0]


@router.put("/{card_id}")
def change_card(card_id: UUID, body: CardChange, actor: CurrentActor, db: Db) -> CardOut:
    card = service.change(db, actor, card_id, body.card.identity(), body.copy_info.details())
    return describe(db, actor, [card])[0]
