"""accounts can be deleted

The audit log of a deleted account goes with it. Until now it prevented the deletion. The
application role still cannot change or delete entries: the database does this by itself.

The indexes let it find what belongs to each deleted printing. Without them, deleting 25,000
cards takes most of a minute.
"""

from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

_KEYS = (("workspace_id", "workspaces", "CASCADE"), ("actor_user_id", "users", "SET NULL"))


_INDEXED = ("price_matches", "recommendations")


def _replace(*, with_rules: bool) -> None:
    for column, target, rule in _KEYS:
        name = op.f(f"fk_audit_logs_{column}_{target}")
        op.drop_constraint(name, "audit_logs", type_="foreignkey")
        op.create_foreign_key(
            name, "audit_logs", target, [column], ["id"], ondelete=rule if with_rules else None
        )


def upgrade() -> None:
    _replace(with_rules=True)
    for table in _INDEXED:
        op.create_index(op.f(f"ix_{table}_variant_id"), table, ["variant_id"])


def downgrade() -> None:
    for table in _INDEXED:
        op.drop_index(op.f(f"ix_{table}_variant_id"), table)
    _replace(with_rules=False)
