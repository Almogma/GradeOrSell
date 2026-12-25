# 0028: Copy backups away from the server with restic

Status: accepted, 2026-12-25

## Decision

- After each daily dump, **restic** copies the backup directory to a place that the administrator
  chose. It encrypts on the server, sends only what is new, removes old copies by a rule, and can
  check itself. One password opens it on any machine.
- The backup container has the PostgreSQL tools and restic. The same script does both steps, and
  records both in the job history that the System page reads.
- A failed copy is tried again for an hour, then the next day. It never keeps the server from
  being updated.

## Alternatives

- **Our own encryption and upload.** More code in the one place that must not fail.
- **The snapshots of the hosting provider.** Good to have as well. They are with the same company
  and account, so they are lost together with it.

## Consequences

- The password is a second thing to keep safe. The install script makes it and says so.
- Whoever takes over the server can delete the copies, because the key can write. A provider
  that supports object locking or versioning protects against that.
