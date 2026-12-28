"""Photos and assessments of physical cards. Every picture here is generated."""

import os
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import Engine, text

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.rate_limit import Limit
from gradeorsell.core.storage import FileStorage, get_storage
from gradeorsell.modules.inspection import api, service
from gradeorsell.modules.inspection.images import UnusablePhotoError, clean_photo
from test_cards import add, make_collection


def photo(width: int = 630, height: int = 880, *, format: str = "JPEG", **options: Any) -> bytes:
    file = BytesIO()
    Image.effect_noise((width, height), 40).convert("RGB").save(file, format, **options)
    return file.getvalue()


def add_card(client: TestClient, **copy_info: Any) -> str:
    collections = client.get("/api/v1/collections").json()
    collection = (
        collections[0]
        if collections
        else client.post("/api/v1/collections", json={"name": "Raw"}).json()
    )
    kind = copy_info.pop("kind", "card")
    response = client.post(
        "/api/v1/cards",
        json={
            "card": {
                "game": "one-piece",
                "kind": kind,
                "set_code": "ZZ01",
                "number": "ZZ01-001" if kind == "card" else "",
                "name": "Invented Captain",
                "language": "ja",
            },
            "copy_info": {"collection_id": collection["id"], **copy_info},
        },
    )
    assert response.status_code == 201, response.text
    card_id: str = response.json()[0]
    return card_id


def upload(
    client: TestClient, card_id: str, side: str = "front", content: bytes | None = None
) -> Any:
    return client.post(
        f"/api/v1/cards/{card_id}/images/{side}",
        content=content or photo(),
        headers={"Content-Type": "image/jpeg"},
    )


def findings(image_id: str, side: str = "front", **changes: Any) -> dict[str, Any]:
    borders = {"top": 3, "right": 2.4, "bottom": 3, "left": 3.6}
    return {
        "method": "centering-1",
        "corners": "clean",
        "edges": "minor",
        "notes": "  Tiny nick, bottom left ",
        "sides": [
            {
                "side": side,
                "image_id": image_id,
                "card_format": "standard",
                "borders": borders,
                "evidence": {
                    "outline": [
                        {"x": x, "y": y} for x, y in ((1, 1), (600, 2), (601, 850), (0, 851))
                    ],
                    "outline_confidence": 0.98,
                    "border_errors": dict.fromkeys(borders, 0.07),
                    "light_spots": [{"edge": "top", "start": 30, "length": 1.5}],
                },
            }
        ],
    } | changes


def test_photo_and_assessment_are_kept_with_the_copy(register: Register) -> None:
    ada = register("ada@example.com")
    card_id = add_card(ada)
    image = upload(ada, card_id)
    assert image.status_code == 201, image.text
    assert (image.json()["width"], image.json()["height"]) == (630, 880)
    shown = ada.get(f"/api/v1/card-images/{image.json()['id']}")
    assert shown.headers["content-type"] == "image/jpeg"
    assert "private" in shown.headers["cache-control"]
    assert Image.open(BytesIO(shown.content)).size == (630, 880)

    small = ada.get(f"/api/v1/card-images/{image.json()['id']}?small=true")
    assert max(Image.open(BytesIO(small.content)).size) == 480

    url = f"/api/v1/cards/{card_id}/assessments"
    created = ada.post(url, json=findings(image.json()["id"]))
    assert created.status_code == 201, created.text
    [saved] = ada.get(url).json()
    assert saved["id"] == created.json()
    assert saved["notes"] == "Tiny nick, bottom left"
    assert (saved["corners"], saved["edges"], saved["surface"]) == ("clean", "minor", None)
    [side] = saved["sides"]
    assert side["borders"] == {"top": 3.0, "right": 2.4, "bottom": 3.0, "left": 3.6}
    assert side["evidence"]["light_spots"] == [{"edge": "top", "start": 30.0, "length": 1.5}]
    # The owner alone decides the copy's condition.
    assert ada.get(f"/api/v1/cards/{card_id}").json()["copy_info"]["condition"] is None


def test_history_is_added_to_and_newest_comes_first(register: Register) -> None:
    ada = register("ada@example.com")
    card_id = add_card(ada)
    image_id = upload(ada, card_id).json()["id"]
    url = f"/api/v1/cards/{card_id}/assessments"
    first = ada.post(url, json=findings(image_id)).json()
    second = ada.post(url, json=findings(image_id, corners="major")).json()
    assert [item["id"] for item in ada.get(url).json()] == [second, first]
    assert ada.delete(f"/api/v1/assessments/{second}").status_code == 204
    assert [item["id"] for item in ada.get(url).json()] == [first]
    assert ada.delete(f"/api/v1/assessments/{second}").status_code == 404


