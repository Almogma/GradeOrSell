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
| Discovering accounts at sign-in | Same answer and similar timing for unknown emails and wrong passwords |
| Injection | Parameterized queries, validated input, escaped output |
| Leaks through logs and errors | No request bodies, queries or emails logged; validation errors do not repeat input; error reports exclude personal data |
| Rewriting history | The application role can add to the audit log but not change or delete it |
| Vulnerable dependencies | Locked versions, audits in CI and weekly, Dependabot. An exception names one flaw, and why it cannot be reached |
| Compromised container | Unprivileged users, no Linux capabilities, read-only backend containers |

## Known gaps

- **No email verification or self-service password reset**, because email delivery is
  not built. Administrators reset passwords from the command line.
- **With open registration, the form reveals whether an email has an account.** Fixing
  this needs email verification. Registration is closed by default in production.
- **No two-factor authentication.** Planned before commercial use.
- **Backups are not encrypted or copied off the server** by the application. See
  [DEPLOYMENT.md](docs/DEPLOYMENT.md#backups).
- **No independent security review yet.**
