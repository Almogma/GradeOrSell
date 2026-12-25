# Security

## Reporting

Report a vulnerability privately through GitHub: Security, then "Report a
vulnerability". Please do not open a public issue.

## Protections in place

| Risk | Protection |
| --- | --- |
| One user reading another's data | Workspace checks in code **and** PostgreSQL row-level security, under a role that cannot bypass it |
| Stolen database | Argon2id password hashes; session tokens stored only as hashes |
| Session theft by script | `HttpOnly` cookies; a content security policy that runs only our own scripts |
| Forged cross-site requests | `SameSite=Lax` cookies and an `Origin` check on every change |
| Password guessing | Limits per address, per account and both; sign-in refuses to work when limits cannot be checked |
| Stolen passwords | Optional codes from an authenticator app; each works once; the app secrets are encrypted with a key outside the database |
| Discovering accounts at sign-in | Same answer and similar timing for unknown emails and wrong passwords, and for forgotten ones |
| Stolen links from emails | Work once and not for long; stored as hashes; never sent to a server by opening them |
| Making the server call other addresses | Push subscriptions only at the browser makers' services |
| Injection | Parameterized queries, validated input, escaped output |
| Leaks through logs and errors | No request bodies, queries or emails logged; validation errors do not repeat input; error reports exclude personal data |
| Rewriting history | The application role can add to the audit log but not change or delete it; it goes only with a deleted account |
| Vulnerable dependencies | Locked versions, audits in CI and weekly, Dependabot. An exception names one flaw, and why it cannot be reached |
| Compromised container | Unprivileged users, no Linux capabilities, read-only backend containers |

## Known gaps

- **Registration does not verify the email.** A forgotten password can be replaced by email
  only when the server has a mail account. Otherwise an administrator does it from the command
  line.
- **With open registration, the form reveals whether an email has an account.** Fixing
  this needs email verification. Registration is closed by default in production.
- **Two-step sign-in is optional**, also for administrators, and does not stop a fake website
  that passes a code on at once. See [ADR 0025](docs/adr/0025-two-step-sign-in.md).
- **Backups on the server itself are not encrypted**, only readable by root. The copy elsewhere
  is encrypted, and off until it is set up. See [DEPLOYMENT.md](docs/DEPLOYMENT.md#backups).
- **No independent security review yet.**