def test_measurements_outlive_a_deleted_photo(register: Register) -> None:
    ada = register("ada@example.com")
    card_id = add_card(ada)
    image_id = upload(ada, card_id).json()["id"]
    ada.post(f"/api/v1/cards/{card_id}/assessments", json=findings(image_id))
    assert ada.delete(f"/api/v1/card-images/{image_id}").status_code == 204
    assert ada.get(f"/api/v1/card-images/{image_id}").status_code == 404
    assert ada.get(f"/api/v1/cards/{card_id}/images").json() == []
    [saved] = ada.get(f"/api/v1/cards/{card_id}/assessments").json()
    assert saved["sides"][0]["image_id"] is None
    assert saved["sides"][0]["borders"]["left"] == 3.6


def test_other_workspaces_see_nothing(register: Register) -> None:
    ada, bob = register("ada@example.com"), register("bob@example.com")
    card_id = add_card(ada)
    image_id = upload(ada, card_id).json()["id"]
    assessment_id = ada.post(f"/api/v1/cards/{card_id}/assessments", json=findings(image_id)).json()
    assert bob.get(f"/api/v1/cards/{card_id}/images").status_code == 404
    assert bob.get(f"/api/v1/cards/{card_id}/assessments").status_code == 404
    assert upload(bob, card_id).status_code == 404
    assert bob.get(f"/api/v1/card-images/{image_id}").status_code == 404
    assert bob.delete(f"/api/v1/card-images/{image_id}").status_code == 404
    assert bob.delete(f"/api/v1/assessments/{assessment_id}").status_code == 404
    # Nor can someone else's photo be attached to one's own card.
    own = add_card(bob)
    response = bob.post(f"/api/v1/cards/{own}/assessments", json=findings(image_id))
    assert response.status_code == 404


def test_a_photo_belongs_to_one_card_and_side(register: Register) -> None:
    ada = register("ada@example.com")
    first, second = add_card(ada), add_card(ada)
    image_id = upload(ada, first).json()["id"]
    url = "/api/v1/cards/{}/assessments"
    assert ada.post(url.format(second), json=findings(image_id)).status_code == 404
    assert ada.post(url.format(first), json=findings(image_id, side="back")).status_code == 404


def grade(client: TestClient, card_id: str, **copy_info: Any) -> None:
    card = client.get(f"/api/v1/cards/{card_id}").json()
    response = client.put(
        f"/api/v1/cards/{card_id}",
        json={"card": card["card"], "copy_info": card["copy_info"] | copy_info},
    )
    assert response.status_code == 200, response.text


def test_the_last_assessment_is_compared_with_the_official_grade(register: Register) -> None:
    ada, bob = register("ada@example.com"), register("bob@example.com")
    graded, still_raw, never_assessed = add_card(ada), add_card(ada), add_card(ada)
    for card_id, corners in ((graded, "major"), (graded, "clean"), (still_raw, "clean")):
        image_id = upload(ada, card_id).json()["id"]
        ada.post(f"/api/v1/cards/{card_id}/assessments", json=findings(image_id, corners=corners))
    url = "/api/v1/assessments/outcomes"
    assert ada.get(url).json() == []

    for card_id in (graded, never_assessed):
        grade(ada, card_id, grading_company="PSA", grade="9")
    [outcome] = ada.get(url).json()
    assert outcome["card"]["id"] == graded
    assert outcome["card"]["copy_info"]["grading_company"] == "PSA"
    assert float(outcome["card"]["copy_info"]["grade"]) == 9
    assert outcome["assessment"]["corners"] == "clean"
    assert outcome["assessment"]["sides"][0]["borders"]["left"] == 3.6
    assert bob.get(url).json() == []

    # A grade entered by mistake and taken back leaves the comparison.
    grade(ada, graded, grading_company=None, grade=None)
    assert ada.get(url).json() == []


def test_sealed_and_graded_items_are_refused(register: Register) -> None:
    ada = register("ada@example.com")
    for card_id in (add_card(ada, kind="sealed"), add_card(ada, grading_company="PSA", grade="9")):
        image = upload(ada, card_id)
        assert image.status_code == 201
        response = ada.post(
            f"/api/v1/cards/{card_id}/assessments", json=findings(image.json()["id"])
        )
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "not_assessable"


def test_invalid_findings_are_refused(register: Register) -> None:
    ada = register("ada@example.com")
    card_id = add_card(ada)
    image_id = upload(ada, card_id).json()["id"]
    url = f"/api/v1/cards/{card_id}/assessments"
    twice = findings(image_id)
    twice["sides"] *= 2
    no_error = findings(image_id)
    no_error["sides"][0]["evidence"]["border_errors"] = None
    impossible = findings(image_id)
    impossible["sides"][0]["borders"]["top"] = 90
    for body in (twice, no_error, impossible, findings(image_id, corners="perfect")):
        assert ada.post(url, json=body).status_code == 422
    assert ada.get(url).json() == []


