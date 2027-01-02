# 0079: The server updates itself at night, and goes back when that fails

Status: accepted, 2027-01-01

## Context

Updates waited until the owner signed in to the server. The owner asked for an update every night.
Nobody watches one then, and since 2026-12-31 a merge runs only the tests of what it changed. So a
faulty version can reach `main`, and the server itself has to notice it.

## Decision

- **A systemd timer runs the same `gos update`** that is used by hand. It is off until the administrator
  turns it on, with a time.
- **A backup comes first.** Without one there is no update.
- **Three checks follow the start:** the site answers, the worker reports itself, and every list
  opens with the real data. A list that was broken before does not count.
- **If one fails, the images from before start again.** They were kept, so this needs no build and no network.
  The database keeps its new state, and no data is removed: migrations stay compatible with the version before.
- **A version that failed is left alone at night** until `main` has a newer one. A build that failed is tried
  again, because often the network was the reason.
- **The update script of the new version does the work**, so that a mistake in the old one can be repaired
  without work by hand.
- **Each result is in the job history.** A failure becomes an alert for administrators.

## Alternatives

- A tool such as Watchtower: it only sees whether a container starts, and needs images in a registry.
- Deploying from GitHub: it needs a key to the server at GitHub.
- Restoring the backup after a failure: it would remove what was entered or collected since then.
- Installing only versions for which all tests ran: these run only when the owner asks, so updates
  would wait for the owner again.

## Consequences

- A wrong number on a page that opens is not noticed.
- A migration that damages data is not undone. The backup from just before is there to restore by hand.
- If going back fails too, the application cannot send an alert. Only a check from outside notices that.
- The site is away for some seconds each night with a new version.
