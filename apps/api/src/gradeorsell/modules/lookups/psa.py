"""PSA's official answer about one certification number. The key is free."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

from gradeorsell.core.config import Settings
from gradeorsell.modules.marketplaces.client import PoliteClient

KEY = "psa"
NAME = "PSA"
SETTINGS_NEEDED = ("GOS_PSA_TOKEN",)
CALLS_PER_DAY = 100


@dataclass(frozen=True)
class Certificate:
    number: str
    subject: str
    set_name: str
    card_number: str
    variety: str
    year: str
    grade: Decimal | None
    """None for a card that is only authentic."""
    grade_text: str
    population: int | None
    """How many of this printing PSA gave this grade. Not how many still exist."""
    population_higher: int | None


def certificate(
    settings: Settings, number: str, client: PoliteClient | None = None
) -> Certificate | None:
    """None when PSA knows no such number."""
    headers = {"Authorization": f"bearer {settings.psa_token.get_secret_value()}"}
    with client or PoliteClient("https://api.psacard.com", pause=0, attempts=2) as opened:
        answer = opened.json(f"/publicapi/cert/GetByCertNumber/{number}", headers=headers)
    return parse(answer)


def parse(answer: dict[str, Any]) -> Certificate | None:
    found = answer.get("PSACert")
    if not answer.get("IsValidRequest") or not found or not found.get("CertNumber"):
        return None

    def words(field: str) -> str:
        return str(found.get(field) or "").strip()

    # Such as "GEM MT 10". Half grades are written "8.5".
    grade_text = words("CardGrade") or words("GradeDescription")
    return Certificate(
        number=words("CertNumber"),
        subject=words("Subject"),
        set_name=words("Brand"),
        card_number=words("CardNumber"),
        variety=words("Variety"),
        year=words("Year"),
        grade=_grade(grade_text),
        grade_text=grade_text,
        population=found.get("TotalPopulation"),
        population_higher=found.get("PopulationHigher"),
    )


def _grade(text: str) -> Decimal | None:
    try:
        return Decimal(text.split()[-1]) if text else None
    except InvalidOperation:
        return None
