"""What the scripts decide. check.py runs them for real."""

import json
import subprocess
import sys
import tarfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import backup
import install
import move
import phone
import place
import pytest
import quotas
import web

NOW = datetime(2026, 12, 29, 20).astimezone()


def make_backup(folder: Path, time: datetime, *photos: str) -> Path:
    made = folder / time.strftime("%Y-%m-%d %H%M%S")
    made.mkdir(parents=True)
    (made / backup.DUMP).write_bytes(b"dump")
    (made / backup.NAMES).write_text("\n".join(photos))
    return made


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("GOS_LOCAL_BACKUP_FOLDER", str(tmp_path))
    return tmp_path


def test_a_backup_is_due_once_a_day(folder: Path) -> None:
    assert backup.is_due(NOW)
    make_backup(folder, NOW - timedelta(hours=5))
    assert not backup.is_due(NOW)
    assert backup.is_due(NOW + timedelta(hours=19))


def test_an_unfinished_backup_does_not_count(folder: Path) -> None:
    (make_backup(folder, NOW) / backup.DUMP).unlink()
    (folder / "unfinished").mkdir()
    assert backup.backups() == []


def test_recent_days_and_every_month_are_kept() -> None:
    daily = [NOW - timedelta(days=days) for days in range(400)]
    kept = backup.to_keep(daily)
    assert set(daily[:14]) <= kept
    assert len({(time.year, time.month) for time in kept}) == 12
    assert len(kept) == 14 + 11


def test_many_backups_on_one_day_do_not_push_out_the_days_before() -> None:
    before = [NOW - timedelta(days=days) for days in range(1, 10)]
    today = [NOW - timedelta(minutes=minutes) for minutes in range(20)]
    kept = backup.to_keep([*before, *today])
    assert set(before) <= kept
    assert len(kept & set(today)) == 5


def test_a_photo_goes_with_the_last_backup_that_has_it(folder: Path) -> None:
    old = make_backup(folder, NOW - timedelta(days=700), "a/old.jpg", "a/both.jpg")
    new = make_backup(folder, NOW, "a/both.jpg")
    for month in range(1, 21):
        make_backup(folder, NOW - timedelta(days=31 * month))
    (folder / "photos" / "a").mkdir(parents=True)
    for name in ("old", "both"):
        (folder / "photos" / "a" / f"{name}.jpg").touch()
    backup._remove_old()
    assert (new.exists(), old.exists()) == (True, False)
    assert [path.name for path in (folder / "photos").rglob("*.jpg")] == ["both.jpg"]


def test_photos_are_copied_once(tmp_path: Path) -> None:
    source, target = tmp_path / "source", tmp_path / "target"
    (source / "a").mkdir(parents=True)
    (source / "a" / "1.jpg").write_bytes(b"photo")
    names = ["a/1.jpg", "a/deleted.jpg"]
    assert [backup.copy_photos(names, source, target) for _ in range(2)] == [1, 0]
    assert (target / "a" / "1.jpg").read_bytes() == b"photo"


def test_the_editors_keep_the_other_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(install, "ROOT", tmp_path)
    monkeypatch.setattr(install, "PYTHON", tmp_path / "python")
    file = tmp_path / ".vscode" / "launch.json"
    file.parent.mkdir()
    old = {"name": "GradeOrSell", "program": "${workspaceFolder}/.local/run.py"}
    file.write_text(json.dumps({"configurations": [old, {"name": "Mine"}]}))
    install.add_to_editors()
    entries = {item["name"]: item for item in json.loads(file.read_text())["configurations"]}
    assert set(entries) == {*install.TASKS, "Mine"}
    assert entries["GradeOrSell"]["program"].endswith("scripts/local/start.py")
    assert len(list((tmp_path / ".idea" / "runConfigurations").iterdir())) == len(install.TASKS)


def test_windows_gets_the_program_and_not_the_script_beside_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("npm", "npm.cmd"):
        (tmp_path / name).touch(mode=0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(place, "IS_WINDOWS", True)
    assert Path(place.program("npm")).name.lower() == "npm.cmd"


def test_the_settings_file_is_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(place, "ROOT", tmp_path)
    monkeypatch.delenv("GOS_PRICE_PROVIDERS", raising=False)
    monkeypatch.delenv("GOS_GRADED_SALES", raising=False)
    (tmp_path / ".env").write_text("# GOS_A=1\nGOS_B='two'\nPATH=no\nGOS_PRICE_PROVIDERS=\n")
    found = place.settings()
    assert (found["GOS_B"], found["GOS_PRICE_PROVIDERS"]) == ("two", "")
    assert found["GOS_GRADED_SALES"] == "assetra,oneprice"
    assert not {"GOS_A", "PATH"} & found.keys()


class Store:
    """The four commands of Redis that are needed."""

    def __init__(self) -> None:
        self.kept: dict[bytes, tuple[bytes, int]] = {}

    def scan_iter(self, match: str) -> Any:
        return iter([key for key in self.kept if key.startswith(match.rstrip("*").encode())])

    def get(self, name: bytes) -> bytes:
        return self.kept[name][0]

    def pttl(self, name: bytes) -> int:
        return self.kept[name][1]

    def set(self, name: str, value: str, *, px: int) -> None:
        self.kept[name.encode()] = (value.encode(), px)


def test_used_requests_are_counted_on_after_a_restart(tmp_path: Path) -> None:
    before, after, file = Store(), Store(), tmp_path / "quotas.json"
    before.set("gos:quota:shop:day", "570", px=90_000)
    before.set("gos:quota:shop:hour", "12", px=10_000)
    before.set("gos:link:secret", "1", px=90_000)
    file.write_text(json.dumps(quotas.snapshot(before, now=1000)))
    quotas.load(after, file, now=1030)
    assert after.kept == {b"gos:quota:shop:day": (b"570", 60_000)}


@pytest.mark.parametrize("content", [None, "", "[]", '{"a": 1}', '{"a": ["x", 5]}'])
def test_a_broken_count_does_not_stop_the_start(tmp_path: Path, content: str | None) -> None:
    store, file = Store(), tmp_path / "quotas.json"
    if content is not None:
        file.write_text(content)
    quotas.load(store, file, now=0)
    assert store.kept == {}


def test_a_changed_page_needs_a_new_build(tmp_path: Path) -> None:
    page = tmp_path / "src" / "page.tsx"
    page.parent.mkdir()
    page.write_text("before")
    before = web.version_of(tmp_path, "http://127.0.0.1:8000")
    assert web.version_of(tmp_path, "http://127.0.0.1:8000") == before
    assert web.version_of(tmp_path, "http://127.0.0.1:8001") != before
    page.write_text("after")
    assert web.version_of(tmp_path, "http://127.0.0.1:8000") != before


def test_the_same_version_is_built_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / ".next").mkdir()
    builds: list[object] = []

    def build(command: object, **_: object) -> subprocess.CompletedProcess[str]:
        builds.append(command)
        return subprocess.CompletedProcess([], 0)

    monkeypatch.setattr(web, "program", lambda name: name)
    monkeypatch.setattr(subprocess, "run", build)
    for _ in range(2):
        web.build_if_changed({"API_INTERNAL_URL": "http://127.0.0.1:8000"}, tmp_path)
    assert len(builds) == 1


