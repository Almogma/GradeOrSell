# 0031: More than one barrier between users, and between containers

Status: accepted, 2026-12-28

## Decision

- **A reference between private rows names the workspace.** PostgreSQL checks foreign keys without
  row-level security, so each one is over `(id, workspace_id)`. The database itself then refuses to
  tie one user's record to another's, whatever the code does.
- **One test tries every route.** It takes the routes from the application, calls each with the ids
  of another user, and expects 404 and unchanged data. A new route is covered at once, or fails
  the test until it has valid input there.
- **What one user can use up is limited:** files and photos an hour, certificate checks a day, the
  size and content of a spreadsheet, and the last 2 GB of the disk. Limits by address count a
  whole IPv6 network, because each customer has countless addresses in one.
- **Users see and end their sessions.** Signing in ends the earlier session of the same browser.
  Signing out empties the browser's cache and stops its notifications.
- **A changed password is told by email**, and so is two-step sign-in that was turned off, where
  the server can send email.
- **Passwords that are guessed first are refused** by a short rule on the server, not by asking a
  service.
- **Containers have separate networks.** The proxy and the web application reach only the API. The
  database and Redis are on a network without a way to the internet.

## Alternatives

- **Check passwords against published leaks.** That needs a request to an outside service at each
  registration, or a file of many gigabytes. The rule covers the first guesses, and the limits on
  sign-in the rest.
- **A password for Redis.** Only the API and the workers can reach it now, and they would have the
  password.
- **Row-level security on users and sessions.** They are read before the workspace is known. See
  [ADR 0002](0002-workspace-tenancy-with-row-level-security.md).

## Consequences

- A table that others refer to needs a unique `(id, workspace_id)`. A test names a reference that
  leaves the workspace out.
- The catalog is the exception: some of its rows belong to everybody.
- Whoever signs out and in again on the same browser has to turn notifications on again.
- Docker cannot make an IPv6 network where the server has no IPv6, so the install script sets
  `GOS_IPV6`.
