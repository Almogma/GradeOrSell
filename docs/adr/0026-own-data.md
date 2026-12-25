# 0026: Taking all own data out, and deleting an account

Status: accepted, 2026-12-25.

## Context

Users must be able to leave with everything they entered, and leave nothing behind. New kinds of
records are added often, so a list kept by hand would soon miss some.

## Decision

- **The tables are found by their `workspace_id` column.** So a new private table is in the
  download without anyone thinking of it. A test checks this and that deletion empties them all.
- **The download is a ZIP that is written while it is sent**: the card workbook that can be
  imported again, the photos, and one JSON file for each kind of record. All of it is read in one
  read-only transaction, so it is one moment in time.
- **Deletion happens at once**, after the password, and a code when two-step sign-in is on. The
  database removes everything that belongs to the workspace. Photos go with the daily removal of
  files that no record claims.
- **The audit log of the account goes too.** One entry without a name stays: that an account with
  this id was deleted. The application role still cannot change or delete entries.
- **The last administrator stays while there are other users.**

## Alternatives

- **A waiting period before deletion.** Protects against regret, but needs email to be useful. The
  password and a clear warning are the protection for now.
- **Preparing the file in the background.** Needs storage for private files and their removal.

## Consequences

- Backups keep a deleted account until they are deleted themselves, after 14 days by default.
  Restoring a backup brings it back.
- If something fails while the file is being sent, the browser gets an incomplete file, which does
  not open.
