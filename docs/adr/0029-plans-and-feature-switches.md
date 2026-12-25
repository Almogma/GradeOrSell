# 0029: Plans hold the limits and the feature switches

Status: accepted, 2026-12-25

## Decision

- A **plan** has limits (copies, photos, questions a day) and the features that are off. An
  account without a plan of its own has the default one, which starts without limits. There are
  no payments, prices or periods.
- The plan of a workspace is the plan of its owner.
- A limit is checked where something is added, inside the same lock that keeps the counts right.
  What is over a new limit stays and can be changed, exported and deleted.
- Settings of the server still win: a plan can only allow less than they do.
- Administrators change plans on the System page. They see names and emails of accounts, and
  nothing about collections.

## Alternatives

- **A separate service for feature flags.** One more thing to run for three switches.
- **Limits in the environment.** The same for everybody, and a restart for each change.

## Consequences

- A feature of a later release is on in all plans until someone turns it off, because plans list
  what is off.
- Billing can later set `users.plan_id` and needs no other change here.
