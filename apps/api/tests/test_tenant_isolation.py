"""One user must never reach another user's data, through the API or a careless query."""

from uuid import UUID

import pytest
from sqlalchemy import Engine, delete, insert, select, text, update
from sqlalchemy.exc import IntegrityError, ProgrammingError

from conftest import Register
from gradeorsell.core.db import Base, bind_workspace, role_bypasses_row_security, session_scope
from gradeorsell.core.ids import uuid7
from gradeorsell.modules.audit.models import AuditLog
from gradeorsell.modules.collections.models import Collection
from gradeorsell.modules.identity.models import Workspace
from gradeorsell.modules.identity.service import workspace_ids
from gradeorsell.modules.inventory.models import OwnedCard
from test_inspection import add_card, findings, upload

COLLECTIONS = "/api/v1/collections"

# Read before the workspace is known, or hold nothing private. See ADR 0002.
NOT_ISOLATED = {
    "market_cards",
    "market_heat",
    "market_offers",
    "market_rankings",
    "market_sale_searches",
    "market_sales",
    "market_records",
    "price_offers",
    "market_sets",
    "market_signals",
    "shadow_candidates",
    "shadow_looks",
    "shadow_marks",
    "shadow_portfolios",
    "shadow_results",
    "shadow_rounds",
    "users",
    "plans",
    "two_factor",
    "games",
    "exchange_rates",
    "graded_medians",
    "graded_set_lists",
    "price_products",
    "price_update_plan",
    "price_snapshots",
    "user_sessions",
    "user_preferences",
    "workspace_members",
    "job_runs",
}


def workspace_of(card: UUID) -> UUID:
    with session_scope() as session:
        for workspace in workspace_ids(session):
            bind_workspace(session, workspace)
            if session.get(OwnedCard, card):
                return workspace
    raise LookupError(card)


def test_api_hides_other_workspaces(register: Register) -> None:
    ada, bob = register("ada@example.com"), register("bob@example.com")
    created = ada.post(COLLECTIONS, json={"name": "Grails"}).json()
    url = f"{COLLECTIONS}/{created['id']}"

    assert bob.get(COLLECTIONS).json() == []
    assert bob.get(url).status_code == 404
    assert bob.put(url, json={"name": "Mine"}).status_code == 404
    assert bob.delete(url).status_code == 404
    assert ada.get(url).json() == created


def test_database_hides_other_workspaces_from_unfiltered_queries(
    register: Register, owner_engine: Engine
) -> None:
    register("ada@example.com").post(COLLECTIONS, json={"name": "Ada's"})
    register("bob@example.com").post(COLLECTIONS, json={"name": "Bob's"})
    with owner_engine.connect() as connection:
        ada_workspace = connection.execute(
            text("SELECT id FROM workspaces WHERE name = 'ada'")
        ).scalar_one()
        bob_workspace = connection.execute(
            text("SELECT id FROM workspaces WHERE name = 'bob'")
        ).scalar_one()

    with session_scope() as session:
        bind_workspace(session, ada_workspace)
        assert session.scalars(select(Collection.name)).all() == ["Ada's"]
        assert session.scalars(select(Workspace.name)).all() == ["ada"]
        assert set(session.scalars(select(AuditLog.workspace_id))) == {ada_workspace}
        session.execute(update(Collection).values(description="changed"))
        session.commit()
        # The setting must also hold in the session's next transaction.
        assert session.scalars(select(Collection.name)).all() == ["Ada's"]
        session.execute(delete(Collection))

    with session_scope() as session:
        bind_workspace(session, bob_workspace)
        assert session.execute(select(Collection.name, Collection.description)).all() == [
            ("Bob's", "")
        ]


def test_nothing_is_visible_without_a_workspace(register: Register) -> None:
    register("ada@example.com").post(COLLECTIONS, json={"name": "Grails"})
    with session_scope() as session:
        assert session.scalars(select(Collection)).all() == []
        assert session.scalars(select(AuditLog)).all() == []


def test_rows_cannot_be_written_into_another_workspace(
    register: Register, owner_engine: Engine
) -> None:
    register("ada@example.com")
    with owner_engine.connect() as connection:
        target = connection.execute(text("SELECT id FROM workspaces")).scalar_one()
    with session_scope() as session:
        bind_workspace(session, uuid7())
        with pytest.raises(ProgrammingError, match="row-level security"):
            session.execute(insert(Collection).values(workspace_id=target, name="planted"))
        session.rollback()


@pytest.mark.parametrize(
    "statement", ["UPDATE audit_logs SET action = 'x'", "DELETE FROM audit_logs"]
)
def test_audit_log_cannot_be_rewritten(statement: str) -> None:
    with session_scope() as session:
        with pytest.raises(ProgrammingError, match="permission denied"):
            session.execute(text(statement))
        session.rollback()


def test_application_role_is_restricted() -> None:
    with session_scope() as session:
        assert not role_bypasses_row_security(session)
        with pytest.raises(ProgrammingError, match="must be owner"):
            session.execute(text("ALTER TABLE collections DISABLE ROW LEVEL SECURITY"))
        session.rollback()


def test_every_new_table_is_isolated_or_listed_as_an_exception(owner_engine: Engine) -> None:
    with owner_engine.connect() as connection:
        isolated = set(
            connection.execute(
                text(
                    "SELECT relname FROM pg_class WHERE relkind = 'r' AND relrowsecurity "
                    "AND relnamespace = 'public'::regnamespace"
                )
            ).scalars()
        )
    assert set(Base.metadata.tables) == isolated | NOT_ISOLATED


def test_private_records_refer_only_to_their_own_workspace(owner_engine: Engine) -> None:
    """Foreign keys are checked without row-level security, so each one must name the workspace."""
    # Shared with everybody: some of their rows belong to no workspace.
    catalog = {"card_sets", "card_definitions", "card_variants"}
    tables = Base.metadata.tables
    private = {name for name, table in tables.items() if "workspace_id" in table.columns} - catalog
    loose = [
        f"{name}: {constraint.column_keys} -> {constraint.referred_table.name}"
        for name in sorted(private)
        for constraint in tables[name].foreign_key_constraints
        if constraint.referred_table.name in private
        and "workspace_id" not in constraint.column_keys
    ]
    assert loose == []


def test_the_database_refuses_a_reference_to_another_workspace(register: Register) -> None:
    cards = {}
    for name in ("ada", "bob"):
        browser = register(f"{name}@example.com")
        cards[name] = (browser, add_card(browser))
    ada, bob = cards["ada"], cards["bob"]
    image = upload(ada[0], ada[1]).json()["id"]
    own = findings(upload(bob[0], bob[1]).json()["id"])
    assert bob[0].post(f"/api/v1/cards/{bob[1]}/assessments", json=own).status_code == 201
    workspace = workspace_of(UUID(bob[1]))
    with session_scope() as session:
        bind_workspace(session, workspace)
        with pytest.raises(IntegrityError, match="image_id"):
            session.execute(text("UPDATE assessed_sides SET image_id = :id"), {"id": image})
        session.rollback()
