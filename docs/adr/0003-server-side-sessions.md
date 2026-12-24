# 0003: Server-side sessions in a cookie

Status: accepted, 2026-12-24

## Decision

Email and password with Argon2id. A successful login creates a random 256-bit
token, sent in an `HttpOnly`, `SameSite=Lax` cookie (`Secure` with the `__Host-`
prefix in production). The database stores only its SHA-256 hash.

Unsafe requests must also come from our own origin, checked with the `Origin`
header.

## Why

Sessions can be revoked at once, which stateless JWTs cannot do without a
server-side list. JavaScript never sees the token, so a script injection cannot
steal it. The database lookup per request is one indexed read.

## Consequences

- The web app and API must share an origin. The proxy provides that.
- A future mobile app will need separate token support.
- Password reset needs email delivery, planned for Phase 5. Until then an
  administrator resets a password from the command line.