def test_photo_details_are_removed() -> None:
    exif = Image.Exif()
    exif[0x010F] = "SecretPhone"
    original = photo(exif=exif, comment=b"SecretPlace")
    assert b"SecretPhone" in original
    cleaned = clean_photo(original)
    assert b"Secret" not in cleaned.content
    assert not Image.open(BytesIO(cleaned.content)).getexif()


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"<svg onload=alert(1)>",
        photo(format="PNG"),
        photo(100, 100),
        photo()[:2000],
        photo(4200, 4200, quality=1),
    ],
    ids=["empty", "markup", "png", "tiny", "cut short", "too many pixels"],
)
def test_unusable_files_are_refused(content: bytes) -> None:
    with pytest.raises(UnusablePhotoError):
        clean_photo(content)


def test_refused_upload_leaves_no_file(register: Register) -> None:
    ada = register("ada@example.com")
    card_id = add_card(ada)
    before = list(get_storage().list())
    response = upload(ada, card_id, content=b"not a photo")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unusable_photo"
    assert list(get_storage().list()) == before


def test_photos_per_card_are_limited(register: Register, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "MAX_PHOTOS_PER_CARD", 1)
    ada = register("ada@example.com")
    card_id = add_card(ada)
    assert upload(ada, card_id).status_code == 201
    assert upload(ada, card_id).json()["error"]["code"] == "too_many_photos"


def test_photos_leave_room_for_everything_else(
    register: Register, monkeypatch: pytest.MonkeyPatch
) -> None:
    ada = register("ada@example.com")
    card_id = add_card(ada)
    monkeypatch.setattr(FileStorage, "free_bytes", lambda _: service.KEPT_FREE_BYTES - 1)
    full = upload(ada, card_id)
    assert (full.status_code, full.json()["error"]["code"]) == (507, "storage_full")
    # Where the space is not known, as in a bucket, there is no limit.
    monkeypatch.setattr(FileStorage, "free_bytes", lambda _: None)
    assert upload(ada, card_id).status_code == 201


def test_photos_per_hour_are_limited(register: Register, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(api, "PHOTOS_PER_USER", Limit("photos-user", 1, 3600))
    ada = register("ada@example.com")
    card_id = add_card(ada)
    assert [upload(ada, card_id).status_code for _ in range(2)] == [201, 429]


def test_clean_up_removes_only_old_unclaimed_files(
    register: Register, owner_engine: Engine
) -> None:
    ada = register("ada@example.com")
    card_id = add_card(ada)
    kept, deleted, recent = (upload(ada, card_id).json()["id"] for _ in range(3))
    with owner_engine.connect() as connection:
        workspace = connection.execute(text("SELECT id FROM workspaces")).scalar_one()
    for image_id in (deleted, recent):
        ada.delete(f"/api/v1/card-images/{image_id}")
    storage = get_storage()
    old = (utcnow() - timedelta(days=2)).timestamp()
    for image_id in (kept, deleted):
        path = Path(get_settings().photo_directory, f"{workspace}/{image_id}.jpg")
        os.utime(path, (old, old))
    service.remove_unclaimed_files(storage, utcnow())
    assert storage.get(f"{workspace}/{kept}.jpg") is not None
    assert storage.get(f"{workspace}/{deleted}.jpg") is None
    assert storage.get(f"{workspace}/{recent}.jpg") is not None


def test_storage_stays_inside_its_directory(tmp_path: Path) -> None:
    storage = FileStorage(tmp_path / "photos")
    storage.put("a/b.jpg", b"1")
    storage.put("a/b.jpg", b"2")
    assert storage.get("a/b.jpg") == b"2"
    assert [found.key for found in storage.list()] == ["a/b.jpg"]
    storage.delete("a/b.jpg")
    storage.delete("a/b.jpg")
    assert storage.get("a/b.jpg") is None
    for key in ("../outside.jpg", "/etc/passwd", ""):
        with pytest.raises(ValueError, match="leaves the storage"):
            storage.put(key, b"x")


def test_the_list_shows_the_last_front(register: Register) -> None:
    ada = register("ada@example.com")
    [with_photo, without] = add(ada, make_collection(ada), quantity=2).json()
    upload(ada, with_photo)
    last = upload(ada, with_photo).json()["id"]
    upload(ada, with_photo, "back")
    shown = {item["id"]: item["photo_id"] for item in ada.get("/api/v1/cards").json()["items"]}
    assert shown == {with_photo: last, without: None}
