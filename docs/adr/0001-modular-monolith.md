# 0001: Modular monolith, one backend package

Status: accepted, 2026-12-24

## Decision

The API and the workers are one Python package, `apps/api`, built into one image
and started with different commands. Domains are packages under `modules/`.
There is no top-level `workers/`, `packages/shared` or `packages/ui` yet.

## Why

The brief suggested separate worker and shared-package directories. Workers need
the same models, services and calculations as the API. As separate projects they
would either duplicate that code or need a third package released in step with
both. There is one web app, so a shared UI package would have one consumer.

## Consequences

- One lockfile, one test suite, and no version drift between API and workers.
- Workers still scale separately, by queue and container count.
- Boundaries rely on review and module rules, not process walls. Extracting a
  module later means giving its service a network interface.
- Create `packages/ui` when a second front end exists.
