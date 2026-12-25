# 0027: Alerts leave the application by push, Telegram and email

Status: accepted, 2026-12-25. Extends [ADR 0019](0019-alerts.md).

## Decision

- **Three ways**, each optional for each user, behind one interface that takes an address and
  a message:
  - **Notifications of a browser or phone** (Web Push). They need no account anywhere, so they
    work on every server with HTTPS. The content is encrypted for the one browser that asked,
    and the push service of the browser maker cannot read it.
  - **Telegram**, when the server has a bot token.
  - **Email**, when the server has a mail account.
- **The address is proven first.** Email starts with a link that was sent there. Telegram starts
  when the user opens a one-time link and presses Start. Groups are refused.
- **One message for everything new**, after each hourly check. Each destination remembers the
  newest alert that it got. Alerts already read in the application, or older than three days,
  are not sent.
- **A failure waits for the next hour** and does not hold up the other destinations. When a
  service says that an address is gone, it is removed. A crash at the wrong moment can repeat a
  message, but loses none.
- **Forgotten passwords** use the same mail account: a link that works once, for an hour, and
  not after the password changed. It ends all sessions and does not sign in, so two-step
  sign-in still applies.
- **The secret of a link comes after the "#"**, so browsers do not send it to servers and it is
  in no log. Only its hash is stored, in Redis, until it expires.
- **Addresses are encrypted** with `GOS_SECRETS_KEY`. The key pair for push is made from the
  same secret, so there is nothing else to keep.

## Alternatives

- **A library for push.** It brings two HTTP clients to do 60 lines of standard cryptography.
  Ours is checked against the example in RFC 8291.
- **A webhook for Telegram.** Needs a public address and a secret of its own. Asking for new
  chats while the user is waiting works everywhere.
- **One message for each alert.** After a busy day that is twenty messages.

## Consequences

- The server calls the push address that a browser gives. Only the services of the browser
  makers are accepted, so it cannot be pointed at something else.
- On an iPhone, notifications work only after the application is added to the home screen.
- After `GOS_SECRETS_KEY` changes, every destination has to be added again.
- Tried with pretend services and a real browser. Not yet with Telegram, a mail provider or a
  real phone.