PHONE = "https://my-pc.tail1a2b.ts.net"


@pytest.mark.parametrize(
    "address",
    [
        "http://my-pc.tail1a2b.ts.net",
        "https://my-pc.tail1a2b.ts.net/path",
        "https://my-pc.tail1a2b.ts.net.evil.example",
        "https://evil.example",
        "*",
    ],
)
def test_only_a_private_address_can_be_the_second_one(address: str) -> None:
    with pytest.raises(place.ProblemError):
        place.phone_address({place.PHONE_SETTING: address})


def test_both_addresses_of_the_application() -> None:
    assert place.phone_address({}) == ""
    assert place.phone_address({place.PHONE_SETTING: f"{PHONE}/"}) == PHONE
    assert place.origins("") == {"GOS_PUBLIC_ORIGIN": place.URL, "GOS_OTHER_ORIGIN": ""}
    assert place.origins(PHONE) == {"GOS_PUBLIC_ORIGIN": PHONE, "GOS_OTHER_ORIGIN": place.URL}


def test_the_address_comes_from_tailscale() -> None:
    running = {"BackendState": "Running", "Self": {"DNSName": "My-PC.tail1a2b.ts.net."}}
    assert phone.address_in(running) == PHONE
    for status in ({}, {"BackendState": "NeedsLogin"}, {**running, "Self": {"DNSName": ""}}):
        with pytest.raises(place.ProblemError):
            phone.address_in(status)


def test_the_address_must_be_free_and_private() -> None:
    host = "my-pc.tail1a2b.ts.net:443"
    ours = {"Web": {host: {"Handlers": {"/": {"Proxy": phone.TARGET}}}}}
    phone.must_be_free({}, PHONE)
    phone.must_be_free(ours, PHONE)
    other = {"Web": {host: {"Handlers": {"/": {"Proxy": "http://127.0.0.1:9000"}}}}}
    for served in (other, {**ours, "AllowFunnel": {host: True}}):
        with pytest.raises(place.ProblemError):
            phone.must_be_free(served, PHONE)


def test_the_other_settings_stay() -> None:
    before = f"# mine\nGOS_A=1\n{place.PHONE_SETTING}=https://old.tail.ts.net\n"
    after = phone.with_address(before, PHONE)
    assert after == f"# mine\nGOS_A=1\n{place.PHONE_SETTING}={PHONE}\n"
    assert phone.with_address(after, "") == "# mine\nGOS_A=1\n"


@pytest.mark.parametrize("address", ["", "-oProxyCommand=x", "a b", "root@", "root@-x", "x;y"])
def test_only_an_address_goes_to_ssh(address: str) -> None:
    with pytest.raises(place.ProblemError):
        move.login(address)


def test_a_server_is_entered_as_root_unless_told_otherwise() -> None:
    assert move.login(" 203.0.113.7 ") == "root@203.0.113.7"
    assert move.login("ada@cards.example.com") == "ada@cards.example.com"


def test_the_collection_and_its_photos_are_sent(
    folder: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    chosen = make_backup(folder, NOW, "a/1.jpg", "a/deleted.jpg")
    (folder / "photos" / "a").mkdir(parents=True)
    (folder / "photos" / "a" / "1.jpg").write_bytes(b"photo")
    received = tmp_path / "received.tar"
    keep = f"import sys; open({str(received)!r}, 'wb').write(sys.stdin.buffer.read())"
    monkeypatch.setattr(move, "ssh", lambda: [sys.executable, "-c", keep])
    move.send(chosen, "root@server")
    with tarfile.open(received) as stream:
        assert stream.getnames() == ["photos/a/1.jpg", "collection.dump"]


def test_a_server_that_refuses_is_a_problem(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    refuse = [sys.executable, "-c", "raise SystemExit(1)"]
    monkeypatch.setattr(move, "ssh", lambda: refuse)
    with pytest.raises(place.ProblemError, match="did not work"):
        move.send(make_backup(folder, NOW), "root@server")
