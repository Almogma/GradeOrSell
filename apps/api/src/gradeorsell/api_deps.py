"""Shared FastAPI dependencies."""

from collections.abc import Iterator
from ipaddress import IPv4Address, ip_address, ip_network
from typing import Annotated

from fastapi import Depends, Request
from redis import Redis
from sqlalchemy.orm import Session

from gradeorsell.core.config import Settings, get_settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.rate_limit import one_of_few
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.identity.service import Actor, authenticate


def _db() -> Iterator[Session]:
    with session_scope() as session:
        yield session


# Function scope commits before the response is sent, so a client never sees success
# for a change that then failed to save.
Db = Annotated[Session, Depends(_db, scope="function")]
Config = Annotated[Settings, Depends(get_settings)]
RedisClient = Annotated[Redis, Depends(get_redis)]


def session_token(request: Request, settings: Config) -> str | None:
    return request.cookies.get(settings.session_cookie_name)


SessionToken = Annotated[str | None, Depends(session_token)]


def current_actor(db: Db, settings: Config, token: SessionToken) -> Actor:
    return authenticate(db, settings, token)


CurrentActor = Annotated[Actor, Depends(current_actor, scope="function")]

MOST_AT_ONCE = 3
"""Pages of one user that go through a whole market. A person looks at one of them."""


def _whole_market(actor: CurrentActor, redis: RedisClient) -> Iterator[None]:
    with one_of_few(redis, "market", MOST_AT_ONCE, str(actor.user.id)):
        yield


WholeMarket = Depends(_whole_market, scope="function")
"""For the pages that read all cards of the market."""


def _admin(actor: CurrentActor) -> Actor:
    actor.require_admin()
    return actor


AdminActor = Annotated[Actor, Depends(_admin, scope="function")]


def client_network(request: Request) -> str:
    """Whom to count attempts for: an IPv4 address, or the 64 bits of IPv6 that one customer
    gets. Everybody with IPv6 has more addresses in there than any limit could count."""
    host = request.client.host if request.client else ""
    try:
        address = ip_address(host)
    except ValueError:
        return "unknown"
    if isinstance(address, IPv4Address):
        return str(address)
    if address.ipv4_mapped:
        return str(address.ipv4_mapped)
    return str(ip_network((address.packed[:8] + bytes(8), 64)))
