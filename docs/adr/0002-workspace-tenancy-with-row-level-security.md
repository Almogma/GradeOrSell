# 0002: Workspaces as tenants, enforced by row-level security

Status: accepted, 2026-12-24

## Decision

Private data belongs to a workspace, not directly to a user. Every user gets one
at registration. Each private table has `workspace_id`, and PostgreSQL row-level
security compares it with a setting made at the start of each transaction.
Services filter by workspace too.

The application connects as a role that does not own the tables and cannot bypass
the policies. Migrations use a separate owner role.

## Why

Filtering only in code means one forgotten `WHERE` clause leaks a collection. With
row-level security the same mistake returns nothing. Workspaces cost one table now
and avoid migrating every row if shared collections or team plans arrive.

Rejected: a schema or database per tenant, which makes migrations and shared
market data much harder for no benefit at this scale.

## Consequences

- Two database roles must exist. The Docker setup creates them; managed databases
  need one script.
- Production refuses to start when connected as a role that bypasses the policies.
- With no workspace set, private tables look empty. Workers must state the
  workspace they act for.
- `users`, `user_sessions`, `user_preferences` and `workspace_members` belong to a
  person or are read before the workspace is known, so they are protected by code
  only. A test keeps this list explicit.
