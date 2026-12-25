# 0025: Two-step sign-in with an authenticator app

Status: accepted, 2026-12-25.

## Context

An account holds a private collection and what it is worth. A stolen or reused password should
not be enough to open it.

## Decision

- **Codes from an authenticator app** (TOTP, RFC 6238), as an option for each user. They cost
  nothing, work offline, and need no email or phone number, which the application cannot send
  to yet.
- **Ten recovery codes** for a lost phone. Each works once. They are shown once and stored as
  hashes.
- **The code goes with the password in one sign-in request.** The server first answers that a
  code is needed, and the browser sends both. So there is no half-signed-in state to protect.
- **Each code works once**, also within its 90 seconds. Ten tries in 15 minutes for each
  account.
- **Turning it on ends all other sessions.** Turning it off, and making new recovery codes, needs
  the password and a code, so an open screen is not enough.
- **The app's secret is encrypted** with `GOS_SECRETS_KEY`, which is not in the database. A
  stolen backup alone does not give anyone's codes. Production refuses to start without the key.

## Alternatives

- **Codes by text message.** Cost money, and phone numbers get taken over.
- **Passkeys.** Stronger, because a fake website cannot use them. They need a fixed domain, and
  recovery needs the same care. They can come later as another second step.
- **A secret without encryption.** One setting less, but then a backup holds everything that is
  needed besides the password.

## Consequences

- If `GOS_SECRETS_KEY` is lost or changed, codes from the app stop working. Recovery codes still
  work, and an administrator can turn the second step off from the command line.
- Someone who knows the password can block sign-in for 15 minutes with wrong codes.
- A fake website can still ask for the password and a code and use them at once.
