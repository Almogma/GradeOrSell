from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Response, status
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    model_validator,
)

from gradeorsell.api_deps import CurrentActor, Db, RedisClient
from gradeorsell.core.rate_limit import Limit, enforce
from gradeorsell.core.storage import ObjectStorage, get_storage
from gradeorsell.modules.inspection import service
from gradeorsell.modules.inspection.models import AssessedSide, ConditionAssessment
from gradeorsell.modules.inventory.api import CardOut

router = APIRouter(tags=["inspection"])
PHOTOS_PER_USER = Limit("photos-user", 2000, 3600)
"""More than anybody scans by hand."""
Storage = Annotated[ObjectStorage, Depends(get_storage)]

CardSide = Literal["front", "back"]
Edge = Literal["top", "right", "bottom", "left"]
Observation = Literal["clean", "minor", "major"]
# A measurement, not money, so a JSON number is the natural form.
Millimetres = Annotated[
    Decimal, Field(ge=0, le=20), PlainSerializer(float, return_type=float, when_used="json")
]
Fraction = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Pixels = Annotated[float, Field(ge=-20_000, le=20_000, allow_inf_nan=False)]


class ImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    side: CardSide
    width: int
    height: int
    created_at: datetime


class BordersMm(BaseModel):
    top: Millimetres
    right: Millimetres
    bottom: Millimetres
    left: Millimetres


class PhotoFinding(BaseModel):
    check: Annotated[str, StringConstraints(max_length=20)]
    level: Literal["good", "warn", "bad"]


class LightSpot(BaseModel):
    """Millimetres along the edge from its top or left end."""

    edge: Edge
    start: Annotated[float, Field(ge=0, le=100)]
    length: Annotated[float, Field(ge=0, le=100)]


class OutlinePoint(BaseModel):
    """A corner of the card in photo pixels."""

    x: Pixels
    y: Pixels


class Evidence(BaseModel):
    """How a result came about, so that it can be repeated or questioned later."""

    outline: Annotated[list[OutlinePoint], Field(min_length=4, max_length=4)]
    outline_confidence: Fraction | None
    """Null when a person placed the outline."""
    border_errors: BordersMm | None
    moved_borders: Annotated[list[Edge], Field(max_length=4)] = []
    """The borders that a person placed."""
    photo: Annotated[list[PhotoFinding], Field(max_length=12)] = []
    light_spots: Annotated[list[LightSpot], Field(max_length=200)] = []
    unchecked_edges: Annotated[list[Edge], Field(max_length=4)] = []


class SideBase(BaseModel):
    side: CardSide
    card_format: Literal["standard", "small"]
    borders: BordersMm | None
    evidence: Evidence


class NewSide(SideBase):
    image_id: UUID

    @model_validator(mode="after")
    def check(self) -> Self:
        if (self.borders is None) != (self.evidence.border_errors is None):
            raise ValueError("borders and their errors belong together")
        return self


class SideOut(SideBase):
    image_id: UUID | None

    @classmethod
    def of(cls, side: AssessedSide) -> "SideOut":
        borders = (side.border_top, side.border_right, side.border_bottom, side.border_left)
        return cls.model_validate(
            {
                "side": side.side,
                "card_format": side.card_format,
                "borders": None
                if None in borders
                else dict(zip(("top", "right", "bottom", "left"), borders, strict=True)),
                "evidence": side.evidence,
                "image_id": side.image_id,
            }
        )


class AssessmentBase(BaseModel):
    method: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,40}$")]
    corners: Observation | None = None
    edges: Observation | None = None
    surface: Observation | None = None
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


class NewAssessment(AssessmentBase):
    sides: Annotated[list[NewSide], Field(min_length=1, max_length=2)]

    @model_validator(mode="after")
    def check(self) -> Self:
        if len({side.side for side in self.sides}) != len(self.sides):
            raise ValueError("each side can be given once")
        return self

    def findings(self) -> service.Findings:
        return service.Findings(
            method=self.method,
            corners=self.corners,
            edges=self.edges,
            surface=self.surface,
            notes=self.notes,
            sides=[
                service.SideFindings(
                    side=side.side,
                    image_id=side.image_id,
                    card_format=side.card_format,
                    borders=service.Borders(**dict(side.borders)) if side.borders else None,
                    evidence=side.evidence.model_dump(mode="json"),
                )
                for side in self.sides
            ],
        )


class AssessmentOut(AssessmentBase):
    id: UUID
    created_at: datetime
    sides: list[SideOut]

    @classmethod
    def of(cls, found: ConditionAssessment) -> "AssessmentOut":
        return cls(
            id=found.id,
            created_at=found.created_at,
            method=found.method,
            corners=found.corners,
            edges=found.edges,
            surface=found.surface,
            notes=found.notes,
            sides=[SideOut.of(side) for side in found.sides],
        )


class OutcomeOut(BaseModel):
    """What was found on a copy, and the copy as it is now, with its official grade."""

    card: CardOut
    assessment: AssessmentOut


@router.post("/cards/{card_id}/images/{side}", status_code=status.HTTP_201_CREATED)
def add_image(
    card_id: UUID,
    side: CardSide,
    content: Annotated[bytes, Body(media_type="image/jpeg")],
    actor: CurrentActor,
    db: Db,
    redis: RedisClient,
    storage: Storage,
) -> ImageOut:
    """Add a JPEG photo. Location and other hidden details are removed from it."""
    enforce(redis, PHOTOS_PER_USER, str(actor.user.id))
    return ImageOut.model_validate(service.add_image(db, storage, actor, card_id, side, content))


@router.get("/cards/{card_id}/images")
def list_images(card_id: UUID, actor: CurrentActor, db: Db) -> list[ImageOut]:
    return [ImageOut.model_validate(image) for image in service.list_images(db, actor, card_id)]


@router.get(
    "/card-images/{image_id}",
    response_class=Response,
    responses={200: {"content": {"image/jpeg": {}}}},
)
def read_image(
    image_id: UUID, actor: CurrentActor, db: Db, storage: Storage, small: bool = False
) -> Response:
    return Response(
        service.read_image(db, storage, actor, image_id, small=small),
        media_type="image/jpeg",
        # The content behind an ID never changes. "private" keeps it out of shared caches.
        headers={"Cache-Control": "private, max-age=86400, immutable"},
    )


@router.delete("/card-images/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_image(image_id: UUID, actor: CurrentActor, db: Db) -> None:
    service.delete_image(db, actor, image_id)


@router.post("/cards/{card_id}/assessments", status_code=status.HTTP_201_CREATED)
def assess(card_id: UUID, body: NewAssessment, actor: CurrentActor, db: Db) -> UUID:
    """Record an assessment. It never changes the card's own condition."""
    return service.assess(db, actor, card_id, body.findings())


@router.get("/cards/{card_id}/assessments")
def list_assessments(card_id: UUID, actor: CurrentActor, db: Db) -> list[AssessmentOut]:
    """Newest first."""
    return [AssessmentOut.of(found) for found in service.list_assessments(db, actor, card_id)]


@router.get("/assessments/outcomes")
def list_outcomes(actor: CurrentActor, db: Db) -> list[OutcomeOut]:
    """The last assessment of every copy that has been graded since."""
    return [
        OutcomeOut.model_construct(card=CardOut.of(card), assessment=AssessmentOut.of(found))
        for card, found in service.list_outcomes(db, actor)
    ]


@router.delete("/assessments/{assessment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_assessment(assessment_id: UUID, actor: CurrentActor, db: Db) -> None:
    service.delete_assessment(db, actor, assessment_id)
